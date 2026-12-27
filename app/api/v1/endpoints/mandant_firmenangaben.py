"""Firmenangaben des Mandanten: Name, Anschrift, USt-IdNr., Rechnungskontakt, Futtermittel-Registriernummer und
Zertifizierungssystem fuer nachhaltige Biomasse (KS-22, 26.12.2026: steht auf der NaWaRo-Selbsterklaerung).

Eine Quelle fuer Angaben, die Belege und Etiketten als Pflichtangabe tragen: die XRechnung (Verkaeufer, BR-DE-2/5/6/7)
und das Futtermitteletikett (PM-13, VO (EG) 767/2009 Art. 17 Abs. 1 Buchst. c). Gespeichert in
``domain_shared.tenants.settings``; bisher gab es keinen Weg, sie zu pflegen.

Eine Quelle (26.12.2026): ``/setup/firma`` speicherte daneben ein freies JSON in ``system_properties``
(``firma.stammdaten``), das kein Beleg las. Die Maske ``setup/firma`` pflegt jetzt diese Angaben ueber
``POST /mandant/firmenangaben/actions/pflegen`` (flache Felder, dieselbe Schreibfunktion wie ``PUT``).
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
    # Flache Sicht fuer die Maske (Eingaben werden aus dem Objekt vorbelegt).
    id: str = "current"
    strasse: str = ""
    plz: str = ""
    ort: str = ""
    rechnungskontakt_name: str = ""
    rechnungskontakt_telefon: str = ""
    rechnungskontakt_email: str = ""
    elektronische_adresse: str = ""
    vollstaendig: bool = False
    fehlend: list[str] = []
    fehlend_text: str = ""


class FirmenangabenFlachIn(BaseModel):
    """Eingaben der Maske ``setup/firma``: dieselben Angaben ohne Verschachtelung."""

    firmenname: str = Field(..., min_length=1, max_length=255)
    strasse: str = Field("", max_length=200)
    plz: str = Field("", max_length=10)
    ort: str = Field("", max_length=120)
    ust_id: str = Field("", max_length=20)
    rechnungskontakt_name: str = Field("", max_length=200)
    rechnungskontakt_telefon: str = Field("", max_length=60)
    rechnungskontakt_email: str = Field("", max_length=200)
    elektronische_adresse: str = Field("", max_length=200)
    futtermittel_registriernummer: str = Field("", max_length=40)
    nawaro_zertifizierungssystem: str = Field("", max_length=80)

    def verschachtelt(self) -> FirmenangabenIn:
        k = {f: (getattr(self, f) or "").strip() for f in self.model_fields}
        return FirmenangabenIn(
            firmenname=k["firmenname"], anschrift=Anschrift(strasse=k["strasse"], plz=k["plz"], ort=k["ort"]),
            ust_id=k["ust_id"].replace(" ", "").upper(),
            rechnungskontakt=Rechnungskontakt(name=k["rechnungskontakt_name"], telefon=k["rechnungskontakt_telefon"],
                                              email=k["rechnungskontakt_email"],
                                              elektronische_adresse=k["elektronische_adresse"]),
            futtermittel_registriernummer=k["futtermittel_registriernummer"],
            nawaro_zertifizierungssystem=k["nawaro_zertifizierungssystem"])


class FirmenangabenAktionOut(FirmenangabenOut):
    summary: str = ""


def _laden(db: Session, tenant_id: str) -> tuple[str, dict[str, Any]]:
    zeile = db.execute(text("SELECT name, settings FROM domain_shared.tenants WHERE id = :t"), {"t": tenant_id}).first()
    return ((zeile[0] if zeile else None) or "", dict((zeile[1] if zeile else None) or {}))


# Pflichtangaben der Rechnung (BR-DE-2/5/6/7 der XRechnung) - was fehlt, zeigt die Maske.
_PFLICHT = (("firmenname", "Firma"), ("strasse", "Straße"), ("plz", "PLZ"), ("ort", "Ort"), ("ust_id", "USt-IdNr."),
            ("rechnungskontakt_name", "Rechnungskontakt"), ("rechnungskontakt_email", "E-Mail des Rechnungskontakts"))


def _aus(name: str, s: dict[str, Any], klasse: type[FirmenangabenOut] = FirmenangabenOut) -> Any:
    anschrift = Anschrift(**(s.get("anschrift") or {}))
    kontakt = Rechnungskontakt(**(s.get("rechnungskontakt") or {}))
    out = klasse(name=name, firmenname=s.get("firmenname"), anschrift=anschrift, ust_id=s.get("ust_id") or "",
                 rechnungskontakt=kontakt,
                 futtermittel_registriernummer=(s.get("futtermittel") or {}).get("registriernummer") or "",
                 nawaro_zertifizierungssystem=(s.get("nawaro") or {}).get("zertifizierungssystem") or "",
                 strasse=anschrift.strasse, plz=anschrift.plz, ort=anschrift.ort,
                 rechnungskontakt_name=kontakt.name, rechnungskontakt_telefon=kontakt.telefon,
                 rechnungskontakt_email=kontakt.email, elektronische_adresse=kontakt.elektronische_adresse)
    out.fehlend = [label for key, label in _PFLICHT if not str(getattr(out, key) or "").strip()]
    out.vollstaendig = not out.fehlend
    out.fehlend_text = ", ".join(out.fehlend) if out.fehlend else "nichts"
    return out


@router.get("/firmenangaben", response_model=FirmenangabenOut, summary="Firmenangaben des Mandanten")
def lese_firmenangaben(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> FirmenangabenOut:
    return _aus(*_laden(db, tenant_id))


@router.put("/firmenangaben", response_model=FirmenangabenOut, summary="Firmenangaben pflegen",
            dependencies=[Depends(require_roles("admin"))])
def pflege_firmenangaben(payload: FirmenangabenIn, tenant_id: str = Depends(get_tenant_id),
                         db: Session = Depends(get_db)) -> FirmenangabenOut:
    return _speichern(db, tenant_id, payload)


@router.post("/firmenangaben/actions/pflegen", response_model=FirmenangabenAktionOut,
             summary="Firmenangaben pflegen (Maske setup/firma)", dependencies=[Depends(require_roles("admin"))])
def pflege_firmenangaben_maske(payload: FirmenangabenFlachIn, tenant_id: str = Depends(get_tenant_id),
                               db: Session = Depends(get_db)) -> FirmenangabenAktionOut:
    out = _speichern(db, tenant_id, payload.verschachtelt(), FirmenangabenAktionOut)
    out.summary = ("Firmenangaben gespeichert." if out.vollstaendig
                   else "Firmenangaben gespeichert. Für Rechnungen fehlt noch: " + ", ".join(out.fehlend) + ".")
    return out


def _speichern(db: Session, tenant_id: str, payload: FirmenangabenIn,
               klasse: type[FirmenangabenOut] = FirmenangabenOut) -> Any:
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
    return _aus(name, s, klasse)
