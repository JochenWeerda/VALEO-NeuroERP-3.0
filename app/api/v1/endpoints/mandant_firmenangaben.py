"""Firmenangaben des Mandanten: Name, Anschrift, USt-IdNr., Rechnungskontakt, Futtermittel-Registriernummer und
Zertifizierungssystem fuer nachhaltige Biomasse (KS-22, 26.12.2026: steht auf der NaWaRo-Selbsterklaerung).

Eine Quelle fuer Angaben, die Belege und Etiketten als Pflichtangabe tragen: die XRechnung (Verkaeufer, BR-DE-2/5/6/7)
und das Futtermitteletikett (PM-13, VO (EG) 767/2009 Art. 17 Abs. 1 Buchst. c). Gespeichert in
``domain_shared.tenants.settings``; bisher gab es keinen Weg, sie zu pflegen.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.deps import require_roles
from app.core.database import get_db
from app.core.tenant import get_tenant_id

router = APIRouter(prefix="/mandant", tags=["Mandant"])


class Anschrift(BaseModel):
    strasse: str = Field("", max_length=200)
    plz: str = Field("", max_length=10)
    ort: str = Field("", max_length=120)


class Rechnungskontakt(BaseModel):
    name: str = Field("", max_length=200)
    telefon: str = Field("", max_length=60)
    email: str = Field("", max_length=200)
    elektronische_adresse: str = Field("", max_length=200)


class FirmenangabenIn(BaseModel):
    firmenname: Optional[str] = Field(None, max_length=255)
    anschrift: Anschrift = Anschrift()
    ust_id: str = Field("", max_length=20)
    rechnungskontakt: Rechnungskontakt = Rechnungskontakt()
    futtermittel_registriernummer: str = Field("", max_length=40,
                                               description="Registrier-/Zulassungsnummer nach VO (EG) 183/2005")
    nawaro_zertifizierungssystem: str = Field("", max_length=80,
                                              description="System, unter dem nachhaltige Biomasse in Verkehr gebracht "
                                                          "wird (z. B. REDcert-DE, ISCC EU); Selbsterklaerung KS-22")


class FirmenangabenOut(FirmenangabenIn):
    name: str = ""


def _laden(db: Session, tenant_id: str) -> tuple[str, dict[str, Any]]:
    zeile = db.execute(text("SELECT name, settings FROM domain_shared.tenants WHERE id = :t"), {"t": tenant_id}).first()
    return ((zeile[0] if zeile else None) or "", dict((zeile[1] if zeile else None) or {}))


def _aus(name: str, s: dict[str, Any]) -> FirmenangabenOut:
    return FirmenangabenOut(name=name, firmenname=s.get("firmenname"), anschrift=Anschrift(**(s.get("anschrift") or {})),
                            ust_id=s.get("ust_id") or "",
                            rechnungskontakt=Rechnungskontakt(**(s.get("rechnungskontakt") or {})),
                            futtermittel_registriernummer=(s.get("futtermittel") or {}).get("registriernummer") or "",
                            nawaro_zertifizierungssystem=(s.get("nawaro") or {}).get("zertifizierungssystem") or "")


@router.get("/firmenangaben", response_model=FirmenangabenOut, summary="Firmenangaben des Mandanten")
def lese_firmenangaben(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> FirmenangabenOut:
    return _aus(*_laden(db, tenant_id))


@router.put("/firmenangaben", response_model=FirmenangabenOut, summary="Firmenangaben pflegen",
            dependencies=[Depends(require_roles("admin"))])
def pflege_firmenangaben(payload: FirmenangabenIn, tenant_id: str = Depends(get_tenant_id),
                         db: Session = Depends(get_db)) -> FirmenangabenOut:
    name, s = _laden(db, tenant_id)
    s.update({"firmenname": payload.firmenname, "anschrift": payload.anschrift.model_dump(),
              "ust_id": payload.ust_id, "rechnungskontakt": payload.rechnungskontakt.model_dump(),
              "futtermittel": {**(s.get("futtermittel") or {}),
                               "registriernummer": payload.futtermittel_registriernummer},
              "nawaro": {**(s.get("nawaro") or {}),
                         "zertifizierungssystem": payload.nawaro_zertifizierungssystem.strip()}})
    db.execute(text("UPDATE domain_shared.tenants SET settings = CAST(:s AS jsonb), updated_at = NOW() WHERE id = :t"),
               {"s": json.dumps(s), "t": tenant_id})
    db.commit()
    return _aus(name, s)
