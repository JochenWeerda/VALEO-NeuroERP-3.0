from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.ernte_kampagne import ErnteArt
from app.core.tenant import get_tenant_id
from app.domains.operations.models import ErnteKampagneDB

from app.api.v1.schemas.base import BaseSchema
from app.api.v1.schemas.ernte_kampagne_api_schemas import ErnteKampagneApiOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)


router = APIRouter(prefix="/ernte-kampagnen", tags=["ernte-kampagnen"])


class SchlagErntezielRequest(BaseModel):
    schlag_id: str
    sorte: str
    flaeche_ha: float
    ziel_ertrag_t_ha: float


class ErnteKampagneCreateRequest(BaseModel):
    # Der Mandant kommt aus der geprueften Anmeldung (get_tenant_id). Ein mitgeschickter Wert muss ihr
    # entsprechen (Altclients senden ihn noch); er waehlt nie einen anderen Mandanten (Abnahme EW-12, 25.12.2026).
    tenant_id: Optional[str] = None
    wirtschaftsjahr: int
    ernte_art: str
    bezeichnung: str
    schlag_ziele: list[SchlagErntezielRequest] = Field(default_factory=list)


def _pruefe_mandant(angegeben: Optional[str], mandant: str) -> None:
    if angegeben and angegeben != mandant:
        raise HTTPException(403, "Mandant passt nicht zum angemeldeten Mandanten")


def _kampagne(db: Session, kampagne_id: str, mandant: str) -> ErnteKampagneDB:
    """Kampagne des eigenen Mandanten; eine fremde gilt als nicht vorhanden (404, kein Existenzhinweis)."""
    row = (
        db.query(ErnteKampagneDB)
        .filter(ErnteKampagneDB.kampagne_id == kampagne_id, ErnteKampagneDB.tenant_id == mandant)
        .first()
    )
    if not row:
        raise HTTPException(404, "Kampagne nicht gefunden")
    return row


def _to_dict(row: ErnteKampagneDB) -> dict:
    return {
        "kampagne_id": row.kampagne_id,
        "tenant_id": row.tenant_id,
        "wirtschaftsjahr": row.wirtschaftsjahr,
        "ernte_art": row.ernte_art,
        "bezeichnung": row.bezeichnung,
        "status": row.status,
        "schlag_ziele": row.schlag_ziele or [],
        "erstellt_am": row.erstellt_am.isoformat() if row.erstellt_am else None,
    }


@router.post("", status_code=201, summary="Kampagne anlegen",
    response_model=ErnteKampagneApiOut, dependencies=SCHREIBEN["ERNTE"])
def create_kampagne(
    req: ErnteKampagneCreateRequest,
    db: Session = Depends(get_db),
    mandant: str = Depends(get_tenant_id),
):
    _pruefe_mandant(req.tenant_id, mandant)
    ErnteArt(req.ernte_art)  # validate enum value
    row = ErnteKampagneDB(
        kampagne_id=str(uuid.uuid4()),
        tenant_id=mandant,
        wirtschaftsjahr=req.wirtschaftsjahr,
        ernte_art=req.ernte_art,
        bezeichnung=req.bezeichnung,
        status="geplant",
        schlag_ziele=[z.model_dump() for z in req.schlag_ziele],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_dict(row)


@router.get("/tenant/{tenant_id}", summary="Kampagnen abrufen",
    response_model=list[ErnteKampagneApiOut]
)
def get_kampagnen(
    tenant_id: str,
    wirtschaftsjahr: Optional[int] = None,
    db: Session = Depends(get_db),
    mandant: str = Depends(get_tenant_id),
):
    _pruefe_mandant(tenant_id, mandant)
    q = db.query(ErnteKampagneDB).filter(ErnteKampagneDB.tenant_id == mandant)
    if wirtschaftsjahr is not None:
        q = q.filter(ErnteKampagneDB.wirtschaftsjahr == wirtschaftsjahr)
    return [_to_dict(r) for r in q.all()]


@router.get("/{kampagne_id}", summary="Kampagne abrufen",
    response_model=ErnteKampagneApiOut
)
def get_kampagne(kampagne_id: str, db: Session = Depends(get_db), mandant: str = Depends(get_tenant_id)):
    row = _kampagne(db, kampagne_id, mandant)
    return _to_dict(row)


@router.delete("/{kampagne_id}", status_code=204, response_class=Response, response_model=None, summary="Kampagne löschen", dependencies=SCHREIBEN["ERNTE"])
def delete_kampagne(kampagne_id: str, db: Session = Depends(get_db), mandant: str = Depends(get_tenant_id)):
    row = _kampagne(db, kampagne_id, mandant)
    if row.status != "geplant":
        raise HTTPException(400, "Nur geplante Kampagnen können gelöscht werden")
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@router.post("/{kampagne_id}/start", summary="Kampagne starten",
    response_model=ErnteKampagneApiOut, dependencies=SCHREIBEN["ERNTE"])
def start_kampagne(kampagne_id: str, db: Session = Depends(get_db), mandant: str = Depends(get_tenant_id)):
    row = _kampagne(db, kampagne_id, mandant)
    if row.status != "geplant":
        raise HTTPException(400, "Kampagne ist nicht im Status 'geplant'")
    row.status = "aktiv"
    db.commit()
    db.refresh(row)
    return _to_dict(row)


@router.post("/{kampagne_id}/abschliessen", summary="Kampagne abschliessen",
    response_model=ErnteKampagneApiOut, dependencies=SCHREIBEN["ERNTE"])
def abschliessen_kampagne(kampagne_id: str, db: Session = Depends(get_db), mandant: str = Depends(get_tenant_id)):
    row = _kampagne(db, kampagne_id, mandant)
    if row.status != "aktiv":
        raise HTTPException(400, "Kampagne ist nicht im Status 'aktiv'")
    row.status = "abgeschlossen"
    db.commit()
    db.refresh(row)
    return _to_dict(row)
