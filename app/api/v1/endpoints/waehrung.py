"""Standardwaehrung des Mandanten und amtliche Kurse (Nutzervorgabe 03.12.2026, app/services/waehrungskurse.py)."""
from __future__ import annotations

import json
from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.core.business_time import business_today
from app.auth.finance_roles import finance_read, finance_write
from app.core.database import get_db
from app.core.tenant import get_tenant_id

router = APIRouter(prefix="/waehrung", tags=["finance", "currency"])


class _Standardwaehrung(BaseModel):
    waehrung: str = Field(..., min_length=3, max_length=3)


@router.get("/standard", response_model=TypedObjectOut, summary="Standardwaehrung des Mandanten",
            dependencies=[Depends(finance_read)])
def standard_lesen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.core.belegvertrag import WAEHRUNGEN
    from app.services.waehrungskurse import standardwaehrung

    stand = db.execute(text(
        "SELECT max(rate_date) FILTER (WHERE rate_type = 'UST_MONAT'), max(rate_date) FILTER "
        "(WHERE rate_type = 'EZB_REFERENZ') FROM domain_erp.exchange_rates WHERE tenant_id = :t AND active"),
        {"t": tenant_id}).first()
    return {"id": tenant_id, "waehrung": standardwaehrung(db, tenant_id),
            "letzter_monatskurs": f"{stand[0]:%m.%Y}" if stand and stand[0] else None,
            "letzter_tageskurs": f"{stand[1]:%d.%m.%Y}" if stand and stand[1] else None,
            "auswahl": [{"value": c, "label": f"{c} - {n}"} for c, n in WAEHRUNGEN]}


@router.put("/standard", response_model=TypedObjectOut, summary="Standardwaehrung des Mandanten setzen",
            dependencies=[Depends(finance_write)])
def standard_setzen(daten: _Standardwaehrung, tenant_id: str = Depends(get_tenant_id),
                    db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.core.belegvertrag import pruefe_waehrung

    try:
        code = pruefe_waehrung(daten.waehrung)
    except ValueError as fehler:
        raise HTTPException(422, str(fehler)) from fehler
    getroffen = db.execute(text(
        "UPDATE domain_shared.tenants SET settings = coalesce(settings, '{}'::jsonb) || CAST(:neu AS jsonb), "
        "updated_at = now() WHERE id = :t"), {"t": tenant_id, "neu": json.dumps({"standardwaehrung": code})}).rowcount
    if not getroffen:
        raise HTTPException(404, "Mandant nicht gefunden")
    db.commit()
    return {"waehrung": code}


@router.post("/kurse/abrufen", response_model=TypedObjectOut, summary="Amtliche Kurse laden (BMF-Monat, EZB-Tag)",
             dependencies=[Depends(finance_write)])
def kurse_abrufen(jahr: Optional[int] = Query(None, ge=2010, le=2100), tenant_id: str = Depends(get_tenant_id),
                  db: Session = Depends(get_db)) -> dict[str, Any]:
    import httpx

    from app.services import waehrungskurse

    try:
        anzahl = waehrungskurse.kurse_abrufen(db, tenant_id, jahr or business_today().year)
    except (httpx.HTTPError, ValueError) as fehler:
        db.rollback()
        raise HTTPException(502, f"Kursquelle nicht erreichbar oder Format geaendert: {fehler}") from fehler
    db.commit()
    return anzahl


@router.get("/kurs", response_model=TypedObjectOut, summary="Kurs fuer Waehrung und Stichtag",
            dependencies=[Depends(finance_read)])
def kurs_lesen(waehrung: str = Query(..., min_length=3, max_length=3), stichtag: Optional[date] = None,
               art: str = Query("UST_MONAT", pattern="^(UST_MONAT|EZB_REFERENZ)$"),
               tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.services.waehrungskurse import kurs_fuer

    kurs = kurs_fuer(db, tenant_id, waehrung, stichtag or business_today(), art)
    if kurs is None:
        raise HTTPException(404, f"Kein Kurs fuer {waehrung.upper()} - Kurse zuerst abrufen.")
    return {"waehrung": kurs.waehrung, "kurs": str(kurs.kurs), "stichtag": kurs.stichtag.isoformat(), "art": kurs.art,
            "quelle": kurs.quelle, "beschreibung": kurs.beschreibung}
