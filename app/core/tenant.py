"""
Tenant context helpers.
"""

from typing import Optional

from fastapi import Depends, HTTPException, Query, Request
from app.core.security import require_bearer_token


def get_tenant_id(request: Request, token: str = Depends(require_bearer_token)) -> str:
    """
    Resolve only the server-verified identity, including on standalone routers.
    """
    if not getattr(request.state, "tenant_verified", False):
        raise HTTPException(403, "Verified tenant context required")
    return request.state.tenant_id


def bestaetigter_mandant(
    tenant_id: Optional[str] = Query(
        None,
        description="Nur zur Bestaetigung: muss der angemeldete Mandant sein; waehlt nie einen anderen.",
    ),
    gepruefter_mandant: str = Depends(get_tenant_id),
) -> str:
    """Der Mandant der Anmeldung; ein alter ``?tenant_id=`` darf ihn nur bestaetigen.

    In ``main:app`` weist die zentrale Bindung (``tenant_binding``) einen fremden
    ``tenant_id`` ohnehin ab und setzt einen fehlenden ein. Diese Abhaengigkeit
    haelt dieselbe Regel auch ausserhalb davon (eigene Router-Apps, Tests) und
    macht den Mandanten im Endpunkt sichtbar, statt ihn ``Query("TENANT-001")``
    vorzugeben.
    """
    if tenant_id is not None and tenant_id.strip() and tenant_id.strip() != gepruefter_mandant:
        raise HTTPException(status_code=403, detail="Angefragter Mandant ist nicht der angemeldete")
    return gepruefter_mandant
