"""Belege in fremder Waehrung: Umrechnung bei der Freigabe festhalten (Nutzervorgabe 03.12.2026).

Rechtsrahmen (siehe ``app/services/waehrungskurse.py``): Umsatzsteuer und Vorsteuer werden in Euro umgerechnet, mit
dem BMF-Umsatzsteuer-Umrechnungskurs des Monats der Leistung (§ 16 Abs. 6 UStG); fuer Waehrungen ohne BMF-Kurs gilt
der Tageskurs. Kursaenderungen zwischen Leistung und Zahlung bleiben fuer die Steuer unberuecksichtigt.

Deshalb haelt der Beleg bei der Freigabe fest, womit er gerechnet hat (Baustein ``umrechnung``, nur vom System
geschrieben): Kurs, Kursart, Stichtag, Quelle, die Angabe fuer den Druck und Netto/Steuer/Brutto in Euro. Rechnungen
und Gutschriften ohne Kurs werden nicht freigegeben - ohne Steuerbetrag in Euro waere die Rechnung unvollstaendig.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import ValidationFailedError

#: Belegarten, die ohne Steuerbetrag in Euro nicht ausgestellt werden duerfen.
KURS_PFLICHTIG = frozenset({"sales_invoice", "sales_credit_memo", "purchase_invoice", "purchase_credit_memo"})


_CENT = Decimal("0.01")


def _tag(wert: Any) -> Optional[date]:
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    if isinstance(wert, str) and wert:
        return date.fromisoformat(wert[:10])
    return None


def _eur(betrag: Any, kurs: Decimal) -> str:
    return str((Decimal(str(betrag or 0)) / kurs).quantize(_CENT, rounding=ROUND_HALF_UP))


def umrechnung(db: Session, tenant_id: str, header: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Umrechnung des Belegs in Euro oder ``None`` (Euro-Beleg, bzw. kein Kurs bei nicht kurspflichtiger Art).

    Stichtag = Liefertermin (Monat der Leistung), sonst Belegdatum.
    """
    from app.services.waehrungskurse import kurs_fuer

    waehrung = str(header.get("currency") or "EUR").upper()
    if waehrung == "EUR":
        return None
    bausteine = header.get("bausteine") or {}
    stichtag = _tag((bausteine.get("lieferung") or {}).get("liefertermin")) or _tag(header.get("document_date")) \
        or business_today()
    kurs = kurs_fuer(db, tenant_id, waehrung, stichtag)
    if kurs is None:
        if str(header.get("doc_type")) in KURS_PFLICHTIG:
            raise ValidationFailedError(
                f"Kein Umrechnungskurs fuer {waehrung} im {stichtag:%m.%Y}: Die Rechnung braucht die Steuer in Euro "
                "(§ 16 Abs. 6 UStG). Bitte die amtlichen Kurse abrufen.")
        return None
    return {"waehrung": waehrung, "kurs": format(kurs.kurs.normalize(), "f"), "kursart": kurs.art, "stichtag": kurs.stichtag.isoformat(),
            "quelle": kurs.quelle, "angabe": kurs.beschreibung,
            "netto_eur": _eur(header.get("total_net"), kurs.kurs), "steuer_eur": _eur(header.get("total_tax"), kurs.kurs),
            "brutto_eur": _eur(header.get("total_gross"), kurs.kurs)}
