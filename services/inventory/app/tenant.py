"""Mandant der Anfrage fuer den Inventory-Service (Regel: ``auth_shared.tenant``)."""

from __future__ import annotations

from typing import Optional

from auth_shared.tenant import mandant_aus_anfrage
from fastapi import Header, Request

from app.config import settings


def resolve_tenant_id(request: Request, x_tenant_id: Optional[str] = Header(default=None)) -> str:
    """Mandant aus dem geprueften Token; die Kopfzeile darf ihm nur zustimmen (sonst 403)."""
    return mandant_aus_anfrage(request, x_tenant_id, settings.DEFAULT_TENANT)
