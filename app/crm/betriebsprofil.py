"""Gemeinsamer Schreibweg für CRM-Betriebsprofile."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from . import models, schemas


def pflege_betriebsprofil(
    db: Session,
    tenant_id: str,
    profil_id: str,
    update: schemas.BetriebsProfilFachUpdate,
    *,
    vorschau: bool = False,
) -> schemas.BetriebsProfil:
    profil = db.query(models.BetriebsProfil).filter_by(id=profil_id, tenant_id=tenant_id).first()
    if profil is None:
        raise HTTPException(404, "Betriebsprofil nicht gefunden")

    werte = update.model_dump(exclude_unset=True)
    kontakt = werte.get("contact_id")
    if kontakt is not None and not db.query(models.Contact.id).filter_by(id=kontakt, tenant_id=tenant_id).first():
        raise HTTPException(422, "Kontakt im aktuellen Mandanten nicht gefunden")
    if vorschau:
        return schemas.BetriebsProfil.model_validate(profil)

    if werte:
        for feld, wert in werte.items():
            setattr(profil, feld, wert)
        db.flush()
        db.refresh(profil)
    return schemas.BetriebsProfil.model_validate(profil)
