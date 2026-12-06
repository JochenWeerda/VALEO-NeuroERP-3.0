"""DATEV-Export (DOM-FIN-004.5).

Exportiert offene Posten als vereinfachten DATEV-Buchungsstapel-CSV (Umsatz, Soll/
Haben, Konto/Gegenkonto, Belegdatum, Belegfeld1, Buchungstext). Bewusst KEIN
zertifizierter EXTF-Header — dient als prüfbarer Übergabe-/Cutover-Vertrag; die
finale Steuerberater-/DATEV-Abnahme bleibt ein externes Gate.

Default-Konten (SKR03): Debitoren 1400 / Erlöse 8400; Kreditoren 1600 / Aufwand 3400.
Reine Formatierung ist DB-frei testbar.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ValidationFailedError
from app.core.uuid7 import uuid7


DATEV_HEADER = ["Umsatz", "Soll/Haben", "Konto", "Gegenkonto", "Belegdatum",
                "Belegfeld1", "Buchungstext", "Währung"]

_KONTEN = {
    "debitoren": {"konto": "1400", "gegen": "8400", "sh": "S"},
    "kreditoren": {"konto": "1600", "gegen": "3400", "sh": "H"},
}


def datev_row(offen, konto_typ: str, belegdatum, belegfeld1, buchungstext, waehrung="EUR") -> list:
    """Reine DATEV-Buchungszeile (eine OP-Position)."""
    kt = (konto_typ or "debitoren").lower()
    kfg = _KONTEN.get("kreditoren" if kt.startswith("kredit") else "debitoren")
    umsatz = Decimal(str(offen or 0)).quantize(Decimal("0.01"))
    return [
        f"{umsatz:.2f}".replace(".", ","),  # DATEV: Dezimalkomma
        kfg["sh"], kfg["konto"], kfg["gegen"],
        belegdatum.strftime("%d%m%Y") if hasattr(belegdatum, "strftime") else (belegdatum or ""),
        belegfeld1 or "", (buchungstext or "")[:60], waehrung or "EUR",
    ]


def datev_csv(rows: list[list]) -> str:
    """Rendert Zeilen als DATEV-Buchungsstapel-CSV (Semikolon, Header)."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(DATEV_HEADER)
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


class FinanceDatevService:
    def __init__(self, db: Session, tenant_id: Optional[str] = None) -> None:
        self.db = db
        if not tenant_id:  # kein Rueckfall auf den Standardmandanten (bis 28.10.2026)
            raise ValueError("Mandant fehlt")
        self.tenant_id = tenant_id

    def export_open_items(self, typ: str = "alle") -> dict:
        typ_norm = (typ or "alle").lower()
        konto = None
        if typ_norm.startswith("debit"):
            konto = "debitoren"
        elif typ_norm.startswith("kredit"):
            konto = "kreditoren"
        rows = self.db.execute(
            text("SELECT rechnungsnr, rechnungsdatum, konto_typ, kunde_name, lieferant_name, "
                 "COALESCE(waehrung,'EUR') AS waehrung, COALESCE(offen, open_amount, betrag) AS offen "
                 "FROM domain_erp.offene_posten WHERE tenant_id = :t "
                 "AND COALESCE(op_status,'') <> 'storniert' "
                 "AND COALESCE(offen, open_amount, betrag, 0) > 0 "
                 "AND (:konto IS NULL OR konto_typ = :konto) "
                 "ORDER BY rechnungsdatum NULLS LAST"),
            {"t": self.tenant_id, "konto": konto},
        ).mappings().all()
        datev_rows = [
            datev_row(r["offen"], r["konto_typ"], r["rechnungsdatum"], r["rechnungsnr"],
                      r["kunde_name"] or r["lieferant_name"], r["waehrung"])
            for r in rows
        ]
        summe = sum((Decimal(str(r["offen"] or 0)) for r in rows), Decimal("0"))
        return {
            "filename": f"DATEV_Buchungsstapel_{typ_norm}.csv",
            "zeilen": len(datev_rows),
            "summe": float(summe),
            "csv": datev_csv(datev_rows),
        }

    # ── INT-DATEV-001: Journal-Export mit KOST1/KOST2 ────────────────────────

    DATEV_JOURNAL_HEADER = [
        "Umsatz", "Soll/Haben", "Konto", "Gegenkonto", "BU-Schlüssel",
        "Belegdatum", "Belegfeld1", "Buchungstext", "Währung",
        "KOST1", "KOST2", "Periode",
    ]

    def _steuerkonten(self) -> dict:
        """Umsatz- und Vorsteuerkonten der aktiven Steuerschluessel des Mandanten - in DATEV Automatikkonten.

        Der Code des Steuerschluessels ist der BU-Schluessel (SKR03: 2/3 Umsatzsteuer, 8/9 Vorsteuer).
        """
        from app.finance.datev_buchungssaetze import Steuerkonto

        konten: dict[str, list] = {}
        for z in self.db.execute(text("""
                SELECT code, steuersatz, credit_account, revenue_account, debit_account, expense_account
                FROM domain_erp.tax_keys WHERE tenant_id = :tid AND COALESCE(active, true) AND steuersatz > 0
                ORDER BY code
            """), {"tid": self.tenant_id}).mappings():
            for steuerkonto, basis in ((z["credit_account"], z["revenue_account"]),
                                       (z["debit_account"], z["expense_account"])):
                if steuerkonto:
                    konten.setdefault(str(steuerkonto), []).append(
                        Steuerkonto(code=str(z["code"]), satz=Decimal(str(z["steuersatz"])),
                                    basiskonto=str(basis) if basis else None))
        return konten

    def _bu_freigaben(self, am: date) -> dict[tuple[str, str, str | None], set[str]]:
        """Übernimmt Kanzlei-BU für eindeutige Steuer-/Basiskontopaare zum Belegdatum."""
        freigaben = self.db.execute(text("""
            SELECT DISTINCT ON (kontenrahmen, kategorie, richtung)
                   richtung, steuer_konto, vorsteuer_konto, erloes_konto, aufwand_konto,
                   steuerschluessel, datev_bu
            FROM domain_erp.steuerzuordnungen
            WHERE tenant_id = :t AND freigabe = 'freigegeben' AND gueltig_von <= :am
              AND (gueltig_bis IS NULL OR gueltig_bis >= :am)
            ORDER BY kontenrahmen, kategorie, richtung, gueltig_von DESC, id
        """), {"t": self.tenant_id, "am": am}).mappings()
        freigegeben: dict[tuple[str, str, str | None], set[str]] = {}
        for z in freigaben:
            if not z["datev_bu"]:
                continue
            steuer, basis = ((z["steuer_konto"], z["erloes_konto"]) if z["richtung"] == "verkauf"
                             else (z["vorsteuer_konto"], z["aufwand_konto"]))
            if steuer and basis:
                freigegeben.setdefault((steuer, basis, z["steuerschluessel"]), set()).add(z["datev_bu"])

        return freigegeben

    @staticmethod
    def _freigegebene_bu(steuerkonten: dict, freigegeben: dict, belegkonten: set[str]) -> dict:
        ergebnis = {}
        for steuer, kandidaten in steuerkonten.items():
            ergebnis[steuer] = []
            for kandidat in kandidaten:
                if steuer not in belegkonten or kandidat.basiskonto not in belegkonten:
                    ergebnis[steuer].append(kandidat)
                    continue
                schluessel = (steuer, kandidat.basiskonto)
                bu = freigegeben.get((*schluessel, kandidat.code), set()) | freigegeben.get((*schluessel, None), set())
                if len(bu) > 1:
                    raise ValueError(f"Widersprüchliche freigegebene DATEV-BU für {steuer}/{kandidat.basiskonto}.")
                ergebnis[steuer].append(replace(kandidat, freigegebener_bu=next(iter(bu), None)))
        return ergebnis

    def _automatikkonten(self) -> frozenset[str]:
        """Konten, auf denen DATEV die Steuer selbst rechnet - Kennzeichen der Kanzlei am Sachkonto."""
        return frozenset(str(nr) for nr in self.db.execute(text(
            "SELECT account_number FROM domain_erp.chart_of_accounts "
            "WHERE tenant_id = :tid AND datev_automatikkonto"), {"tid": self.tenant_id}).scalars())

    def export_journal(self, periode_von: str, periode_bis: str) -> dict:
        return self._journalstapel(periode_von, periode_bis)[0]

    def _journalstapel(self, periode_von: str, periode_bis: str, *, nur_neue: bool = False) -> tuple[dict, list[str]]:
        """Gebuchte Belege der Perioden ``periode_von`` bis ``periode_bis`` (YYYY-MM) als DATEV-Buchungsstapel.

        Je Beleg Saetze aus Kontonummer und Gegenkonto (``app.finance.datev_buchungssaetze``): Ein mehrzeiliger Beleg
        wird in Paare aus Soll- und Habenzeile zerlegt, ohne Hilfskonto. Bis 30.11.2026 standen hier die internen
        Konto-IDs und kein Gegenkonto - DATEV haette den Stapel nicht einlesen koennen. Massgeblich ist die Periode des
        Belegs (ein Saldenvortrag liegt in der ersten Periode des Folgejahres); ein unausgeglichener Beleg bricht den
        Export ab, statt still zu fehlen.
        """
        from app.finance.datev_buchungssaetze import (
            BelegNichtAusgeglichen,
            Belegzeile,
            SteuerNichtKonsistent,
            buchungssaetze,
        )

        steuerkonten = self._steuerkonten()
        automatikkonten = self._automatikkonten()

        rows = self.db.execute(
            text("""
                SELECT je.id AS beleg, je.entry_date, je.entry_number, je.description AS je_desc,
                       COALESCE(je.period, LEFT(je.entry_date::text, 7)) AS periode,
                       jel.debit_amount, jel.credit_amount, jel.description, jel.cost_center,
                       coa.account_number
                FROM domain_erp.journal_entries je
                JOIN domain_erp.journal_entry_lines jel ON jel.journal_entry_id = je.id
                JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = je.tenant_id
                WHERE je.tenant_id = :tid
                  AND je.status IN ('posted', 'reversed')
                  AND COALESCE(je.period, LEFT(je.entry_date::text, 7)) BETWEEN :von AND :bis
                ORDER BY je.entry_date, je.sequence_number, je.id, jel.id
            """),
            {"tid": self.tenant_id, "von": periode_von, "bis": periode_bis},
        ).mappings().all()

        belege: dict[str, list] = {}
        for r in rows:
            belege.setdefault(str(r["beleg"]), []).append(r)

        if nur_neue and belege:
            exportiert = self.db.execute(text("""
                SELECT beleg_id FROM domain_erp.datev_journalexport_belege
                WHERE tenant_id = :t AND beleg_id = ANY(:belege)
            """), {"t": self.tenant_id, "belege": list(belege)}).scalars()
            for beleg_id in exportiert:
                belege.pop(beleg_id)

        datev_rows: list[list] = []
        total = Decimal("0")
        freigaben_je_tag = {}
        for zeilen in belege.values():
            kopf = zeilen[0]
            tag = date.fromisoformat(str(kopf["entry_date"])[:10])
            belegkonten = {str(z["account_number"]) for z in zeilen}
            if tag not in freigaben_je_tag:
                freigaben_je_tag[tag] = self._bu_freigaben(tag)
            buchungssteuer = self._freigegebene_bu(steuerkonten, freigaben_je_tag[tag], belegkonten)
            try:
                saetze = buchungssaetze([
                    Belegzeile(konto=str(z["account_number"]), soll=Decimal(str(z["debit_amount"] or 0)),
                               haben=Decimal(str(z["credit_amount"] or 0)),
                               kostenstelle=z["cost_center"] or None,
                               text=z["description"] or None)
                    for z in zeilen], buchungssteuer, automatikkonten)
            except BelegNichtAusgeglichen as exc:
                raise ValueError(f"Beleg {kopf['entry_number']} ist nicht ausgeglichen: {exc}") from exc
            except SteuerNichtKonsistent as exc:
                raise ValueError(f"Beleg {kopf['entry_number']}: {exc}") from exc
            entry_date = kopf["entry_date"]
            belegdatum = (entry_date.strftime("%d%m%Y") if hasattr(entry_date, "strftime")
                          else str(entry_date or "")[:10].replace("-", ""))
            for satz in saetze:
                total += satz.betrag
                datev_rows.append([
                    f"{satz.betrag:.2f}".replace(".", ","),
                    "S",
                    satz.konto,
                    satz.gegenkonto,
                    satz.bu or "",
                    belegdatum,
                    str(kopf["entry_number"] or "")[:36],
                    str(satz.text or kopf["je_desc"] or "")[:60],
                    "EUR",
                    (satz.kostenstelle or "")[:36],  # KOST1
                    "",  # KOST2 - Kostentraeger, ggf. erweiterbar
                    str(kopf["periode"] or ""),
                ])

        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";", lineterminator="\n")
        w.writerow(self.DATEV_JOURNAL_HEADER)
        for row in datev_rows:
            w.writerow(row)

        return {
            "filename": f"DATEV_Journal_{periode_von}_{periode_bis}.csv",
            "zeilen": len(datev_rows),
            "belege": len(belege),
            "summe_debit": float(total),
            "csv": buf.getvalue(),
        }, list(belege)

    def journalexport_festschreiben(self, von: str, bis: str, schluessel: str, bearbeiter: str) -> dict:
        """Erzeugt einen belegbezogen einmaligen Stapel. Derselbe Schlüssel liefert das Original."""
        if von > bis:
            raise ValidationFailedError("Die Startperiode liegt nach der Endperiode.")
        parameter = {"t": self.tenant_id, "schluessel": schluessel, "von": von, "bis": bis}
        self.db.execute(text("SELECT pg_advisory_xact_lock(hashtext('datev_journalexport'), hashtext(:t))"), parameter)
        vorhanden = self.db.execute(text("""
            SELECT id, von, bis, snapshot FROM domain_erp.datev_journalexporte
            WHERE tenant_id = :t AND abrufschluessel = :schluessel
        """), parameter).mappings().one_or_none()
        if vorhanden:
            if (vorhanden["von"], vorhanden["bis"]) != (von, bis):
                raise ConflictError("Der Abrufschlüssel gehört zu einem anderen Exportzeitraum.")
            return {**vorhanden["snapshot"], "export_id": vorhanden["id"]}

        try:
            snapshot, belege = self._journalstapel(von, bis, nur_neue=True)
        except ValueError as exc:
            raise ValidationFailedError(str(exc)) from exc
        if not belege:
            raise ConflictError("Im Zeitraum sind keine noch nicht exportierten gebuchten Belege vorhanden.")
        export_id = uuid7()
        self.db.execute(text("""
            INSERT INTO domain_erp.datev_journalexporte
                (id, tenant_id, abrufschluessel, von, bis, snapshot, bearbeiter)
            VALUES (:id, :t, :schluessel, :von, :bis, CAST(:snapshot AS jsonb), :wer)
        """), {**parameter, "id": export_id, "snapshot": json.dumps(snapshot), "wer": bearbeiter})
        self.db.execute(text("""
            INSERT INTO domain_erp.datev_journalexport_belege (tenant_id, beleg_id, export_id)
            SELECT :t, beleg, :export FROM unnest(CAST(:belege AS text[])) AS beleg
        """), {"t": self.tenant_id, "belege": belege, "export": export_id})
        return {**snapshot, "export_id": export_id}
