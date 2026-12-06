"""Steuerstatus des Geschaeftspartners mit Gueltigkeit (Vorgabe 03.12.2026, Abschnitt 3; Steuer-Wave B).

Quelle: ``domain_crm.supplier_tax_profiles`` (je Geschaeftspartner, nicht nur Lieferant). Ein neuer Status schliesst
den bisherigen offenen Zeitraum am Vortag - Historie wird nie ueberschrieben, ein Beleg vom 31.12. findet den alten,
einer vom 02.01. den neuen Status.

Fuer die Steuerfindung:

- ``regular`` -> ``regel``, ``ustg24_flat_rate`` -> ``pauschal_24``, ``small_business`` -> ``klein``,
  ``unknown``/kein Eintrag -> ``unbekannt``.
- ``zweifelhaft`` gepruefte Eintraege zaehlen als ``unbekannt`` (Pruefbedarf statt Annahme).
- § 24 ohne bestaetigte Umsatzgrenze (Vorjahr hoechstens 600.000 EUR) bleibt § 24, traegt aber einen Hinweis -
  Verhaeltnismaessigkeit statt Sperre.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError

STATUS: tuple[tuple[str, str], ...] = (
    ("regular", "Regelbesteuerung"),
    ("ustg24_flat_rate", "Landwirt, Durchschnittssatz (§ 24 UStG)"),
    ("small_business", "Kleinunternehmer (§ 19 UStG)"),
    ("unknown", "Unbekannt"),
)
_ENGINE = {"regular": "regel", "ustg24_flat_rate": "pauschal_24", "small_business": "klein", "unknown": "unbekannt"}


@dataclass(frozen=True)
class Statusstand:
    status: str  # Wert fuer engine.Steuerfall.partnerstatus
    gueltig_von: Optional[date]
    gueltig_bis: Optional[date]
    pruefstatus: Optional[str]
    hinweise: tuple[str, ...] = ()


def status_am(db: Session, tenant_id: str, partner_id: str, am: date) -> Statusstand:
    zeile = db.execute(text(
        "SELECT taxation_type, valid_from, valid_to, pruefstatus, umsatzgrenze_24_bestaetigt "
        "FROM domain_crm.supplier_tax_profiles WHERE tenant_id = :t AND supplier_id = :p "
        "AND valid_from <= :am AND (valid_to IS NULL OR valid_to >= :am) ORDER BY valid_from DESC LIMIT 1"),
        {"t": tenant_id, "p": partner_id, "am": am}).mappings().first()
    if not zeile:
        return Statusstand("unbekannt", None, None, None, ("Kein Steuerstatus zum Leistungsdatum erfasst.",))
    if zeile["pruefstatus"] == "zweifelhaft":
        return Statusstand("unbekannt", zeile["valid_from"], zeile["valid_to"], "zweifelhaft",
                           ("Steuerstatus als zweifelhaft markiert - bitte bestaetigen lassen.",))
    hinweise: list[str] = []
    if zeile["taxation_type"] == "ustg24_flat_rate" and not zeile["umsatzgrenze_24_bestaetigt"]:
        hinweise.append("§ 24: Vorjahresumsatz bis 600.000 EUR nicht bestaetigt.")
    if zeile["pruefstatus"] == "unbestaetigt":
        hinweise.append("Steuerstatus unbestaetigt.")
    return Statusstand(_ENGINE[zeile["taxation_type"]], zeile["valid_from"], zeile["valid_to"], zeile["pruefstatus"],
                       tuple(hinweise))


def status_erfassen(db: Session, tenant_id: str, partner_id: str, *, status: str, gueltig_ab: date,
                    quelle: Optional[str] = None, bestaetigt_am: Optional[date] = None, nachweis: Optional[str] = None,
                    umsatzgrenze_24_bestaetigt: bool = False, akteur: Optional[str] = None) -> str:
    """Neuer Status ab ``gueltig_ab``; der bisherige offene Zeitraum endet am Vortag. Liefert die Kennung."""
    if status not in _ENGINE:
        raise ValidationFailedError(f"Steuerstatus {status} ist nicht zulaessig.")
    spaeter = db.execute(text(
        "SELECT max(valid_from) FROM domain_crm.supplier_tax_profiles WHERE tenant_id = :t AND supplier_id = :p"),
        {"t": tenant_id, "p": partner_id}).scalar()
    if spaeter is not None and gueltig_ab <= spaeter:
        raise ValidationFailedError(
            f"Ein Steuerstatus gilt bereits ab {spaeter:%d.%m.%Y}; ein neuer Status muss spaeter beginnen "
            "(Historie wird nicht ueberschrieben).")
    db.execute(text(
        "UPDATE domain_crm.supplier_tax_profiles SET valid_to = :bis, updated_at = now(), updated_by = :wer "
        "WHERE tenant_id = :t AND supplier_id = :p AND valid_to IS NULL"),
        {"t": tenant_id, "p": partner_id, "bis": gueltig_ab - timedelta(days=1), "wer": akteur})
    kennung = str(uuid4())
    db.execute(text(
        "INSERT INTO domain_crm.supplier_tax_profiles (id, supplier_id, tenant_id, taxation_type, valid_from, "
        "bestaetigt_am, bestaetigungsquelle, nachweis, pruefstatus, umsatzgrenze_24_bestaetigt, created_at, created_by) "
        "VALUES (:id, :p, :t, :status, :ab, :am, :quelle, :nachweis, :pruef, :grenze, now(), :wer)"),
        {"id": kennung, "p": partner_id, "t": tenant_id, "status": status, "ab": gueltig_ab, "am": bestaetigt_am,
         "quelle": quelle, "nachweis": nachweis, "pruef": "bestaetigt" if bestaetigt_am and quelle else "unbestaetigt",
         "grenze": umsatzgrenze_24_bestaetigt, "wer": akteur})
    return kennung
