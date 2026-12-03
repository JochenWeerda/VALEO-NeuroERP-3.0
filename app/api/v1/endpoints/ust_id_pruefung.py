"""USt-IdNr.-Pruefungen: Protokoll lesen, faellige Wiederholungen ausfuehren (Steuer-Wave B, Vorgabe Abschnitt 6)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.finance_roles import finance_read, finance_write
from app.core.database import get_db
from app.core.tenant import get_tenant_id

router = APIRouter(prefix="/ust-id", tags=["finance", "steuer"])


@router.get("/pruefungen", response_model=TypedObjectOut, summary="Pruefprotokoll einer USt-IdNr.",
            dependencies=[Depends(finance_read)])
def pruefungen(ust_id: str = Query(..., min_length=4, max_length=20), tenant_id: str = Depends(get_tenant_id),
               db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.finance.steuerfindung.ust_id_pruefung import normalisieren

    zeilen = db.execute(text(
        "SELECT geprueft_ust_id, anfragende_ust_id, geprueft_am, provider, status, transaktionsreferenz, fehler, "
        "beleg_referenz, naechste_pruefung FROM domain_crm.ust_id_pruefungen WHERE tenant_id = :t "
        "AND geprueft_ust_id = :nr ORDER BY geprueft_am DESC LIMIT 50"),
        {"t": tenant_id, "nr": normalisieren(ust_id)}).mappings().fetchmany(50)
    return {"items": [{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in z.items()} for z in zeilen]}


@router.post("/pruefungen/wiederholen", response_model=TypedObjectOut,
             summary="Faellige USt-IdNr.-Pruefungen wiederholen (Ausfall am Folgetag, gueltig nach 90 Tagen)",
             dependencies=[Depends(finance_write)])
async def wiederholen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.finance.steuerfindung.ust_id_pruefung import faellige_wiederholungen, pruefen

    ergebnisse: dict[str, int] = {}
    for nummer, partner in faellige_wiederholungen(db, tenant_id):
        pruefung = await pruefen(db, tenant_id, nummer, partner_id=partner)
        if pruefung:
            ergebnisse[pruefung.status] = ergebnisse.get(pruefung.status, 0) + 1
    db.commit()
    return {"geprueft": sum(ergebnisse.values()), "status": ergebnisse}
