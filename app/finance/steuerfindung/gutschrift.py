"""Einwaende gegen eine Gutschrift (Selbstfakturierung) am DocFlow-Kopf - Vorgabe 03.12.2026 Abschnitt 4, ERS 15.12.2026.

Die Gutschrift ist ein gebuchter DocFlow-Beleg (``purchase_invoice``, Quelle ``self_billing``). Gegen sie gibt es zwei
verschiedene Einwaende (``domain_docflow.gutschrift_einwaende``):

* **Widerspruch** (§ 14 Abs. 2 Satz 3 UStG): Widerspricht der leistende Unternehmer, verliert die Gutschrift ihre
  Wirkung als Rechnung; der Vorsteuerabzug daraus entfaellt. ``vorsteuer_korrigieren`` bucht die Korrektur - ex nunc
  (BFH XI R 41/20) im Voranmeldungszeitraum des Widerspruchs (Abschn. 14.3 Abs. 4 UStAE; BFH XI R 25/11).
* **Beanstandung**: kaufmaennisch (Menge, Qualitaet, Betrag), ohne Steuerwirkung; wird geklaert oder abgelehnt.

Der Beleg und seine Buchung bleiben unveraendert (GoBD). Solange ein Einwand offen ist, zahlt der Zahlungslauf die
Gutschrift nicht (``app.finance.aufrechnung.EINWAND_OFFEN``). Jeder Schritt steht im Kommandoprotokoll des Belegs.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError

_KOPF = ("SELECT id, doc_number, status, total_tax, total_gross, supplier_id, source_system "
         "FROM domain_docflow.document_headers WHERE tenant_id = :t AND id = :id AND doc_type = 'purchase_invoice' "
         "AND deleted_at IS NULL")
_KOPF_GESPERRT = _KOPF + " FOR UPDATE"
ANLAESSE = {"menge": "Menge", "qualitaet": "Qualität", "betrag": "Betrag", "sonstiges": "Sonstiges"}


def _gutschrift(db: Session, tenant_id: str, header_id: str, *, sperren: bool = False) -> dict[str, Any]:
    """Der Kopf der Gutschrift - nur eine gebuchte Gutschrift im Gutschriftsverfahren nimmt Einwaende an."""
    abfrage = _KOPF_GESPERRT if sperren else _KOPF
    zeile = db.execute(text(abfrage), {"t": tenant_id, "id": header_id}).mappings().first()
    if not zeile or zeile["source_system"] != "self_billing":
        raise EntityNotFoundError("Gutschrift", header_id)
    return dict(zeile)


def _protokoll(db: Session, tenant_id: str, header_id: str, kommando: str, wer: Optional[str],
               daten: dict[str, Any]) -> None:
    from app.services.docflow_service import DocflowService

    DocflowService(db, tenant_id, wer or "system")._protokolliere(kommando, header_id, daten)


def ist_gutschrift(header: dict[str, Any]) -> bool:
    return str(header.get("doc_type") or "") == "purchase_invoice" and \
        str(header.get("source_system") or "") == "self_billing"


def einwaende(db: Session, tenant_id: str, header_id: str) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(
        "SELECT id, art, anlass, grund, betrag, erfasst_von, erfasst_am, stand, ergebnis, erledigt_von, erledigt_am, "
        "korrektur_journal_id FROM domain_docflow.gutschrift_einwaende WHERE tenant_id = :t AND header_id = :h "
        "ORDER BY erfasst_am, id"), {"t": tenant_id, "h": header_id}).mappings().fetchmany(200)]


def stand_der_gutschrift(db: Session, tenant_id: str, header_id: str) -> Optional[dict[str, Any]]:
    """Kurzstand fuer die Ernteannahme: Nummer, Belegstand, Brutto, offene Einwaende."""
    kopf = db.execute(text(
        "SELECT doc_number, status, total_gross FROM domain_docflow.document_headers "
        "WHERE tenant_id = :t AND id = :id AND deleted_at IS NULL"), {"t": tenant_id, "id": header_id}).mappings().first()
    if not kopf:
        return None
    offen = [e for e in einwaende(db, tenant_id, header_id) if e["stand"] == "offen"]
    return {"beleg_id": header_id, "invoice_number": str(kopf["doc_number"]), "status": str(kopf["status"]),
            "total_gross_amount_eur": float(kopf["total_gross"] or 0),
            "offene_einwaende": [e["art"] for e in offen]}


def widerspruch_erfassen(db: Session, tenant_id: str, header_id: str, grund: str,
                         von: Optional[str] = None) -> dict[str, Any]:
    if not (grund or "").strip() or len(grund.strip()) < 3:
        raise ValidationFailedError("Der Widerspruch braucht einen Grund.")
    kopf = _gutschrift(db, tenant_id, header_id, sperren=True)
    if kopf["status"] != "posted":
        raise ValidationFailedError("Widerspruch nur gegen eine gebuchte Gutschrift.")
    if db.execute(text("SELECT 1 FROM domain_docflow.gutschrift_einwaende WHERE tenant_id = :t AND header_id = :h "
                       "AND art = 'widerspruch'"), {"t": tenant_id, "h": header_id}).first():
        raise ValidationFailedError("Gegen diese Gutschrift ist bereits Widerspruch erfasst.")
    einwand = db.execute(text(
        "INSERT INTO domain_docflow.gutschrift_einwaende (tenant_id, header_id, art, grund, erfasst_von) "
        "VALUES (:t, :h, 'widerspruch', :g, :v) RETURNING id"),
        {"t": tenant_id, "h": header_id, "g": grund.strip(), "v": von or "system"}).scalar()
    _protokoll(db, tenant_id, header_id, "gutschrift_widerspruch", von,
               {"einwand": str(einwand), "grund": grund.strip(), "vorsteuer": str(kopf["total_tax"])})
    return {"gutschrift": header_id, "einwand": str(einwand), "rechnungswirkung": False, "vorsteuer_korrektur": "offen",
            "hinweis": "Vorsteuerabzug aus dieser Gutschrift entfaellt (§ 14 Abs. 2 Satz 3 UStG) - Korrektur offen."}


def vorsteuer_korrigieren(db: Session, tenant_id: str, header_id: str, gegenkonto: str,
                          wer: Optional[str] = None) -> dict[str, Any]:
    """Bucht die Vorsteuerkorrektur nach Widerspruch und schliesst den Widerspruch (``erledigt``).

    Umgekehrt wird genau die Vorsteuer, die die Buchung der Gutschrift abgezogen hat (Zeilen auf Vorsteuerkonten der
    Steuerschluessel): Vorsteuerkonto im Haben, ``gegenkonto`` im Soll. Das Gegenkonto ist eine fachliche Entscheidung
    (z. B. Forderung an den Lieferanten bis zur korrekten Rechnung oder Verrechnungskonto) und wird nicht geraten.
    Buchungsdatum ist der Tag des Widerspruchs. Die Gutschrift und ihre Buchung bleiben unveraendert.
    """
    from app.services.finance_transaction_service import FinanceTransactionService

    gegenkonto = (gegenkonto or "").strip()
    if not gegenkonto:
        raise ValidationFailedError("Die Vorsteuerkorrektur braucht ein Gegenkonto.")
    kopf = _gutschrift(db, tenant_id, header_id, sperren=True)
    einwand = db.execute(text(
        "SELECT id, erfasst_am, stand FROM domain_docflow.gutschrift_einwaende WHERE tenant_id = :t AND header_id = :h "
        "AND art = 'widerspruch' FOR UPDATE"), {"t": tenant_id, "h": header_id}).mappings().first()
    if not einwand:
        raise ValidationFailedError("Ohne Widerspruch keine Vorsteuerkorrektur.")
    if einwand["stand"] != "offen":
        raise ValidationFailedError("Die Vorsteuerkorrektur ist nicht offen.")
    vorsteuerkonten = {str(k) for k in db.execute(text(
        "SELECT DISTINCT debit_account FROM domain_erp.tax_keys WHERE tenant_id = :t AND debit_account IS NOT NULL "
        "AND debit_account <> ''"), {"t": tenant_id}).scalars().fetchmany(500)}
    if gegenkonto in vorsteuerkonten:
        raise ValidationFailedError("Das Gegenkonto darf kein Vorsteuerkonto sein.")
    buchung = db.execute(text(
        "SELECT journal_entry_id FROM domain_docflow.document_postings WHERE tenant_id = :t AND header_id = :h "
        "AND posting_type = 'post' AND journal_entry_id IS NOT NULL ORDER BY posted_at LIMIT 1"),
        {"t": tenant_id, "h": header_id}).scalar()
    abgezogen: dict[str, Decimal] = {}
    if buchung:
        for konto, betrag in db.execute(text(
                "SELECT coa.account_number, COALESCE(SUM(jel.debit_amount), 0) - COALESCE(SUM(jel.credit_amount), 0) "
                "FROM domain_erp.journal_entry_lines jel "
                "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id AND je.tenant_id = :t "
                "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t "
                "WHERE je.id = :je AND coa.account_number = ANY(:konten) GROUP BY coa.account_number"),
                {"t": tenant_id, "je": buchung, "konten": sorted(vorsteuerkonten)}).fetchmany(50):
            if Decimal(str(betrag)) > Decimal("0"):
                abgezogen[str(konto)] = Decimal(str(betrag)).quantize(Decimal("0.01"))
    nummer = str(kopf["doc_number"])
    journal_id = None
    if abgezogen:
        fin = FinanceTransactionService(db, tenant_id, commit_on_success=False)
        tag = einwand["erfasst_am"].date() if hasattr(einwand["erfasst_am"], "date") else einwand["erfasst_am"]
        summe = sum(abgezogen.values(), Decimal("0"))
        zeilen = [{"account_id": fin.account_id_for_number(konto), "debit_amount": 0, "credit_amount": float(betrag),
                   "description": f"Vorsteuerkorrektur Widerspruch {nummer}"}
                  for konto, betrag in sorted(abgezogen.items())]
        zeilen.append({"account_id": fin.account_id_for_number(gegenkonto), "debit_amount": float(summe),
                       "credit_amount": 0, "description": f"Gegenbuchung Vorsteuerkorrektur {nummer}"})
        journal = fin.create(entry_number=f"WS-{nummer}"[:20],
                             description=f"Vorsteuerkorrektur nach Widerspruch (§ 14 Abs. 2 Satz 3 UStG) {nummer}",
                             entry_date=tag, lines=zeilen, reference=nummer,
                             source="gutschrift_widerspruch", document_type="VST_KORREKTUR",
                             period=tag.strftime("%Y-%m"))
        fin.post(str(journal.id), wer)
        journal_id = str(journal.id)
    db.execute(text(
        "UPDATE domain_docflow.gutschrift_einwaende SET stand = 'erledigt', erledigt_am = now(), erledigt_von = :w, "
        "korrektur_journal_id = :j, ergebnis = :e WHERE tenant_id = :t AND id = :id"),
        {"t": tenant_id, "id": einwand["id"], "j": journal_id, "w": wer or "system",
         "e": f"Vorsteuer korrigiert, Gegenkonto {gegenkonto}" if abgezogen else "Keine gebuchte Vorsteuer."})
    _protokoll(db, tenant_id, header_id, "gutschrift_vorsteuerkorrektur", wer,
               {"einwand": str(einwand["id"]), "journal": journal_id,
                "vorsteuer": {k: str(v) for k, v in abgezogen.items()}})
    return {"gutschrift": header_id, "vorsteuer_korrektur": "erledigt", "journal_id": journal_id,
            "korrigiert": {k: str(v) for k, v in abgezogen.items()},
            "hinweis": None if abgezogen else "Die Gutschrift hatte keine gebuchte Vorsteuer - nichts zu buchen."}


def beanstanden(db: Session, tenant_id: str, header_id: str, anlass: str, grund: str,
                betrag: Optional[Decimal] = None, von: Optional[str] = None) -> dict[str, Any]:
    """Kaufmaennische Beanstandung (Menge, Qualitaet, Betrag): sperrt die Zahlung bis zur Klaerung."""
    if anlass not in ANLAESSE:
        raise ValidationFailedError("Anlass der Beanstandung: Menge, Qualität, Betrag oder Sonstiges.")
    if len((grund or "").strip()) < 3:
        raise ValidationFailedError("Die Beanstandung braucht eine Begründung.")
    if betrag is not None and Decimal(str(betrag)) <= 0:
        raise ValidationFailedError("Der beanstandete Betrag muss positiv sein.")
    kopf = _gutschrift(db, tenant_id, header_id, sperren=True)
    if kopf["status"] != "posted":
        raise ValidationFailedError("Beanstandet wird nur eine gebuchte Gutschrift.")
    einwand = db.execute(text(
        "INSERT INTO domain_docflow.gutschrift_einwaende (tenant_id, header_id, art, anlass, grund, betrag, "
        "erfasst_von) VALUES (:t, :h, 'beanstandung', :a, :g, :b, :v) RETURNING id"),
        {"t": tenant_id, "h": header_id, "a": anlass, "g": grund.strip(), "b": betrag, "v": von or "system"}).scalar()
    _protokoll(db, tenant_id, header_id, "gutschrift_beanstandung", von,
               {"einwand": str(einwand), "anlass": anlass, "grund": grund.strip(),
                "betrag": str(betrag) if betrag is not None else None})
    return {"gutschrift": header_id, "einwand": str(einwand), "stand": "offen",
            "hinweis": "Die Gutschrift wird bis zur Klärung nicht bezahlt."}


def beanstandung_klaeren(db: Session, tenant_id: str, header_id: str, ergebnis: str, *, anerkannt: bool,
                         wer: Optional[str] = None) -> dict[str, Any]:
    """Schliesst die aelteste offene Beanstandung: anerkannt (Korrektur folgt als eigener Beleg) oder abgelehnt."""
    if len((ergebnis or "").strip()) < 3:
        raise ValidationFailedError("Die Klärung braucht ein Ergebnis.")
    _gutschrift(db, tenant_id, header_id, sperren=True)
    einwand = db.execute(text(
        "SELECT id FROM domain_docflow.gutschrift_einwaende WHERE tenant_id = :t AND header_id = :h "
        "AND art = 'beanstandung' AND stand = 'offen' ORDER BY erfasst_am, id LIMIT 1 FOR UPDATE"),
        {"t": tenant_id, "h": header_id}).scalar()
    if not einwand:
        raise ValidationFailedError("Es gibt keine offene Beanstandung.")
    stand = "erledigt" if anerkannt else "abgelehnt"
    db.execute(text(
        "UPDATE domain_docflow.gutschrift_einwaende SET stand = :s, ergebnis = :e, erledigt_am = now(), "
        "erledigt_von = :w WHERE tenant_id = :t AND id = :id"),
        {"t": tenant_id, "id": einwand, "s": stand, "e": ergebnis.strip(), "w": wer or "system"})
    _protokoll(db, tenant_id, header_id, "gutschrift_beanstandung_geklaert", wer,
               {"einwand": str(einwand), "stand": stand, "ergebnis": ergebnis.strip()})
    return {"gutschrift": header_id, "einwand": str(einwand), "stand": stand}
