"""Geldtransit zwischen Kasse und Bank (ADR-FIN-CASH-001, GT-01 bis GT-04).

Bargeld, das die Kasse zur Bank bringt (Entnahme ``bank``) oder als Wechselgeld von der Bank holt (Einlage ``bank``),
geht zweistufig ueber den Geldtransit Kasse/Bank (ABN-01: Kontenrolle GELDTRANSIT_KASSE_BANK, SKR03 1361 / SKR04 1461,
je Kasse konfigurierbar), erfolgsneutral und ohne Umsatzsteuer:

1. **Tagesabschluss:** Geldtransit an Kasse (Einzahlung) bzw. Kasse an Geldtransit (Wechselgeld), je Vorgang mit seiner
   **Transitreferenz** (``GT-`` und zehn Zeichen der Vorgangskennung). Sie steht auf Beleg und Buchungszeile und gehoert
   in den Verwendungszweck der Einzahlung.
2. **Kontoauszug:** Die Bankzeile wird dem Vorgang zugeordnet und bucht Bank an Geldtransit bzw. Geldtransit an Bank,
   zum Buchungstag der Bank (ueber den Jahreswechsel in die Periode der Bank).

Eine Bankzeile wird genau einmal zugeordnet; ein Vorgang kann in Teilbetraegen bestaetigt werden, nie ueber seinen
Betrag hinaus. Was nicht bestaetigt ist, bleibt offen stehen (``offene``), auch ueber Monats- und Jahreswechsel, und
wird nie still ausgebucht. ``automatisch_abgleichen`` ordnet nur eindeutige Treffer zu (Referenz im Verwendungszweck,
Betrag gleich dem offenen Betrag). Eine falsche Bestaetigung wird storniert (Gegenbuchung, ``pos_transit_storni``),
nie geloescht; Abgleiche und Storni werden nur fortgeschrieben (Trigger ``pos_transit_abgleich_fest``).
``kontrolle`` legt alte offene Betraege und Teilbestaetigungen als Befund in den Pruefkorb (FIN-CONTROL-001).
"""
from __future__ import annotations

import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text

from app.core.business_time import business_today
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError

CENT = Decimal("0.01")
_REFERENZ = re.compile(r"\bGT-[0-9A-F]{10}\b")

#: Transitvorgaenge gebuchter Echttage mit bestaetigtem Betrag (ein Testtag wird nie gebucht und hat keinen Transit).
_SQL_TRANSITE = text("""
    SELECT b.id::text AS id, b.art, b.betrag, b.grund, b.erstellt_am, t.datum, t.kasse_id,
           COALESCE((SELECT sum(a.betrag) FROM domain_pos.pos_transit_abgleiche a
                     WHERE a.tenant_id = b.tenant_id AND a.bewegung_id = b.id
                       AND NOT EXISTS (SELECT 1 FROM domain_pos.pos_transit_storni s
                                       WHERE s.tenant_id = a.tenant_id AND s.abgleich_id = a.id)), 0) AS bestaetigt
    FROM domain_pos.pos_kassenbewegungen b
    JOIN domain_pos.pos_tagesabschluesse t ON t.id = b.kassentag_id AND t.tenant_id = b.tenant_id
    WHERE b.tenant_id = :t AND b.zweck = 'bank' AND t.status = 'ABGESCHLOSSEN' AND t.journal_id IS NOT NULL
      AND NOT t.simuliert
    ORDER BY b.lfd  -- Erfassungsfolge, nicht die Serveruhr (kann zurueckspringen)
""")
_SQL_ABGLEICH_NEU = text("""
    INSERT INTO domain_pos.pos_transit_abgleiche
        (id, tenant_id, bewegung_id, statement_line_id, betrag, journal_id, bestaetigt_von, folge)
    VALUES (CAST(:id AS uuid), :t, CAST(:bewegung AS uuid), :zeile, :betrag, :journal, :wer, :folge)
""")
#: Zuordnungen einer Bankzeile; eine stornierte zaehlt fuer die Folge mit, nie fuer den bestaetigten Betrag.
_SQL_ZUORDNUNGEN_DER_ZEILE = text("""
    SELECT a.id::text AS id, a.folge, EXISTS (SELECT 1 FROM domain_pos.pos_transit_storni s
                                               WHERE s.tenant_id = a.tenant_id AND s.abgleich_id = a.id) AS storniert
    FROM domain_pos.pos_transit_abgleiche a WHERE a.tenant_id = :t AND a.statement_line_id = :zeile
""")
#: Ab so vielen Tagen ohne Bankbestaetigung gehoert ein offener Transit in den Pruefkorb.
KLAERFRIST_TAGE = 5


def transitreferenz(bewegung_id: str) -> str:
    """Eindeutige, lesbare Referenz eines Transitvorgangs aus seiner Kennung (fuer den Verwendungszweck)."""
    return "GT-" + uuid.UUID(str(bewegung_id)).hex[:10].upper()


def mit_transitreferenz(bewegung: dict[str, Any]) -> dict[str, Any]:
    """Kassenbewegung um ihre Transitreferenz ergaenzen; nur Bargeld zwischen Kasse und Bank hat eine."""
    referenz = transitreferenz(bewegung["id"]) if bewegung.get("zweck") == "bank" else None
    return {**bewegung, "transitreferenz": referenz}


def _als_datum(wert: Any) -> date:
    return wert if isinstance(wert, date) else date.fromisoformat(str(wert)[:10])


def referenzen_im_text(*texte: str | None) -> set[str]:
    """Transitreferenzen in Verwendungszweck und Referenz einer Bankzeile."""
    return {treffer for t in texte if t for treffer in _REFERENZ.findall(t.upper())}


class Geldtransit:
    def __init__(self, db, tenant_id: str, akteur: str) -> None:
        self.db, self.tenant_id, self.akteur = db, tenant_id, akteur

    def vorgaenge(self) -> list[dict[str, Any]]:
        zeilen = []
        for z in self.db.execute(_SQL_TRANSITE, {"t": self.tenant_id}).mappings():
            betrag, bestaetigt = Decimal(str(z["betrag"])), Decimal(str(z["bestaetigt"]))
            zeilen.append({
                "id": transitreferenz(z["id"]), "bewegung_id": z["id"], "transitreferenz": transitreferenz(z["id"]),
                "richtung": "zur_bank" if z["art"] == "entnahme" else "von_der_bank",
                "betrag": betrag, "bestaetigt": bestaetigt, "offen": betrag - bestaetigt,
                "kasse": z["kasse_id"], "datum": z["datum"], "grund": z["grund"]})
        return zeilen

    def uebersicht(self) -> list[dict[str, Any]]:
        """Alle Transitvorgaenge, neueste zuerst; offene mit Vorschlaegen (die Maske storniert auch Bestaetigtes)."""
        offen = {v["transitreferenz"]: v for v in self.offene()}
        alle = [offen.get(v["transitreferenz"], v | {"vorschlaege": []}) for v in self.vorgaenge()]
        return list(reversed(alle))

    def offene(self) -> list[dict[str, Any]]:
        """Offene Transitbetraege mit Vorschlaegen: ungeklaerte Bankzeilen, deren Text die Referenz nennt."""
        offen = [v for v in self.vorgaenge() if v["offen"] > 0]
        if not offen:
            return []
        zeilen = self.db.execute(text(
            "SELECT id, amount, booking_date, reference, remittance_info FROM domain_erp.bank_statement_lines "
            "WHERE tenant_id = :t AND COALESCE(status, 'UNMATCHED') = 'UNMATCHED' AND matched_op_id IS NULL"),
            {"t": self.tenant_id}).mappings().all()
        for v in offen:
            v["vorschlaege"] = [
                {"line_id": str(z["id"]), "betrag": Decimal(str(z["amount"])), "buchungstag": z["booking_date"]}
                for z in zeilen if v["transitreferenz"] in referenzen_im_text(z["reference"], z["remittance_info"])]
        return offen

    def _transitkonto(self, referenz: str, richtung: str) -> str:
        """Das Konto, auf dem der Tagesabschluss den Transit gebucht hat (ABN-01: je Kasse konfigurierbar) - die
        Bestaetigung gleicht genau dieses Konto aus, nie ein aus dem Kontenrahmen geratenes."""
        konten = self.db.execute(text(
            "SELECT DISTINCT a.account_number FROM domain_erp.journal_entry_lines l "
            "JOIN domain_erp.journal_entries e ON e.id = l.journal_entry_id AND e.tenant_id = l.tenant_id "
            "JOIN domain_erp.chart_of_accounts a ON a.id = l.account_id "
            "WHERE l.tenant_id = :t AND e.source = 'POS' AND l.reference = :r "
            "AND (CASE WHEN :zur THEN l.debit_amount > 0 ELSE l.credit_amount > 0 END)"),
            {"t": self.tenant_id, "r": referenz, "zur": richtung == "zur_bank"}).scalars().all()
        if len(konten) != 1:
            raise ValidationFailedError(f"{referenz}: Transitkonto des Tagesabschlusses nicht eindeutig ({len(konten)}).")
        return str(konten[0])

    def vorschlag(self, referenz: str) -> str:
        """Die eine ungeklaerte Bankzeile, die die Referenz nennt und den offenen Betrag nicht uebersteigt - nie geraten."""
        vorgang = next((v for v in self.offene() if v["transitreferenz"] == (referenz or "").strip().upper()), None)
        if vorgang is None:
            raise EntityNotFoundError("Offener Transitvorgang", referenz)
        passend = [v["line_id"] for v in vorgang["vorschlaege"] if abs(v["betrag"]) <= vorgang["offen"]]
        if len(passend) != 1:
            raise ValidationFailedError(
                f"{vorgang['transitreferenz']}: " + ("keine Bankzeile nennt die Referenz - Kontoauszugszeile angeben."
                                                     if not passend else
                                                     f"{len(passend)} Bankzeilen nennen die Referenz - eine angeben."))
        return passend[0]

    def bestaetigen(self, referenz: str, line_id: str | None = None, *, automatisch: bool = False) -> dict[str, Any]:
        """Kontoauszugszeile einem Transitvorgang zuordnen und Bank gegen Geldtransit buchen (GT-03: genau einmal).
        Ohne Commit: der Aufrufer schreibt Buchung, Abgleich und Bankzeile gemeinsam fest."""
        from app.finance.zahlungsbuchung import bankkonto_des_auszugs
        from app.services.finance_transaction_service import FinanceTransactionService

        referenz = (referenz or "").strip().upper()
        line_id = line_id or self.vorschlag(referenz)
        vorgang = next((v for v in self.vorgaenge() if v["transitreferenz"] == referenz), None)
        if vorgang is None:
            raise EntityNotFoundError("Transitvorgang", referenz)
        self.db.execute(text("SELECT 1 FROM domain_pos.pos_kassenbewegungen WHERE tenant_id = :t "
                             "AND id = CAST(:id AS uuid) FOR UPDATE"), {"t": self.tenant_id, "id": vorgang["bewegung_id"]})
        zeile = self.db.execute(text(
            "SELECT id, statement_id, amount, booking_date, status, matched_op_id FROM domain_erp.bank_statement_lines "
            "WHERE tenant_id = :t AND id = :id FOR UPDATE"), {"t": self.tenant_id, "id": line_id}).mappings().first()
        if not zeile:
            raise EntityNotFoundError("Kontoauszugszeile", line_id)
        bisher = self.db.execute(_SQL_ZUORDNUNGEN_DER_ZEILE, {"t": self.tenant_id, "zeile": str(zeile["id"])}).mappings().all()
        if (zeile["status"] not in (None, "UNMATCHED") or zeile["matched_op_id"]
                or any(not z["storniert"] for z in bisher)):
            raise ConflictError("Kontoauszugszeile ist schon zugeordnet.")
        folge = max((z["folge"] for z in bisher), default=-1) + 1
        bank = Decimal(str(zeile["amount"])).quantize(CENT)
        if (bank > 0) != (vorgang["richtung"] == "zur_bank") or bank == 0:
            richtung = "Gutschrift" if vorgang["richtung"] == "zur_bank" else "Belastung"
            raise ValidationFailedError(f"{referenz} erwartet eine {richtung} auf dem Kontoauszug.")
        betrag = abs(bank)
        if betrag > vorgang["offen"]:
            raise ValidationFailedError(f"{referenz}: Bankbetrag {betrag} uebersteigt den offenen Betrag {vorgang['offen']}.")
        fin = FinanceTransactionService(self.db, self.tenant_id, commit_on_success=False)
        transit = fin.account_id_for_number(self._transitkonto(referenz, vorgang["richtung"]))
        bankkonto = fin.account_id_for_number(bankkonto_des_auszugs(self.db, self.tenant_id, str(zeile["statement_id"])))
        soll, haben = (bankkonto, transit) if vorgang["richtung"] == "zur_bank" else (transit, bankkonto)
        text_ = f"Geldtransit {referenz} bestaetigt"
        tag = zeile["booking_date"]
        eintrag = fin.create(
            entry_number=f"GT{referenz[3:]}-{str(zeile['id'])[:5]}{folge}"[:20], description=text_, entry_date=tag,
            lines=[{"account_id": soll, "debit_amount": float(betrag), "credit_amount": 0, "description": text_,
                    "reference": referenz},
                   {"account_id": haben, "debit_amount": 0, "credit_amount": float(betrag), "description": text_,
                    "reference": referenz}],
            reference=referenz, source="geldtransit", document_type="ZAHLUNG", period=tag.isoformat()[:7])
        fin.post(str(eintrag.id), self.akteur)
        self.db.execute(_SQL_ABGLEICH_NEU, {"id": str(uuid.uuid4()), "t": self.tenant_id,
                                            "bewegung": vorgang["bewegung_id"], "zeile": str(zeile["id"]),
                                            "betrag": betrag, "journal": str(eintrag.id), "wer": self.akteur,
                                            "folge": folge})
        self.db.execute(text("UPDATE domain_erp.bank_statement_lines SET status = 'MATCHED', updated_at = now() "
                             "WHERE tenant_id = :t AND id = :id"), {"t": self.tenant_id, "id": line_id})
        self.db.execute(text("INSERT INTO domain_erp.bank_matches (id, tenant_id, statement_line_id, op_id, confidence, "
                             "match_type, auto_matched, matched_at, matched_by, status) VALUES (gen_random_uuid()::text, "
                             ":t, :line, NULL, 1, 'KASSENTRANSIT', :auto, now(), :wer, 'confirmed')"),
                        {"t": self.tenant_id, "line": line_id, "wer": self.akteur, "auto": automatisch})
        ergebnis = next(v for v in self.vorgaenge() if v["transitreferenz"] == referenz)
        if ergebnis["offen"] > 0:  # Teilbestaetigung: der Rest ist eine Differenz zur Klaerung
            self._befund(vorgang["bewegung_id"], "transit_differenz", ergebnis["offen"],
                         f"{referenz}: Bank bestaetigt {ergebnis['bestaetigt']} von {ergebnis['betrag']}, "
                         f"{ergebnis['offen']} offen.")
        return ergebnis | {"journal_id": str(eintrag.id)}

    def stornieren(self, referenz: str, line_id: str, grund: str) -> dict[str, Any]:
        """Falsche Bankbestaetigung mit Gegenbuchung stornieren (GoBD: nie loeschen); die Bankzeile ist danach wieder
        frei, der Betrag wieder offen. Ohne Commit, wie ``bestaetigen``."""
        from app.services.finance_transaction_service import FinanceTransactionService

        referenz, grund = (referenz or "").strip().upper(), (grund or "").strip()
        if len(grund) < 3:
            raise ValidationFailedError("Storno braucht eine Begruendung.")
        abgleich = self.db.execute(text(
            "SELECT a.id::text AS id, a.journal_id, a.bewegung_id::text AS bewegung_id FROM domain_pos.pos_transit_abgleiche a "
            "WHERE a.tenant_id = :t AND a.statement_line_id = :zeile AND NOT EXISTS (SELECT 1 FROM "
            "domain_pos.pos_transit_storni s WHERE s.tenant_id = a.tenant_id AND s.abgleich_id = a.id) FOR UPDATE"),
            {"t": self.tenant_id, "zeile": line_id}).mappings().first()
        if not abgleich or transitreferenz(abgleich["bewegung_id"]) != referenz:
            raise EntityNotFoundError("Bestaetigung", f"{referenz}/{line_id}")
        fin = FinanceTransactionService(self.db, self.tenant_id, commit_on_success=False)
        _, gegen = fin.reverse(abgleich["journal_id"], f"Geldtransit {referenz}: {grund}")
        self.db.execute(text(
            "INSERT INTO domain_pos.pos_transit_storni (id, tenant_id, abgleich_id, grund, journal_id, storniert_von) "
            "VALUES (CAST(:id AS uuid), :t, CAST(:a AS uuid), :g, :j, :wer)"),
            {"id": str(uuid.uuid4()), "t": self.tenant_id, "a": abgleich["id"], "g": grund, "j": str(gegen.id),
             "wer": self.akteur})
        self.db.execute(text("UPDATE domain_erp.bank_statement_lines SET status = 'UNMATCHED', updated_at = now() "
                             "WHERE tenant_id = :t AND id = :id"), {"t": self.tenant_id, "id": line_id})
        self.db.execute(text("UPDATE domain_erp.bank_matches SET status = 'reversed' WHERE tenant_id = :t "
                             "AND statement_line_id = :id AND match_type = 'KASSENTRANSIT' AND status = 'confirmed'"),
                        {"t": self.tenant_id, "id": line_id})
        return next(v for v in self.vorgaenge() if v["transitreferenz"] == referenz) | {"journal_id": str(gegen.id)}

    def automatisch_abgleichen(self) -> list[dict[str, Any]]:
        """Bankabgleich ohne Rueckfrage nur bei eindeutigem Treffer: genau eine ungeklaerte Bankzeile nennt die
        Referenz und ihr Betrag ist der offene Betrag in der richtigen Richtung. Alles andere bleibt zur Klaerung."""
        erledigt = []
        for v in self.offene():
            passend = [z for z in v["vorschlaege"] if abs(z["betrag"]) == v["offen"]
                       and (z["betrag"] > 0) == (v["richtung"] == "zur_bank")]
            if len(passend) == 1 and len(v["vorschlaege"]) == 1:
                erledigt.append(self.bestaetigen(v["transitreferenz"], passend[0]["line_id"], automatisch=True))
        return erledigt

    def kontrolle(self, heute: date | None = None) -> int:
        """Offene Transitbetraege aelter als ``KLAERFRIST_TAGE`` als Befund in den Pruefkorb (einmal je Vorgang)."""
        heute = heute or business_today()
        neu = 0
        for v in self.offene():
            if v["datum"] and (heute - _als_datum(v["datum"])).days >= KLAERFRIST_TAGE:
                neu += self._befund(v["bewegung_id"], "transit_offen", v["offen"],
                                    f"{v['transitreferenz']}: {v['offen']} seit {_als_datum(v['datum']).isoformat()} "
                                    "ohne Bankbestaetigung.")
        return neu

    def _befund(self, bewegung_id: str, code: str, betrag: Decimal, text_: str) -> int:
        return self.db.execute(text(
            "INSERT INTO domain_docflow.control_findings (tenant_id, subject_type, subject_id, action, code, severity, "
            "text, amount, actor) VALUES (:t, 'kassentransit', :id, 'post', :c, 'warnung', :txt, :betrag, NULL) "
            "ON CONFLICT ON CONSTRAINT control_findings_einmal DO NOTHING"),
            {"t": self.tenant_id, "id": bewegung_id, "c": code, "txt": text_, "betrag": betrag}).rowcount
