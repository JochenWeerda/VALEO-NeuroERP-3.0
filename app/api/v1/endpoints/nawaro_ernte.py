"""KS-22: NaWaRo-Lieferungen, Uebersicht und Drucke (Ernteerklaerung, Erntemitteilung, Uebersicht).

Fachlogik in ``app/services/nawaro_ernte.py``, Drucke in ``app/core/nawaro_druck.py``. Lesend; nichts wird
geschrieben.
"""
from __future__ import annotations

import base64
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import nawaro_ernte as dienst

router = APIRouter(prefix="/agrar/nawaro", tags=["agrar", "nawaro"])


class DruckOut(BaseModel):
    dateiname: str
    pdf: str


def _zeile(z: dict) -> dict:
    return {k: (float(v) if isinstance(v, Decimal) else v) for k, v in z.items()}


def _druck(name: str, inhalt: bytes) -> dict[str, str]:
    return {"dateiname": name, "pdf": base64.b64encode(inhalt).decode("ascii")}


@router.get("/lieferungen", response_model=TypedObjectOut, summary="Nachhaltige NaWaRo-Lieferungen (Ernteannahmen)")
def lieferungen(erntejahr: Optional[int] = Query(None, ge=2000, le=2100), artikel: Optional[str] = Query(None),
                erzeuger: Optional[str] = Query(None), tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict:
    zeilen = [_zeile(z) for z in dienst.lieferungen(db, tenant_id, erntejahr=erntejahr, artikel=artikel,
                                                    erzeuger=erzeuger)]
    return {"items": zeilen, "count": len(zeilen), "summen": {"menge_dt": round(sum(z["menge_dt"] for z in zeilen), 2)}}


@router.get("/uebersicht", response_model=TypedObjectOut, summary="NaWaRo-Uebersicht je Erzeuger, Erntejahr, Artikel")
def uebersicht(erntejahr: Optional[int] = Query(None, ge=2000, le=2100), artikel: Optional[str] = Query(None),
               tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    zeilen = [_zeile(z) for z in dienst.uebersicht(db, tenant_id, erntejahr=erntejahr, artikel=artikel)]
    return {"items": zeilen, "count": len(zeilen), "summen": {"menge_dt": round(sum(z["menge_dt"] for z in zeilen), 2)}}


@router.get("/uebersicht/druck", response_model=DruckOut, summary="NaWaRo-Uebersicht als PDF")
def uebersicht_druck(erntejahr: Optional[int] = Query(None, ge=2000, le=2100), artikel: Optional[str] = Query(None),
                     tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, str]:
    from app.core.nawaro_druck import dateiname, uebersicht_pdf

    zeilen = dienst.uebersicht(db, tenant_id, erntejahr=erntejahr, artikel=artikel)
    return _druck(dateiname("Uebersicht", erntejahr or "alle"), uebersicht_pdf(zeilen, erntejahr or "alle Jahre"))


@router.get("/ernteerklaerung/{zeile_id}/druck", response_model=DruckOut,
            summary="Ernteerklaerung eines Erzeugers als PDF (Zeile der Uebersicht: Erzeuger|Erntejahr|Artikel)")
def ernteerklaerung_druck(zeile_id: str, tenant_id: str = Depends(get_tenant_id),
                          db: Session = Depends(get_db)) -> dict[str, str]:
    from app.core.exceptions import ValidationFailedError
    from app.core.nawaro_druck import dateiname, ernteerklaerung_pdf

    teile = zeile_id.split("|")
    if len(teile) < 2 or not teile[1].isdigit():
        raise ValidationFailedError("Erwartet Erzeuger|Erntejahr (Zeile der NaWaRo-Uebersicht).")
    daten = dienst.ernteerklaerung(db, tenant_id, teile[0], int(teile[1]))
    return _druck(dateiname("Ernteerklaerung", f"{daten['erzeuger_nr']}_{daten['erntejahr']}"),
                  ernteerklaerung_pdf(daten))


@router.get("/print-notifications/{item_id}/druck", response_model=DruckOut,
            summary="Druckmitteilung ausfuehren: Erntemitteilung je Erzeuger als PDF")
def mitteilung_druck(item_id: str, tenant_id: str = Depends(get_tenant_id),
                     db: Session = Depends(get_db)) -> dict[str, str]:
    from app.core.exceptions import ConflictError
    from app.core.nawaro_druck import dateiname, erntemitteilungen_pdf

    mitteilungen = dienst.mitteilungen(db, tenant_id, item_id)
    if not mitteilungen:
        raise ConflictError("Im Debitorenbereich gibt es fuer Erntejahr und Artikel keine nachhaltige Lieferung.")
    return _druck(dateiname("Erntemitteilung", mitteilungen[0]["erntejahr"]), erntemitteilungen_pdf(mitteilungen))
