"""
Futtermittel-Stammdaten & Rezepte API

Vollstaendiges CRUD fuer Einzelfuttermittel, Mischfuttermittel und Rezepte.
Persistenz ueber SQLAlchemy-Modelle in domain_shared.
"""

from typing import Optional
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_

from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.core.rezeptur_pruefung import summenfehler
from app.core.uuid7 import uuid7
from app.agrar.rations.authz import READ_ROLES, WRITE_ROLES, require_roles
from app.agrar.rations.feed_catalog import infer_feed_kind
from app.auth.deps import User, get_current_user
from app.services.feeding_feed_catalog_service import FeedCatalogNotFound, FeedingFeedCatalogService
from app.infrastructure.models.futtermittel_models import (
    Einzelfuttermittel,
    Mischfuttermittel,
    FuttermittelRezept,
    RezeptKomponente,
)

from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)


router = APIRouter(tags=["futter", "stammdaten"])


# ── Schemas ─────────────────────────────────────────────────────

class EinzelfuttermittelIn(BaseModel):
    artikel_nummer: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    art: str = Field(..., min_length=1, max_length=100)
    herkunft: Optional[str] = None
    lieferant: Optional[str] = None
    protein: Optional[float] = None
    energie: Optional[float] = None
    faser: Optional[float] = None
    fett: Optional[float] = None
    asche: Optional[float] = None
    trockensubstanz: Optional[float] = None
    gvo_status: Optional[str] = None
    qs_milch: bool = False
    gmp_plus: bool = False
    bio_zertifiziert: bool = False
    verfuegbar_t: float = 0
    einheit: str = "t"
    min_bestand_t: Optional[float] = None
    preis_pro_t: Optional[float] = None


class EinzelfuttermittelOut(EinzelfuttermittelIn):
    id: str
    aktiv: bool = True

    model_config = ConfigDict(from_attributes=True)


class MischfuttermittelIn(BaseModel):
    produkt_code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    tierart: str = Field(..., min_length=1, max_length=100)
    leistungsstufe: Optional[str] = None
    protein: Optional[float] = None
    energie: Optional[float] = None
    beschreibung: Optional[str] = None


class MischfuttermittelOut(MischfuttermittelIn):
    id: str
    aktiv: bool = True

    model_config = ConfigDict(from_attributes=True)


class RezeptKomponenteIn(BaseModel):
    einzelfutter_id: Optional[str] = None
    komponente_name: str = Field(..., min_length=1)
    anteil: float = Field(..., gt=0, le=1)

    @model_validator(mode="before")
    @classmethod
    def _aus_der_maske(cls, daten):
        """PM-01 (25.12.2026): Die Maske erfasst den Anteil in Prozent und das Einzelfuttermittel als Kennung,
        Artikel-Nr. oder Name; ohne Komponentenname gilt das Einzelfuttermittel als Name (aufgeloest wird beim
        Speichern im Mandanten)."""
        if not isinstance(daten, dict):
            return daten
        daten = dict(daten)
        if daten.get("anteil") in (None, "") and daten.get("anteil_prozent") not in (None, ""):
            daten["anteil"] = float(daten["anteil_prozent"]) / 100
        if not daten.get("komponente_name") and daten.get("einzelfutter_id"):
            daten["komponente_name"] = str(daten["einzelfutter_id"])
        return daten
    min_anteil: Optional[float] = None
    max_anteil: Optional[float] = None
    sortierung: int = 0
    # PM-13: Zusatzstoff (VO (EG) 1831/2003) mit Kennnummer, Funktionsgruppe und Gehalt je kg Fertigfutter
    zusatzstoff_kennnummer: Optional[str] = Field(None, max_length=30)
    zusatzstoff_funktion: Optional[str] = Field(None, max_length=80)
    zusatzstoff_gehalt: Optional[float] = Field(None, ge=0)
    zusatzstoff_einheit: Optional[str] = Field(None, max_length=10)

    @model_validator(mode="after")
    def _zusatzstoff_vollstaendig(self) -> "RezeptKomponenteIn":
        if self.zusatzstoff_kennnummer and not (self.zusatzstoff_funktion and self.zusatzstoff_gehalt is not None
                                                and self.zusatzstoff_einheit):
            raise ValueError(f"{self.komponente_name}: Zusatzstoff braucht Funktionsgruppe, Gehalt und Einheit")
        return self


class RezeptKomponenteOut(RezeptKomponenteIn):
    id: str

    model_config = ConfigDict(from_attributes=True)


class RezeptIn(BaseModel):
    rezept_code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    tierart: str = Field(..., min_length=1, max_length=100)
    mischfutter_id: Optional[str] = None
    protein_ziel: Optional[float] = None
    energie_ziel: Optional[float] = None
    bemerkung: Optional[str] = None
    gueltig_ab: Optional[date] = None
    gueltig_bis: Optional[date] = None
    # PM-13: Pflichtangaben des Etiketts der produzierten Charge
    futtermittelart: Optional[str] = None
    haltbarkeit_tage: Optional[int] = Field(None, gt=0, le=3650)
    gebrauchsanweisung: Optional[str] = Field(None, max_length=2000)
    komponenten: list[RezeptKomponenteIn] = []

    @model_validator(mode="after")
    def _futtermittelart_bekannt(self) -> "RezeptIn":
        from app.services.futtermittel_etikett import FUTTERMITTELARTEN

        if self.futtermittelart is not None and self.futtermittelart not in FUTTERMITTELARTEN:
            raise ValueError(f"Futtermittelart muss eine von {', '.join(FUTTERMITTELARTEN)} sein")
        return self

    @model_validator(mode="after")
    def _anteile_ergeben_ein_ganzes(self) -> "RezeptIn":
        # Speichern sperrt eine Rezeptur, deren Anteile nicht 100 % ergeben (Abnahme PM-01, 25.12.2026).
        fehler = summenfehler(k.anteil for k in self.komponenten)
        if fehler:
            raise ValueError(fehler)
        for k in self.komponenten:
            if k.min_anteil is not None and k.anteil < k.min_anteil:
                raise ValueError(f"{k.komponente_name}: Anteil unter dem Mindestanteil")
            if k.max_anteil is not None and k.anteil > k.max_anteil:
                raise ValueError(f"{k.komponente_name}: Anteil ueber dem Hoechstanteil")
        return self


class RezeptOut(BaseModel):
    id: str
    rezept_code: str
    name: str
    tierart: str
    mischfutter_id: Optional[str] = None
    version: int = 1
    protein_ziel: Optional[float] = None
    energie_ziel: Optional[float] = None
    bemerkung: Optional[str] = None
    aktiv: bool = True
    gueltig_ab: Optional[date] = None
    gueltig_bis: Optional[date] = None
    futtermittelart: Optional[str] = None
    haltbarkeit_tage: Optional[int] = None
    gebrauchsanweisung: Optional[str] = None
    komponenten: list[RezeptKomponenteOut] = []

    model_config = ConfigDict(from_attributes=True)


# ── Einzelfuttermittel CRUD ────────────────────────────────────

@router.get("/einzelfuttermittel", response_model=list[EinzelfuttermittelOut],
            summary="Alle Einzelfuttermittel auflisten")
async def list_einzelfuttermittel(
    art: Optional[str] = Query(None, description="Filtern nach Art"),
    aktiv: bool = Query(True, description="Nur aktive"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_roles(user, READ_ROLES)
    q = db.query(Einzelfuttermittel).filter(Einzelfuttermittel.tenant_id == tenant_id)
    if aktiv:
        q = q.filter(Einzelfuttermittel.aktiv.is_(True))
    if art:
        q = q.filter(Einzelfuttermittel.art == art)
    return q.order_by(Einzelfuttermittel.name).all()


@router.get("/einzelfuttermittel/{futter_id}", response_model=EinzelfuttermittelOut,
            summary="Einzelfuttermittel-Stammdaten abrufen")
async def get_einzelfuttermittel(
    futter_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_roles(user, READ_ROLES)
    item = db.query(Einzelfuttermittel).filter(
        and_(Einzelfuttermittel.id == futter_id, Einzelfuttermittel.tenant_id == tenant_id)
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Einzelfuttermittel '{futter_id}' nicht gefunden")
    return item


@router.post("/einzelfuttermittel", response_model=EinzelfuttermittelOut, status_code=201,
             summary="Einzelfuttermittel anlegen")
async def create_einzelfuttermittel(
    payload: EinzelfuttermittelIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_roles(user, WRITE_ROLES)
    data = payload.model_dump()
    data.update({
        "feed_kind": infer_feed_kind(payload.art).value,
        "approval_status": "approved",
    })
    return FeedingFeedCatalogService(db, tenant_id, str(user.get("sub") or "unknown")).create_feed(data)


@router.put("/einzelfuttermittel/{futter_id}", response_model=EinzelfuttermittelOut,
            summary="Einzelfuttermittel aktualisieren")
async def update_einzelfuttermittel(
    futter_id: str,
    payload: EinzelfuttermittelIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_roles(user, WRITE_ROLES)
    service = FeedingFeedCatalogService(db, tenant_id, str(user.get("sub") or "unknown"))
    try:
        current = service.get_feed(futter_id)
    except FeedCatalogNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    data = payload.model_dump()
    data.update({
        "expected_revision": current["revision"],
        "reason": "Legacy-API-Kompatibilitaet",
        "feed_kind": infer_feed_kind(payload.art).value,
    })
    return service.update_feed(futter_id, data)


@router.delete("/einzelfuttermittel/{futter_id}", status_code=204,
               summary="Einzelfuttermittel deaktivieren", response_class=Response, response_model=None)
async def delete_einzelfuttermittel(
    futter_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_roles(user, WRITE_ROLES)
    service = FeedingFeedCatalogService(db, tenant_id, str(user.get("sub") or "unknown"))
    try:
        current = service.get_feed(futter_id)
        service.update_feed(futter_id, {
            "expected_revision": current["revision"], "reason": "Legacy-API-Deaktivierung",
            "aktiv": False, "approval_status": "retired",
        })
    except FeedCatalogNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)


# ── Mischfuttermittel CRUD ─────────────────────────────────────

@router.get("/mischfuttermittel", response_model=list[MischfuttermittelOut],
            summary="Alle Mischfuttermittel auflisten")
async def list_mischfuttermittel(
    tierart: Optional[str] = Query(None),
    aktiv: bool = Query(True),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_roles(user, READ_ROLES)
    q = db.query(Mischfuttermittel).filter(Mischfuttermittel.tenant_id == tenant_id)
    if aktiv:
        q = q.filter(Mischfuttermittel.aktiv.is_(True))
    if tierart:
        q = q.filter(Mischfuttermittel.tierart == tierart)
    return q.order_by(Mischfuttermittel.name).all()


@router.get("/mischfuttermittel/{misch_id}", response_model=MischfuttermittelOut,
            summary="Mischfuttermittel-Stammdaten abrufen")
async def get_mischfuttermittel(
    misch_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    item = db.query(Mischfuttermittel).filter(
        and_(Mischfuttermittel.id == misch_id, Mischfuttermittel.tenant_id == tenant_id)
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Mischfuttermittel '{misch_id}' nicht gefunden")
    return item


@router.post("/mischfuttermittel", response_model=MischfuttermittelOut, status_code=201,
             summary="Mischfuttermittel anlegen", dependencies=SCHREIBEN["FUTTERMITTEL"])
async def create_mischfuttermittel(
    payload: MischfuttermittelIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    item = Mischfuttermittel(id=uuid7(), tenant_id=tenant_id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/mischfuttermittel/{misch_id}", response_model=MischfuttermittelOut,
            summary="Mischfuttermittel aktualisieren", dependencies=SCHREIBEN["FUTTERMITTEL"])
async def update_mischfuttermittel(
    misch_id: str,
    payload: MischfuttermittelIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    item = db.query(Mischfuttermittel).filter(
        and_(Mischfuttermittel.id == misch_id, Mischfuttermittel.tenant_id == tenant_id)
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Mischfuttermittel '{misch_id}' nicht gefunden")
    for k, v in payload.model_dump().items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/mischfuttermittel/{misch_id}", status_code=204,
               summary="Mischfuttermittel deaktivieren", response_class=Response, response_model=None)
async def delete_mischfuttermittel(
    misch_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_roles(user, WRITE_ROLES)
    item = db.query(Mischfuttermittel).filter(
        and_(Mischfuttermittel.id == misch_id, Mischfuttermittel.tenant_id == tenant_id)
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Mischfuttermittel '{misch_id}' nicht gefunden")
    item.aktiv = False
    db.commit()
    return Response(status_code=204)


# ── Rezepte CRUD ───────────────────────────────────────────────

@router.get("/rezepte", response_model=list[RezeptOut],
            summary="Alle Rezepte auflisten")
async def list_rezepte(
    tierart: Optional[str] = Query(None),
    aktiv: bool = Query(True),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    try:
        q = db.query(FuttermittelRezept).options(
            joinedload(FuttermittelRezept.komponenten)
        ).filter(FuttermittelRezept.tenant_id == tenant_id)
        if aktiv:
            q = q.filter(FuttermittelRezept.aktiv.is_(True))
        if tierart:
            q = q.filter(FuttermittelRezept.tierart == tierart)
        return q.order_by(FuttermittelRezept.name).all()
    except Exception:
        db.rollback()
        return []


@router.get("/rezepte/{rezept_id}", response_model=RezeptOut,
            summary="Rezept-Stammdaten abrufen")
async def get_rezept(
    rezept_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    item = db.query(FuttermittelRezept).options(
        joinedload(FuttermittelRezept.komponenten)
    ).filter(
        and_(FuttermittelRezept.id == rezept_id, FuttermittelRezept.tenant_id == tenant_id)
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Rezept '{rezept_id}' nicht gefunden")
    return item


def _komponenten_im_mandanten(db: Session, tenant_id: str,
                              komponenten: list[RezeptKomponenteIn]) -> list[RezeptKomponenteIn]:
    """PM-01: Jede Komponente zeigt auf ein Einzelfuttermittel des Mandanten (Kennung, Artikel-Nr. oder eindeutiger
    Name). Unbekannt ist 422 - die Freigabe des Auftrags verlangt die Verknuepfung ohnehin (PM-04)."""
    ergebnis: list[RezeptKomponenteIn] = []
    for komp in komponenten:
        ref = (komp.einzelfutter_id or komp.komponente_name or "").strip()
        basis = db.query(Einzelfuttermittel).filter(Einzelfuttermittel.tenant_id == tenant_id)
        treffer = basis.filter(Einzelfuttermittel.id == ref).first() or basis.filter(
            Einzelfuttermittel.artikel_nummer == ref).first()
        if treffer is None:
            namen = basis.filter(Einzelfuttermittel.name == ref).limit(2).all()
            if len(namen) > 1:
                raise HTTPException(422, f"Einzelfuttermittel '{ref}' ist mehrdeutig - bitte die Artikel-Nr. angeben")
            treffer = namen[0] if namen else None
        if treffer is None:
            raise HTTPException(422, f"Einzelfuttermittel '{ref}' ist in diesem Mandanten nicht bekannt")
        name = komp.komponente_name if komp.komponente_name and komp.komponente_name != ref else treffer.name
        ergebnis.append(komp.model_copy(update={"einzelfutter_id": str(treffer.id), "komponente_name": name}))
    return ergebnis


@router.post("/rezepte", response_model=RezeptOut, status_code=201,
             summary="Rezept anlegen", dependencies=SCHREIBEN["FUTTERMITTEL"])
async def create_rezept(
    payload: RezeptIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    rezept = FuttermittelRezept(
        id=uuid7(),
        tenant_id=tenant_id,
        rezept_code=payload.rezept_code,
        name=payload.name,
        tierart=payload.tierart,
        mischfutter_id=payload.mischfutter_id,
        protein_ziel=payload.protein_ziel,
        energie_ziel=payload.energie_ziel,
        bemerkung=payload.bemerkung,
        gueltig_ab=payload.gueltig_ab,
        gueltig_bis=payload.gueltig_bis,
        futtermittelart=payload.futtermittelart,
        haltbarkeit_tage=payload.haltbarkeit_tage,
        gebrauchsanweisung=payload.gebrauchsanweisung,
    )
    for komp in _komponenten_im_mandanten(db, tenant_id, payload.komponenten):
        rezept.komponenten.append(RezeptKomponente(
            id=uuid7(),
            tenant_id=tenant_id,
            komponente_name=komp.komponente_name,
            einzelfutter_id=komp.einzelfutter_id,
            anteil=komp.anteil,
            min_anteil=komp.min_anteil,
            max_anteil=komp.max_anteil,
            sortierung=komp.sortierung,
            zusatzstoff_kennnummer=komp.zusatzstoff_kennnummer,
            zusatzstoff_funktion=komp.zusatzstoff_funktion,
            zusatzstoff_gehalt=komp.zusatzstoff_gehalt,
            zusatzstoff_einheit=komp.zusatzstoff_einheit,
        ))
    db.add(rezept)
    db.commit()
    db.refresh(rezept)
    return rezept


@router.put("/rezepte/{rezept_id}", response_model=RezeptOut,
            summary="Rezept aktualisieren (inkl. Komponenten)", dependencies=SCHREIBEN["FUTTERMITTEL"])
async def update_rezept(
    rezept_id: str,
    payload: RezeptIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    rezept = db.query(FuttermittelRezept).options(
        joinedload(FuttermittelRezept.komponenten)
    ).filter(
        and_(FuttermittelRezept.id == rezept_id, FuttermittelRezept.tenant_id == tenant_id)
    ).first()
    if not rezept:
        raise HTTPException(status_code=404, detail=f"Rezept '{rezept_id}' nicht gefunden")

    rezept.rezept_code = payload.rezept_code
    rezept.name = payload.name
    rezept.tierart = payload.tierart
    rezept.mischfutter_id = payload.mischfutter_id
    rezept.protein_ziel = payload.protein_ziel
    rezept.energie_ziel = payload.energie_ziel
    rezept.bemerkung = payload.bemerkung
    rezept.gueltig_ab = payload.gueltig_ab
    rezept.gueltig_bis = payload.gueltig_bis
    rezept.futtermittelart = payload.futtermittelart
    rezept.haltbarkeit_tage = payload.haltbarkeit_tage
    rezept.gebrauchsanweisung = payload.gebrauchsanweisung
    rezept.version = (rezept.version or 1) + 1

    # Replace components
    for old in rezept.komponenten:
        db.delete(old)
    db.flush()
    for komp in _komponenten_im_mandanten(db, tenant_id, payload.komponenten):
        rezept.komponenten.append(RezeptKomponente(
            id=uuid7(),
            tenant_id=tenant_id,
            komponente_name=komp.komponente_name,
            einzelfutter_id=komp.einzelfutter_id,
            anteil=komp.anteil,
            min_anteil=komp.min_anteil,
            max_anteil=komp.max_anteil,
            sortierung=komp.sortierung,
            zusatzstoff_kennnummer=komp.zusatzstoff_kennnummer,
            zusatzstoff_funktion=komp.zusatzstoff_funktion,
            zusatzstoff_gehalt=komp.zusatzstoff_gehalt,
            zusatzstoff_einheit=komp.zusatzstoff_einheit,
        ))
    db.commit()
    db.refresh(rezept)
    return rezept


@router.delete("/rezepte/{rezept_id}", status_code=204,
               summary="Rezept deaktivieren", response_class=Response, response_model=None, dependencies=SCHREIBEN["FUTTERMITTEL"])
async def delete_rezept(
    rezept_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    item = db.query(FuttermittelRezept).filter(
        and_(FuttermittelRezept.id == rezept_id, FuttermittelRezept.tenant_id == tenant_id)
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Rezept '{rezept_id}' nicht gefunden")
    item.aktiv = False
    db.commit()
    return Response(status_code=204)
