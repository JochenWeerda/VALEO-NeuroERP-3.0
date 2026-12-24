"""DSFinV-K-Exporte: eigener, anbieterneutraler Export (``/dsfinvk/export-datei``) und der Weg ueber den Provider.

Seit 23.12.2026 ist der eigene Export der Standard: Er entsteht mit jeder TSE aus den abgeschlossenen Kassentagen
(Entscheidung des Nutzers: TSE anbieterneutral). ``/dsfinvk/export`` bleibt fuer Anbieter mit eigenem DSFinV-K-Produkt.
"""
from __future__ import annotations

from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.fiscalization.contracts import ExportCommand
from app.services.fiscalization.providers import FiscalProviderError
from app.services.fiscalization.service import FiscalizationService, FiscalNotConfiguredError
from app.api.v1.schemas.base import TypedObjectOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services.fiscalization.dsfinvk_export import ExportFehler, als_zip, erzeugen
from app.services.fiscalization.dsfinvk_quelle import DsfinvkQuelle


router = APIRouter()


@router.get("/dsfinvk/export", response_model=None, summary="Providergestuetzten DSFinV-K-Export anfordern")
async def dsfinvk_export(
    period_from: date | None = Query(default=None),
    period_to: date | None = Query(default=None),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    service = FiscalizationService(db, tenant_id)
    try:
        config = service.require_config("cash_register_id")
    except FiscalNotConfiguredError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    target_to = period_to or date.today()
    target_from = period_from or target_to
    try:
        result = service.request_export(
            ExportCommand(
                export_id=str(uuid4()),
                cash_register_id=config["cash_register_id"],
                period_from=target_from,
                period_to=target_to,
                export_type="dsfinvk",
            )
        )
    except (FiscalProviderError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if result.download_url:
        return RedirectResponse(result.download_url, status_code=303)
    return result


@router.get("/dsfinvk/export-datei", response_class=Response, dependencies=SCHREIBEN["VERKAUF"],
            summary="DSFinV-K-Export 2.4 aus eigenen Kassendaten (anbieterneutral, ZIP)")
def dsfinvk_export_datei(
    von: date = Query(..., description="Erster Buchungstag"),
    bis: date = Query(..., description="Letzter Buchungstag"),
    kasse: str | None = Query(default=None, max_length=120, description="Nur diese Kasse (Z_KASSE_ID)"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> Response:
    """Abgeschlossene Kassentage im Zeitraum als DSFinV-K-2.4-Export, mit jeder TSE (§ 146a AO).

    Der Export wird vor der Auslieferung gegen die amtliche Strukturbeschreibung geprueft; besteht er nicht, kommt
    statt der Datei eine 422 mit den Meldungen - nie ein fehlerhafter Export.
    """
    if (bis - von).days > 366:
        raise HTTPException(status_code=422, detail="Ein Export umfasst hoechstens ein Jahr.")
    try:
        zertifikate = FiscalizationService(db, tenant_id).tse_zertifikate()
        dateien = erzeugen(DsfinvkQuelle(db, tenant_id, zertifikate).abschluesse(von, bis, kasse))
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Im Zeitraum gibt es keinen abgeschlossenen Kassentag.") from exc
    except ValidationFailedError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExportFehler as exc:
        raise HTTPException(status_code=422, detail={
            "meldung": "Der DSFinV-K-Export besteht die Pruefung nicht.",
            "fehler": [m.__dict__ for m in exc.ergebnis.meldungen[:50]]}) from exc
    name = f"dsfinvk_{von.isoformat()}_{bis.isoformat()}.zip"
    return Response(content=als_zip(dateien), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/dsfinvk/status", response_model=TypedObjectOut, summary="Providergestuetzten DSFinV-K-Status abrufen")
async def dsfinvk_status(
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    service = FiscalizationService(db, tenant_id)
    readiness = service.readiness()
    latest = db.execute(
        text(
            """
            SELECT export_id, status, period_from, period_to, download_url, simulated, created_at
            FROM domain_docflow.pos_fiscal_exports
            WHERE tenant_id = :tenant_id AND export_type = 'dsfinvk'
            ORDER BY created_at DESC
            LIMIT 1
            """
        ),
        {"tenant_id": tenant_id},
    ).mappings().first()
    return {
        "status": "bereit" if readiness["dsfinvk"]["ready"] else "blockiert",
        "taxonomie_version": "2.4",
        "letzter_export": latest["created_at"].date().isoformat() if latest else None,
        "letzter_export_dateiname": latest["export_id"] if latest else None,
        "kasse_id": service.get_config().get("cash_register_id") or "",
        "hinweis": (
            "DSFinV-K 2.4 erzeugt VALEO selbst aus den abgeschlossenen Kassentagen, mit jeder TSE "
            "(/pos/dsfinvk/export-datei). TSE-Export und DSFinV-K-Export sind getrennte Artefakte."
        ),
        "readiness": readiness["dsfinvk"],
        "latest": dict(latest) if latest else None,
    }
