"""KS-14/KS-17: Streckengeschaefte - Akte mit Streckennummer, Be-/Entladestelle, Spedition und Margenueberwachung.

Fachlogik in ``app/services/streckengeschaeft.py``; der Weg prueft Rechte und Eingaben. Die Akte entsteht mit der
Streckenbestellung zum Verkaufsauftrag (Docflow-Umwandlung ``order_to_drop_ship``), nicht hier.
"""
from __future__ import annotations

import base64
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.bereich_roles import SCHREIBEN
from app.auth.deps import get_current_user
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import streckengeschaeft as dienst

router = APIRouter(prefix="/strecke/geschaefte", tags=["Strecke - Streckengeschaefte"])


class FestlegenIn(BaseModel):
    """Nur uebergebene Felder aendern sich; ``null`` leert ein Feld."""

    beladestelle: Optional[str] = Field(None, max_length=500)
    entladestelle: Optional[str] = Field(None, max_length=500)
    spedition: Optional[str] = Field(None, max_length=64, description="Spedition (Lieferanten-Nr.)")
    tour_id: Optional[str] = Field(None, max_length=64)
    fracht_soll_eur: Optional[Decimal] = Field(None, ge=0)
    bemerkung: Optional[str] = Field(None, max_length=1000)


class DruckOut(BaseModel):
    dateiname: str
    pdf: str


def _zeile(z: dict) -> dict:
    return {k: (float(v) if isinstance(v, Decimal) else v) for k, v in z.items()}


@router.get("", response_model=TypedObjectOut, summary="Streckengeschaefte mit Deckungsbeitrag, Rest und Fracht")
def liste(stand: Optional[str] = Query(None, description="offen, erwartet, vorlaeufig, endgueltig"),
          suche: Optional[str] = Query(None, max_length=60, description="Strecken- oder Belegnummer"),
          nur_negativ: bool = Query(False), tenant_id: str = Depends(get_tenant_id),
          db: Session = Depends(get_db)) -> dict:
    zeilen = [_zeile(z) for z in dienst.liste(db, tenant_id, stand=stand, suche=suche, nur_negativ=nur_negativ)]
    return {"items": zeilen, "count": len(zeilen),
            "summen": {f: round(sum(z[f] or 0 for z in zeilen), 2)
                       for f in ("vk_betrag", "ek_betrag", "deckungsbeitrag", "fracht_ist_eur",
                                 "deckungsbeitrag_nach_fracht", "rest_wert")}}


@router.get("/zu-beleg/{beleg_id}", response_model=TypedObjectOut, summary="Strecke(n) eines Belegs der Kette")
def zu_beleg(beleg_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    strecken = dienst.zu_beleg(db, tenant_id, beleg_id)
    return {"items": strecken, "count": len(strecken)}


@router.get("/{akte_id}/druck/{dokument}", response_model=DruckOut,
            summary="Streckendokument als PDF: Lieferung, Rechnung oder Frachtauftrag (KS-20)")
def druck(akte_id: str, dokument: Literal["lieferung", "rechnung", "frachtauftrag"],
          beleg_id: Optional[str] = Query(None, max_length=64, description="bestimmter Beleg der Kette"),
          tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
          nutzer: Any = Depends(get_current_user)) -> dict[str, str]:
    """Lieferung und Rechnung durch den Belegdruck mit dessen Rechten (ohne Preisrecht ohne Preise); der
    Frachtauftrag aus der Akte. Schreibt nichts."""
    from app.services import streckengeschaeft_druck as druckdienst

    if dokument == "frachtauftrag":
        from app.core.streckenfrachtauftrag_druck import dateiname, frachtauftrag_pdf

        daten = druckdienst.frachtauftrag(db, tenant_id, akte_id)
        return {"dateiname": dateiname(daten), "pdf": base64.b64encode(frachtauftrag_pdf(daten)).decode("ascii")}
    from app.api.v1.endpoints.belege import beleg_lesen
    from app.services.beleg_druck import beleg_druck

    belegart, kennung = druckdienst.beleg_zum_druck(db, tenant_id, akte_id, dokument, beleg_id)
    return beleg_druck(beleg_lesen(belegart, kennung, tenant_id, db, nutzer))


@router.get("/{akte_id}", response_model=TypedObjectOut, summary="Streckenakte: Belege, Positionen, Kennzahlen")
def akte(akte_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    ergebnis = dienst.akte(db, tenant_id, akte_id)
    return {**_zeile({k: v for k, v in ergebnis.items() if k not in ("belege", "positionen")}),
            "belege": [_zeile(b) for b in ergebnis["belege"]],
            "positionen": [_zeile(p) for p in ergebnis["positionen"]]}


@router.post("/{akte_id}/festlegen", response_model=TypedObjectOut,
             summary="Be-/Entladestelle, Spedition, Tour und Fracht Soll festlegen", dependencies=SCHREIBEN["LOGISTIK"])
def festlegen(akte_id: str, body: FestlegenIn, tenant_id: str = Depends(get_tenant_id),
              db: Session = Depends(get_db)) -> dict:
    try:
        ergebnis = dienst.festlegen(db, tenant_id, akte_id, body.model_dump(exclude_unset=True), wer=None)
    except Exception:
        db.rollback()
        raise
    return {**_zeile({k: v for k, v in ergebnis.items() if k not in ("belege", "positionen")}),
            "belege": [_zeile(b) for b in ergebnis["belege"]],
            "positionen": [_zeile(p) for p in ergebnis["positionen"]]}
