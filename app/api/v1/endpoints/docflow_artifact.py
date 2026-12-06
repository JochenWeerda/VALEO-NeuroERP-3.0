"""Artefakt-Upload, Versionierung & Freigabe (DOM-DOC-004.2).

Pfade unter /docflow/evidence/artifacts (NICHT /docflow/{id} — der große docflow-
Router würde das sonst als id matchen).
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.core.akteur import gepruefter_akteur
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.docflow_artifact_service import ArtifactError, DocflowArtifactService
from app.api.v1.schemas.base import TypedObjectOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)

router = APIRouter(prefix="/docflow/evidence", tags=["docflow", "dms", "gobd"])


@router.get("/artifacts", response_model=TypedObjectOut, summary="Artefakte eines Dokuments (Version + Freigabe)")
def list_artifacts(
    doc: str = Query(..., description="Dokumentnummer oder -ID"),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return DocflowArtifactService(db, tenant_id).list_artifacts(doc)


class UploadIn(BaseModel):
    doc: str
    fileName: str
    content: str                         # Inhalt (Text/Base64) → SHA-256
    artifactType: Optional[str] = "pdf"
    storageKey: Optional[str] = None


@router.post("/artifacts", response_model=TypedObjectOut, summary="Artefakt hochladen (neue Version, SHA-256)", dependencies=SCHREIBEN["BELEGE"])
def upload_artifact(
    body: UploadIn,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
    user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    try:
        return DocflowArtifactService(db, tenant_id).upload_artifact(
            doc=body.doc, file_name=body.fileName, content=body.content,
            artifact_type=body.artifactType or "pdf", storage_key=body.storageKey,
            bediener=gepruefter_akteur(user),
        )
    except ArtifactError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


class FreigabeIn(BaseModel):
    zielStatus: str                      # freigegeben | archiviert


@router.post("/artifacts/{artifact_id}/freigabe", response_model=TypedObjectOut, summary="Freigabe-Status setzen (Transition)", dependencies=SCHREIBEN["BELEGE"])
def set_freigabe(
    artifact_id: str,
    body: FreigabeIn,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
    user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    try:
        return DocflowArtifactService(db, tenant_id).set_freigabe(artifact_id, body.zielStatus, gepruefter_akteur(user))
    except ArtifactError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


_ZIEL = {"freigeben": "freigegeben", "archivieren": "archiviert"}


@router.post(
    "/artifacts/{entity_id}/actions/{action_key}",
    response_model=TypedObjectOut,
    summary="Artefakt freigeben oder archivieren (Maskenaktion, Bearbeiter aus dem Token)",
    dependencies=SCHREIBEN["BELEGE"],
)
def run_artifact_action(
    entity_id: str,
    action_key: Literal["freigeben", "archivieren"],
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
    user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    """Derselbe Fachweg wie ``/freigabe``; der Zielstatus folgt aus der Aktion, nicht aus dem Rumpf."""
    try:
        return DocflowArtifactService(db, tenant_id).set_freigabe(entity_id, _ZIEL[action_key], gepruefter_akteur(user))
    except ArtifactError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
