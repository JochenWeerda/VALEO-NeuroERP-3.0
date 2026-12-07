"""Kanonische Partner-Bankverbindung (Z1, 07.12.2026): erfassen, mit Vier Augen freigeben, sperren, Zahlbarkeit pruefen.

Zahlungen gehen nur an eine **freigegebene, zum Zahltag gueltige** Bankverbindung des Partners
(``domain_crm.partner_bankverbindungen``). Eine neue oder geaenderte IBAN ist eine neue Verbindung im Entwurf und
braucht eine zweite Person. Nie wird stillschweigend irgendein aktives Konto gewaehlt.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError


class BankverbindungIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    partner_id: str = Field(min_length=1, max_length=36)
    iban: str = Field(min_length=15, max_length=42)
    bic: Optional[str] = Field(default=None, max_length=11)
    kontoinhaber: Optional[str] = Field(default=None, max_length=140)
    waehrung: str = Field(default="EUR", pattern=r"^[A-Z]{3}$")
    bevorzugt: bool = False
    gueltig_von: Optional[date] = None


class Bankverbindung(BaseModel):
    id: str
    partner_id: str
    iban: str
    bic: Optional[str] = None
    kontoinhaber: Optional[str] = None
    waehrung: str
    bevorzugt: bool
    gueltig_von: date
    gueltig_bis: Optional[date] = None
    status: str
    quelle: str
    erfasst_von: str
    freigegeben_von: Optional[str] = None


def _lesen(db: Session, tenant_id: str, verbindung_id: str) -> dict[str, Any]:
    zeile = db.execute(text("SELECT * FROM domain_crm.partner_bankverbindungen WHERE tenant_id = :t AND id = :id "
                            "FOR UPDATE"), {"t": tenant_id, "id": verbindung_id}).mappings().first()
    if not zeile:
        raise EntityNotFoundError("Bankverbindung", verbindung_id)
    return dict(zeile)


def erfassen(db: Session, tenant_id: str, daten: BankverbindungIn, erfasser: str) -> Bankverbindung:
    from app.core.iban import fehler, normalisiere

    iban = normalisiere(daten.iban)
    meldung = fehler(iban)
    if meldung:
        raise ValidationFailedError(meldung)
    if not db.execute(text("SELECT 1 FROM domain_crm.business_partners WHERE tenant_id = :t AND partner_id = :p"),
                      {"t": tenant_id, "p": daten.partner_id}).first():
        raise EntityNotFoundError("Geschaeftspartner", daten.partner_id)
    zeile = db.execute(text("""
        INSERT INTO domain_crm.partner_bankverbindungen
            (tenant_id, partner_id, iban, bic, kontoinhaber, waehrung, bevorzugt, gueltig_von, erfasst_von)
        VALUES (:t, :p, :iban, :bic, :inhaber, :waehrung, :bevorzugt, COALESCE(:von, CURRENT_DATE), :wer)
        ON CONFLICT (tenant_id, partner_id, iban, gueltig_von) DO NOTHING
        RETURNING *
    """), {"t": tenant_id, "p": daten.partner_id, "iban": iban, "bic": (daten.bic or "").upper() or None,
           "inhaber": daten.kontoinhaber, "waehrung": daten.waehrung, "bevorzugt": daten.bevorzugt,
           "von": daten.gueltig_von, "wer": erfasser}).mappings().first()
    if zeile is None:
        raise ConflictError("Diese Bankverbindung ist fuer den Partner ab diesem Datum schon erfasst.")
    return Bankverbindung.model_validate(dict(zeile))


def freigeben(db: Session, tenant_id: str, verbindung_id: str, freigeber: str) -> Bankverbindung:
    """Vier Augen: freigeben darf nur, wer die Verbindung nicht erfasst hat."""
    zeile = _lesen(db, tenant_id, verbindung_id)
    if zeile["status"] != "entwurf":
        raise ConflictError(f"Bankverbindung ist {zeile['status']} - nur ein Entwurf wird freigegeben.")
    if not freigeber or freigeber == zeile["erfasst_von"]:
        raise ConflictError("Vier-Augen-Prinzip: die Freigabe muss eine andere Person erteilen als die Erfassung.")
    if zeile["bevorzugt"]:
        db.execute(text("UPDATE domain_crm.partner_bankverbindungen SET bevorzugt = false WHERE tenant_id = :t "
                        "AND partner_id = :p AND id <> :id AND bevorzugt"),
                   {"t": tenant_id, "p": zeile["partner_id"], "id": verbindung_id})
    neu = db.execute(text("UPDATE domain_crm.partner_bankverbindungen SET status = 'freigegeben', freigegeben_von = :wer, "
                          "freigegeben_am = now() WHERE tenant_id = :t AND id = :id RETURNING *"),
                     {"t": tenant_id, "id": verbindung_id, "wer": freigeber}).mappings().one()
    return Bankverbindung.model_validate(dict(neu))


def sperren(db: Session, tenant_id: str, verbindung_id: str, grund: str, wer: str) -> Bankverbindung:
    _lesen(db, tenant_id, verbindung_id)
    neu = db.execute(text("UPDATE domain_crm.partner_bankverbindungen SET status = 'gesperrt', gesperrt_grund = :g, "
                          "bevorzugt = false WHERE tenant_id = :t AND id = :id RETURNING *"),
                     {"t": tenant_id, "id": verbindung_id, "g": f"{grund} ({wer})"}).mappings().one()
    return Bankverbindung.model_validate(dict(neu))


def liste(db: Session, tenant_id: str, partner_id: str) -> list[Bankverbindung]:
    return [Bankverbindung.model_validate(dict(z)) for z in db.execute(text(
        "SELECT * FROM domain_crm.partner_bankverbindungen WHERE tenant_id = :t AND partner_id = :p "
        "ORDER BY status = 'freigegeben' DESC, bevorzugt DESC, gueltig_von DESC"),
        {"t": tenant_id, "p": partner_id}).mappings().all()]


def partner_des_kreditors(db: Session, tenant_id: str, kreditor_id: str) -> Optional[str]:
    """Geschaeftspartner zu einer Kreditorenangabe (Lieferanten-ID oder Partner-ID)."""
    return db.execute(text("""
        SELECT partner_id FROM domain_einkauf.lieferanten WHERE tenant_id = :t AND id::text = :k AND partner_id IS NOT NULL
        UNION ALL
        SELECT partner_id FROM domain_crm.business_partners WHERE tenant_id = :t AND partner_id = :k
        LIMIT 1
    """), {"t": tenant_id, "k": str(kreditor_id)}).scalar()


def zahlbar(db: Session, tenant_id: str, partner_id: Optional[str], iban: str, stichtag: date) -> bool:
    from app.core.iban import normalisiere

    if not partner_id:
        return False
    return db.execute(text("""
        SELECT 1 FROM domain_crm.partner_bankverbindungen
        WHERE tenant_id = :t AND partner_id = :p AND iban = :iban AND status = 'freigegeben'
          AND gueltig_von <= :tag AND (gueltig_bis IS NULL OR gueltig_bis >= :tag)
    """), {"t": tenant_id, "p": partner_id, "iban": normalisiere(iban), "tag": stichtag}).first() is not None


def pruefe_zahlungsempfaenger(db: Session, tenant_id: str, posten: list[Any], stichtag: date) -> None:
    """Jeder Posten zahlt nur an eine freigegebene, gueltige Bankverbindung seines Kreditors (Z1) - sonst Klaerung."""
    fehlt = []
    for p in posten:
        kreditor = p["creditor_id"] if isinstance(p, dict) else p.creditor_id
        iban = p["iban"] if isinstance(p, dict) else p.iban
        if not zahlbar(db, tenant_id, partner_des_kreditors(db, tenant_id, kreditor), iban, stichtag):
            fehlt.append(f"{kreditor}: {iban}")
    if fehlt:
        raise ValidationFailedError("Empfaenger-IBAN nicht als freigegebene, gueltige Bankverbindung des Kreditors "
                                    "hinterlegt (Vier-Augen-Freigabe im Partnerstamm): " + "; ".join(fehlt[:5]))
