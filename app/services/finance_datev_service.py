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
from decimal import Decimal
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session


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

    # ── INT-DATEV-001: Journal-Export als Buchungssaetze ────────────────────

    DATEV_JOURNAL_HEADER = [
        "Umsatz", "Soll/Haben", "Konto", "Gegenkonto", "BU-Schlüssel",
        "Belegdatum", "Belegfeld1", "Buchungstext", "Währung",
        "KOST1", "KOST2", "Periode",
    ]

    def export_journal(self, periode_von: str, periode_bis: str) -> dict:
        """Gebuchte Belege der Perioden als DATEV-Buchungssaetze (``app.finance.datev_buchungssatz``).

        Je Beleg Konto und Gegenkonto, Personenkonto statt Sammelkonto, Steuer brutto mit BU-Schluessel eingerechnet
        (auf Automatikkonten ohne). Eroeffnungsbuchungen (Saldenvortrag) gehoeren nicht in den Buchungsstapel. Bis
        30.11.2026 las die Abfrage eine Spalte, die es nicht gibt (``cost_center_id``) - der Export scheiterte immer;
        davor stand die Konto-UUID als Konto und kein Gegenkonto.
        """
        from app.finance.datev_buchungssatz import Steuerschluessel, Zeile, zerlege
        from app.finance.jahresabschluss import zerlege_periode

        zerlege_periode(periode_von)
        zerlege_periode(periode_bis)
        rows = self.db.execute(
            text("""
                SELECT je.id, je.entry_date, je.entry_number, je.description AS je_desc, je.period,
                       coa.account_number, jel.debit_amount, jel.credit_amount, jel.partner_konto, jel.tax_code,
                       jel.cost_center, jel.description
                FROM domain_erp.journal_entries je
                JOIN domain_erp.journal_entry_lines jel ON jel.journal_entry_id = je.id
                JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = je.tenant_id
                WHERE je.tenant_id = :tid
                  AND je.status IN ('posted', 'reversed')
                  AND je.period BETWEEN :von AND :bis
                  AND je.source IS DISTINCT FROM 'saldenvortrag'
                ORDER BY je.entry_date, je.sequence_number, je.id, jel.line_number, jel.id
            """),
            {"tid": self.tenant_id, "von": periode_von, "bis": periode_bis},
        ).mappings().all()
        schluessel = []
        for code, satz, ust, vst, erloes, aufwand in self.db.execute(text(
                "SELECT code, steuersatz, credit_account, debit_account, revenue_account, expense_account "
                "FROM domain_erp.tax_keys WHERE tenant_id = :tid AND active"), {"tid": self.tenant_id}):
            satz = Decimal(str(satz))
            if ust or erloes:
                schluessel.append(Steuerschluessel(code=str(code), satz=satz, steuerkonto=ust, bemessungskonto=erloes))
            if vst or aufwand:
                schluessel.append(Steuerschluessel(code=str(code), satz=satz, steuerkonto=vst, bemessungskonto=aufwand))
        automatik = {str(nr) for (nr,) in self.db.execute(text(
            "SELECT account_number FROM domain_erp.chart_of_accounts WHERE tenant_id = :tid "
            "AND COALESCE(datev_automatikkonto, false)"), {"tid": self.tenant_id})}

        belege: dict[str, list] = {}
        for r in rows:
            belege.setdefault(str(r["id"]), []).append(r)
        datev_rows: list[list] = []
        hinweise: list[str] = []
        summe = Decimal("0")
        for zeilen in belege.values():
            kopf = zeilen[0]
            teil = zerlege([Zeile(konto=str(z["account_number"]), soll=Decimal(str(z["debit_amount"] or 0)),
                                  haben=Decimal(str(z["credit_amount"] or 0)), partner_konto=z["partner_konto"],
                                  tax_code=z["tax_code"], text=str(z["description"] or ""),
                                  kostenstelle=z["cost_center"]) for z in zeilen],
                           schluessel, automatik, belegtext=str(kopf["je_desc"] or ""))
            hinweise += [f"{kopf['entry_number']}: {h}" for h in teil.hinweise]
            tag = kopf["entry_date"]
            belegdatum = tag.strftime("%d%m%Y") if hasattr(tag, "strftime") else str(tag or "")[:10].replace("-", "")
            for satz in teil.saetze:
                summe += satz.umsatz
                datev_rows.append([
                    f"{satz.umsatz:.2f}".replace(".", ","), "S", satz.soll_konto, satz.haben_konto, satz.bu,
                    belegdatum, str(kopf["entry_number"] or "")[:36], satz.text, "EUR", satz.kost1[:36], "",
                    str(kopf["period"] or ""),
                ])

        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";", lineterminator="\n")
        w.writerow(self.DATEV_JOURNAL_HEADER)
        for row in datev_rows:
            w.writerow(row)

        return {
            "filename": f"DATEV_Journal_{periode_von}_{periode_bis}.csv",
            "zeilen": len(datev_rows),
            "summe_umsatz": float(summe),
            "hinweise": hinweise,
            "csv": buf.getvalue(),
        }
