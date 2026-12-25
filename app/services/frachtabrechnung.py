"""LO-10: Frachtabrechnung mit dem Spediteur - Sammelabrechnung ueber mehrere Touren und Gutschrift.

Zwei Belegarten, ein Weg:

* ``rechnung`` - die Eingangsrechnung des Spediteurs; ihre Nummer vergibt der Spediteur.
* ``gutschrift`` - der Mandant rechnet die Fracht selbst ab (``§ 14 Abs. 2 Satz 2 UStG``); der Beleg heisst
  "Gutschrift" (``§ 14 Abs. 4 Nr. 10 UStG``), die Nummer vergibt das System.

Ein Beleg nennt eine oder mehrere Touren mit ihrem Nettoanteil. Jede Tour gehoert dem Mandanten (sonst 404) und ist
noch nicht abgerechnet (sonst 409) - weder in einem Sammelbeleg noch in einer Einzelrechnung. Die Steuer rechnet der
Server aus dem Steuersatz (kaufmaennisch auf Cent). Gebucht wird ein FiBu-Entwurf Frachtkosten und Vorsteuer an
Verbindlichkeit Spediteur in einem eigenen Savepoint; scheitert er, bleibt der Beleg ``offen`` und meldet den Grund.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.finance.personenkonto import kreditorkonto_fuer_lieferant

logger = logging.getLogger(__name__)
CENT = Decimal("0.01")
BELEGARTEN = ("rechnung", "gutschrift")


@dataclass(frozen=True)
class Konten:
    fracht: str = "4820"            # Frachtkosten (SKR03)
    verbindlichkeit: str = "1600"   # Verbindlichkeiten Spediteur
    vorsteuer: str = "1576"         # Vorsteuer


def buche_frachtkosten(db: Session, tenant_id: str, *, beleg_id: str, nummer: str, datum: date, carrier_id: str,
                       netto: Decimal, steuer: Decimal, konten: Konten, beschreibung: str, steuersatz: Decimal,
                       document_type: str) -> tuple[Optional[str], Optional[str]]:
    """FiBu-Entwurf im eigenen Savepoint. Liefert (Journalreferenz, Fehler); bei Fehler bleibt der Beleg offen."""
    try:
        with db.begin_nested():
            from app.services.finance_transaction_service import FinanceTransactionService

            fin = FinanceTransactionService(db, tenant_id, commit_on_success=False)
            brutto = netto + steuer
            zeilen = [
                {"account_id": fin.account_id_for_number(konten.fracht), "debit_amount": float(netto),
                 "credit_amount": 0.0, "description": f"Frachtkosten {beschreibung} ({carrier_id})"},
                {"account_id": fin.account_id_for_number(konten.verbindlichkeit), "debit_amount": 0.0,
                 "credit_amount": float(brutto), "description": f"AP Spediteur {carrier_id} {nummer}",
                 # Personenkonto des Spediteurs als Lieferant (M3); ohne Lieferantensatz sichtbar ohne Konto
                 "partner_konto": kreditorkonto_fuer_lieferant(db, tenant_id, carrier_id)},
            ]
            if steuer > 0:
                zeilen.append({"account_id": fin.account_id_for_number(konten.vorsteuer),
                               "debit_amount": float(steuer), "credit_amount": 0.0,
                               "description": f"Vorsteuer {steuersatz.normalize():f}% Fracht {nummer}"})
            je = fin.create(entry_number=f"JE-FRACHT-{nummer}", description=f"{beschreibung} {nummer}",
                            entry_date=datum, lines=zeilen, reference=nummer, source="logistics_freight",
                            document_type=document_type, period=f"{datum:%Y-%m}")
            referenz = str(je.entry_number)
            db.execute(text("UPDATE domain_logistics.carrier_invoices SET fibu_journal_ref = :ref, status = 'entwurf' "
                            "WHERE id = :id AND tenant_id = :t"), {"ref": referenz, "id": beleg_id, "t": tenant_id})
        return referenz, None
    except Exception as exc:  # noqa: BLE001 - Beleg bleibt offen, der Grund wird gemeldet und gezaehlt
        from app.core.metrics import critical_data_path_errors_total

        critical_data_path_errors_total.labels(endpoint="logistics_freight_fibu", error_type="posting_failed").inc()
        logger.error("FiBu-Buchung fuer Frachtbeleg %s fehlgeschlagen: %s", beleg_id, exc, exc_info=True)
        return None, str(exc)


def tour_in_sammelbeleg(db: Session, tenant_id: str, tour_id: str) -> Optional[str]:
    zeile = db.execute(text(
        "SELECT i.invoice_number FROM domain_logistics.carrier_invoice_tours t "
        "JOIN domain_logistics.carrier_invoices i ON i.id = t.invoice_id "
        "WHERE t.tenant_id = :t AND t.tour_id = :tour LIMIT 1"), {"t": tenant_id, "tour": tour_id}).first()
    return zeile[0] if zeile else None


def tour_schon_abgerechnet(db: Session, tenant_id: str, tour_id: str) -> Optional[str]:
    """Sammel-/Gutschriftsbeleg oder Einzelrechnung zur Tour - eine Tour wird nicht doppelt abgerechnet."""
    vorhanden = tour_in_sammelbeleg(db, tenant_id, tour_id)
    if vorhanden:
        return vorhanden
    zeile = db.execute(text("SELECT invoice_number FROM domain_logistics.carrier_invoices "
                            "WHERE tenant_id = :t AND tour_id = :tour LIMIT 1"), {"t": tenant_id, "tour": tour_id}).first()
    return zeile[0] if zeile else None


def rechne_ab(db: Session, tenant_id: str, *, belegart: str, carrier_id: str, touren: list[tuple[str, Decimal]],
              datum: date, steuersatz: Decimal, nummer: Optional[str] = None, bemerkung: Optional[str] = None,
              konten: Konten = Konten()) -> dict[str, Any]:
    if belegart not in BELEGARTEN:
        raise HTTPException(422, f"Belegart muss {' oder '.join(BELEGARTEN)} sein")
    if belegart == "rechnung" and not (nummer or "").strip():
        raise HTTPException(422, "Eine Spediteur-Rechnung braucht die Rechnungsnummer des Spediteurs")
    if belegart == "gutschrift" and nummer:
        raise HTTPException(422, "Die Nummer einer Gutschrift vergibt das System")
    if not touren or len({t for t, _ in touren}) != len(touren):
        raise HTTPException(422, "Mindestens eine Tour, jede Tour einmal")
    if any(n <= 0 for _, n in touren):
        raise HTTPException(422, "Der Nettoanteil je Tour muss groesser 0 sein")
    for tour_id, _ in touren:
        if not db.execute(text("SELECT 1 FROM domain_logistics.tours WHERE id = :id AND tenant_id = :t"),
                          {"id": tour_id, "t": tenant_id}).first():
            raise HTTPException(404, f"Tour {tour_id} nicht gefunden")
        vorhanden = tour_schon_abgerechnet(db, tenant_id, tour_id)
        if vorhanden:
            raise HTTPException(409, f"Tour {tour_id} ist bereits mit Beleg {vorhanden} abgerechnet")

    beleg_id = str(uuid.uuid4())
    if belegart == "gutschrift":
        nummer = f"GS-FR-{datum:%Y%m%d}-{beleg_id.replace('-', '')[:6].upper()}"
    netto = sum((Decimal(str(n)) for _, n in touren), Decimal("0")).quantize(CENT, ROUND_HALF_UP)
    steuer = (netto * steuersatz / 100).quantize(CENT, ROUND_HALF_UP)
    eingefuegt = db.execute(text(
        "INSERT INTO domain_logistics.carrier_invoices (id, tenant_id, tour_id, carrier_id, invoice_number, "
        "invoice_date, net_amount_eur, tax_amount_eur, gross_amount_eur, currency, bemerkung, status, belegart, "
        "steuersatz, created_at) VALUES (:id, :t, :tour, :c, :n, :d, :netto, :steuer, :brutto, 'EUR', :b, 'offen', "
        ":art, :satz, NOW()) ON CONFLICT (tenant_id, invoice_number) DO NOTHING"),
        {"id": beleg_id, "t": tenant_id, "tour": touren[0][0] if len(touren) == 1 else None, "c": carrier_id,
         "n": nummer, "d": datum, "netto": netto, "steuer": steuer, "brutto": netto + steuer, "b": bemerkung,
         "art": belegart, "satz": steuersatz}).rowcount
    if eingefuegt != 1:
        raise HTTPException(409, f"Beleg {nummer} ist bereits erfasst")
    for tour_id, anteil in touren:
        db.execute(text("INSERT INTO domain_logistics.carrier_invoice_tours (id, tenant_id, invoice_id, tour_id, "
                        "net_amount_eur) VALUES (:id, :t, :b, :tour, :n)"),
                   {"id": str(uuid.uuid4()), "t": tenant_id, "b": beleg_id, "tour": tour_id,
                    "n": Decimal(str(anteil)).quantize(CENT, ROUND_HALF_UP)})
    beschreibung = ("Gutschrift Fracht" if belegart == "gutschrift" else "Spediteur-Rechnung") + (
        f" {len(touren)} Touren" if len(touren) > 1 else f" Tour {touren[0][0]}")
    _, fehler = buche_frachtkosten(db, tenant_id, beleg_id=beleg_id, nummer=nummer, datum=datum,
                                   carrier_id=carrier_id, netto=netto, steuer=steuer, konten=konten,
                                   beschreibung=beschreibung, steuersatz=steuersatz,
                                   document_type="carrier_credit_note" if belegart == "gutschrift" else "carrier_invoice")
    return {**lese_abrechnung(db, tenant_id, beleg_id), "buchungsfehler": fehler}


def lese_abrechnung(db: Session, tenant_id: str, beleg_id: str) -> dict[str, Any]:
    kopf = db.execute(text(
        "SELECT id, belegart, invoice_number, invoice_date, carrier_id, net_amount_eur, tax_amount_eur, "
        "gross_amount_eur, steuersatz, currency, status, fibu_journal_ref, bemerkung, tour_id "
        "FROM domain_logistics.carrier_invoices WHERE id = :id AND tenant_id = :t"),
        {"id": beleg_id, "t": tenant_id}).mappings().first()
    if kopf is None:
        raise HTTPException(404, f"Frachtbeleg {beleg_id} nicht gefunden")
    touren = db.execute(text(
        "SELECT t.tour_id, t.net_amount_eur, r.date::date AS tour_datum FROM domain_logistics.carrier_invoice_tours t "
        "LEFT JOIN domain_logistics.tours r ON r.id = t.tour_id AND r.tenant_id = t.tenant_id "
        "WHERE t.tenant_id = :t AND t.invoice_id = :id ORDER BY r.date, t.tour_id"),
        {"t": tenant_id, "id": beleg_id}).mappings().all()
    beleg = {k: (float(v) if isinstance(v, Decimal) else v.isoformat() if hasattr(v, "isoformat") else v)
             for k, v in kopf.items()}
    beleg["dokumenttitel"] = "Gutschrift" if kopf["belegart"] == "gutschrift" else "Rechnung"
    beleg["touren"] = [{"tour_id": z["tour_id"], "net_amount_eur": float(z["net_amount_eur"]),
                        "tour_datum": z["tour_datum"].isoformat() if z["tour_datum"] else None} for z in touren]
    if not beleg["touren"] and kopf["tour_id"]:  # Einzelrechnung aus der Zeit vor LO-10
        beleg["touren"] = [{"tour_id": kopf["tour_id"], "net_amount_eur": float(kopf["net_amount_eur"]),
                            "tour_datum": None}]
    return beleg
