"""
Produktion – Mischfutter: Verfuegbarkeit, Rezepte & Produktionsauftraege

Liest Komponentenbestaende aus futtermittel_einzelfutter,
Rezepturen aus futtermittel_rezepte und persistiert Produktionsauftraege
in futtermittel_produktionsauftraege mit echtem Bestandsabzug.
"""

import logging
from datetime import datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.rezeptur_pruefung import hinderungsgruende
from app.core.tenant import get_tenant_id
from app.core.uuid7 import uuid7
from app.infrastructure.models.futtermittel_models import (
    Einzelfuttermittel,
    FuttermittelRezept,
    Mischfuttermittel,
    ProduktionsAuftrag,
)
from app.services.feed_inventory_link_service import FeedInventoryLinkError, FeedInventoryLinkService
from app.services.feed_production_chain_service import (
    FeedChainError,
    FeedProductionChainService,
    compute_verbrauch,
    fehlende_komponenten,
)
from app.api.v1.schemas.base import TypedObjectOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)




logger = logging.getLogger(__name__)

router = APIRouter(prefix="/produktion/mischfutter", tags=["Produktion - Mischfutter"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class KomponenteVerfuegbarkeit(BaseModel):
    id: str
    name: str
    verfuegbar_t: float
    einheit: str = "t"
    min_bestand_t: Optional[float] = None
    unter_minimum: bool = False


class RezeptKomponenteOut(BaseModel):
    komponente_name: str
    anteil: float
    einzelfutter_id: Optional[str] = None


class RezeptOut(BaseModel):
    id: str
    name: str
    rezept_code: str
    tierart: str
    protein_ziel: Optional[float] = None
    energie_ziel: Optional[float] = None
    komponenten: list[RezeptKomponenteOut] = []


class ProduktionsauftragIn(BaseModel):
    rezept_id: str = Field(..., min_length=1)
    menge_t: float = Field(..., gt=0)
    chargen_id: str = ""
    bemerkung: str = ""


class ProduktionsauftragOut(BaseModel):
    id: str
    chargen_id: str
    rezept_id: Optional[str]
    rezept_name: str
    menge_t: float
    status: str
    bestands_abzug_erfolgt: bool
    charge_id: Optional[str] = None
    verbrauch: Optional[list[dict]] = None
    fibu_journal_ref: Optional[str] = None
    created_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


def _to_out(auftrag: ProduktionsAuftrag) -> ProduktionsauftragOut:
    return ProduktionsauftragOut(
        id=auftrag.id,
        chargen_id=auftrag.chargen_id,
        rezept_id=auftrag.rezept_id,
        rezept_name=auftrag.rezept_name,
        menge_t=float(auftrag.menge_t),
        status=auftrag.status,
        bestands_abzug_erfolgt=auftrag.bestands_abzug_erfolgt,
        charge_id=auftrag.charge_id,
        verbrauch=auftrag.verbrauch,
        fibu_journal_ref=auftrag.fibu_journal_ref,  # PM-14: die Spalte FiBu-Buchung blieb immer leer
        created_at=auftrag.created_at.isoformat() if auftrag.created_at else None,
    )


class ProduktionsauftragStatusIn(BaseModel):
    status: str = Field(..., pattern="^(freigegeben|in_produktion|fertig|storniert)$")
    freigegeben_von: Optional[str] = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/verfuegbarkeit", response_model=list[KomponenteVerfuegbarkeit], summary="Verfuegbarkeit abrufen")
async def get_verfuegbarkeit(
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Aktuelle Komponentenverfuegbarkeit aus Einzelfuttermittel-Bestaenden."""
    try:
        items = db.query(Einzelfuttermittel).filter(
            and_(Einzelfuttermittel.tenant_id == tenant_id, Einzelfuttermittel.aktiv.is_(True))
        ).order_by(Einzelfuttermittel.name).all()
    except Exception:
        db.rollback()
        return []

    return [
        KomponenteVerfuegbarkeit(
            id=item.id,
            name=item.name,
            verfuegbar_t=float(item.verfuegbar_t or 0),
            einheit=item.einheit or "t",
            min_bestand_t=float(item.min_bestand_t) if item.min_bestand_t else None,
            unter_minimum=(
                item.min_bestand_t is not None
                and item.verfuegbar_t is not None
                and item.verfuegbar_t < item.min_bestand_t
            ),
        )
        for item in items
    ]


@router.get("/rezepte", response_model=list[RezeptOut], summary="Rezepte abrufen")
async def get_rezepte(
    tierart: Optional[str] = Query(None),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Liste aller aktiven Mischfutter-Rezepturen mit Komponentenanteilen."""
    try:
        q = db.query(FuttermittelRezept).options(
            joinedload(FuttermittelRezept.komponenten)
        ).filter(
            and_(FuttermittelRezept.tenant_id == tenant_id, FuttermittelRezept.aktiv.is_(True))
        )
        if tierart:
            q = q.filter(FuttermittelRezept.tierart == tierart)
        rezepte = q.order_by(FuttermittelRezept.name).all()
    except Exception:
        db.rollback()
        return []
    return [
        RezeptOut(
            id=r.id,
            name=r.name,
            rezept_code=r.rezept_code,
            tierart=r.tierart,
            protein_ziel=float(r.protein_ziel) if r.protein_ziel else None,
            energie_ziel=float(r.energie_ziel) if r.energie_ziel else None,
            komponenten=[
                RezeptKomponenteOut(
                    komponente_name=k.komponente_name,
                    anteil=float(k.anteil),
                    einzelfutter_id=k.einzelfutter_id,
                )
                for k in sorted(r.komponenten, key=lambda x: x.sortierung)
            ],
        )
        for r in rezepte
    ]


@router.post("/auftrag", response_model=ProduktionsauftragOut, status_code=201, summary="Produktionsauftrag anlegen", dependencies=SCHREIBEN["PRODUKTION"])
async def create_produktionsauftrag(
    payload: ProduktionsauftragIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Mischfutter-Produktionsauftrag erstellen und Bestand reservieren."""
    # Validate recipe exists
    try:
        rezept = db.query(FuttermittelRezept).options(
            joinedload(FuttermittelRezept.komponenten)
        ).filter(
            and_(FuttermittelRezept.id == payload.rezept_id, FuttermittelRezept.tenant_id == tenant_id)
        ).first()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=404, detail=f"Rezept '{payload.rezept_id}' nicht gefunden")
    if not rezept:
        raise HTTPException(status_code=404, detail=f"Rezept '{payload.rezept_id}' nicht gefunden")
    # Nur ein aktives, gueltiges Rezept mit Anteilsumme 100 % wird produziert (Abnahme PM-04, 25.12.2026).
    gruende = hinderungsgruende(rezept)
    if gruende:
        raise HTTPException(
            status_code=422,
            detail={"message": "Rezept ist nicht produzierbar", "gruende": gruende},
        )

    # Check component availability
    menge = Decimal(str(payload.menge_t))
    fehlend = []
    for komp in rezept.komponenten:
        benoetigte_menge = menge * komp.anteil
        if komp.einzelfutter_id:
            ef = db.query(Einzelfuttermittel).filter(
                and_(Einzelfuttermittel.id == komp.einzelfutter_id, Einzelfuttermittel.tenant_id == tenant_id)
            ).first()
            if ef and (ef.verfuegbar_t or 0) < benoetigte_menge:
                fehlend.append(f"{komp.komponente_name}: benötigt {float(benoetigte_menge):.2f}t, verfügbar {float(ef.verfuegbar_t or 0):.2f}t")

    if fehlend:
        raise HTTPException(
            status_code=409,
            detail={"message": "Unzureichende Komponentenbestände", "fehlend": fehlend},
        )

    chargen_id = payload.chargen_id or f"MF-{datetime.now().strftime('%y%m%d')}-{uuid7()[:6].upper()}"

    auftrag = ProduktionsAuftrag(
        id=uuid7(),
        tenant_id=tenant_id,
        chargen_id=chargen_id,
        rezept_id=rezept.id,
        rezept_name=rezept.name,
        menge_t=menge,
        status="erstellt",
        bemerkung=payload.bemerkung or None,
    )
    db.add(auftrag)
    db.commit()
    db.refresh(auftrag)
    return _to_out(auftrag)


def _fertigwarenzugang(db: Session, tenant_id: str, auftrag: ProduktionsAuftrag, akteur: Optional[str],
                       einstandspreis=None) -> dict:
    """Erzeugnis der Fertigmeldung ins Lager buchen (PM-05): Artikel aus dem Mischfutter des Rezepts, sonst dem Rezept."""
    nummer, name = None, auftrag.rezept_name
    rezept = db.query(FuttermittelRezept).filter(
        FuttermittelRezept.id == auftrag.rezept_id, FuttermittelRezept.tenant_id == tenant_id,
    ).first() if auftrag.rezept_id else None
    if rezept is not None:
        nummer, name = rezept.rezept_code, rezept.name
        if rezept.mischfutter_id:
            produkt = db.query(Mischfuttermittel).filter(
                Mischfuttermittel.id == rezept.mischfutter_id, Mischfuttermittel.tenant_id == tenant_id,
            ).first()
            if produkt is not None:
                nummer, name = produkt.produkt_code, produkt.name
    return FeedInventoryLinkService(db, tenant_id).book_finished_goods(
        production_order_id=auftrag.id, artikel_nummer=(nummer or f"MF-{auftrag.id}")[:50], name=name,
        menge_t=auftrag.menge_t, chargen_id=auftrag.chargen_id, booked_by=akteur or "produktion",
        unit_cost=einstandspreis,
    )


@router.patch("/auftrag/{auftrag_id}/status", response_model=ProduktionsauftragOut, summary="Auftrag status aktualisieren", dependencies=SCHREIBEN["PRODUKTION"])
async def update_auftrag_status(
    auftrag_id: str,
    payload: ProduktionsauftragStatusIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Produktionsauftrag-Status ändern. Bei 'freigegeben' wird Bestand abgezogen."""
    return wechsle_auftragsstatus(auftrag_id, payload, tenant_id, db)


def wechsle_auftragsstatus(auftrag_id: str, payload: ProduktionsauftragStatusIn, tenant_id: str, db: Session):
    """Statuswechsel des Mischfutterauftrags mit Komponentenabzug, Charge und Fertigwarenzugang.

    Ein Weg fuer den Endpunkt und den Produktionsleitstand (PM-07, 25.12.2026): vorher schaltete der Leitstand nur
    seine Projektion weiter, ohne dass Auftrag, Bestand oder Charge sich aenderten.
    """
    auftrag = db.query(ProduktionsAuftrag).filter(
        and_(ProduktionsAuftrag.id == auftrag_id, ProduktionsAuftrag.tenant_id == tenant_id)
    ).first()
    if not auftrag:
        raise HTTPException(status_code=404, detail=f"Auftrag '{auftrag_id}' nicht gefunden")

    # Validate state transition
    valid_transitions = {
        "erstellt": ["freigegeben", "storniert"],
        "freigegeben": ["in_produktion", "storniert"],
        "in_produktion": ["fertig", "storniert"],
    }
    if payload.status not in valid_transitions.get(auftrag.status, []):
        raise HTTPException(
            status_code=409,
            detail=f"Ungültiger Statusübergang: {auftrag.status} → {payload.status}",
        )

    chain = FeedProductionChainService(db, tenant_id)

    # Deduct inventory on 'freigegeben' — Snapshot persistieren (FEED-CHAIN-001)
    if payload.status == "freigegeben" and not auftrag.bestands_abzug_erfolgt and auftrag.rezept_id:
        rezept = db.query(FuttermittelRezept).options(
            joinedload(FuttermittelRezept.komponenten)
        ).filter(FuttermittelRezept.id == auftrag.rezept_id).first()
        if rezept:
            snapshot = compute_verbrauch(auftrag.menge_t, rezept.komponenten)
            fehlend = fehlende_komponenten(snapshot, chain.bestaende_fuer(snapshot))
            if fehlend:
                raise HTTPException(
                    status_code=409,
                    detail={"message": "Unzureichende Komponentenbestände bei Freigabe", "fehlend": fehlend},
                )
            # PM-04 (25.12.2026): fail-closed. Eine Komponente ohne Einzelfuttermittel wurde weder geprueft noch
            # abgebucht, und ohne aktives Lager sank der Einzelfutter-Bestand ohne Lagerbewegung - Bestandsfuehrung
            # und Bewegungsbuch liefen still auseinander.
            ohne_stamm = [str(r.get("name")) for r in snapshot if not r.get("einzelfutter_id")]
            if ohne_stamm:
                raise HTTPException(status_code=409, detail={
                    "message": "Komponenten ohne Einzelfuttermittel lassen sich nicht abbuchen",
                    "komponenten": ohne_stamm})
            inv_link = FeedInventoryLinkService(db, tenant_id)
            if not inv_link.resolve_warehouse_id():
                raise HTTPException(status_code=409, detail="Kein aktives Lager fuer die Komponentenbuchung")
            chain.apply_verbrauch(snapshot, richtung=-1)
            try:
                buchung = inv_link.book_snapshot_movements(
                    snapshot=snapshot,
                    direction=-1,
                    production_order_id=auftrag.id,
                    booked_by=payload.freigegeben_von or "system",
                )
            except FeedInventoryLinkError as fehler:
                # Lagerbestand reicht nicht (Buchungsdienst, 25.11.2026) - Freigabe ohne Teilbuchung zurueckweisen.
                db.rollback()
                raise HTTPException(status_code=409, detail=f"Lagerbestand reicht nicht: {fehler}") from fehler
            if not buchung.get("ok") or buchung.get("skipped"):
                db.rollback()
                raise HTTPException(status_code=409, detail={
                    "message": "Komponentenbuchung unvollstaendig - Freigabe zurueckgewiesen",
                    "uebersprungen": buchung.get("skipped") or [buchung.get("reason")]})
            # PM-14: Verbrauch zum gleitenden Durchschnitt bewerten (ein Abgang aendert ihn nicht).
            from app.core.business_time import business_today
            from app.services.produktionsbewertung import bewerte_verbrauch
            artikel = {str(r["einzelfutter_id"]): inv_link.ensure_article_link(str(r["einzelfutter_id"]))["article_id"]
                       for r in snapshot}
            # PM-12: welche Rohwarencharge abgebucht wurde (FIFO-Teile der Lagerbewegung)
            teile = {m.get("einzelfutter_id"): m.get("chargen") for m in buchung.get("movements", []) if m.get("chargen")}
            snapshot = [{**r, "chargen": teile.get(str(r["einzelfutter_id"]), r.get("chargen"))} for r in snapshot]
            auftrag.verbrauch = bewerte_verbrauch(db, tenant_id, snapshot, artikel, business_today())
            auftrag.bestands_abzug_erfolgt = True
        auftrag.freigegeben_von = payload.freigegeben_von
        auftrag.freigegeben_am = datetime.now()

    # Return inventory on 'storniert' — exakt den Freigabe-Snapshot restaurieren
    if payload.status == "storniert" and auftrag.bestands_abzug_erfolgt:
        storno_snapshot = chain.snapshot_or_recipe(auftrag)
        chain.apply_verbrauch(storno_snapshot, richtung=+1)
        FeedInventoryLinkService(db, tenant_id).book_snapshot_movements(
            snapshot=storno_snapshot,
            direction=+1,
            production_order_id=auftrag.id,
            booked_by=payload.freigegeben_von or "system",
        )
        auftrag.bestands_abzug_erfolgt = False

    # 'fertig' erzeugt die Fertigwaren-Charge, bucht das Erzeugnis zum Herstellwert zu und entwirft die Umbuchung (PM-14).
    if payload.status == "fertig":
        from app.services.produktionsbewertung import einstandspreis_je_t
        try:
            charge = chain.complete_to_charge(auftrag)
            zugang = _fertigwarenzugang(db, tenant_id, auftrag, payload.freigegeben_von or auftrag.freigegeben_von,
                                        einstandspreis_je_t(auftrag.verbrauch, auftrag.menge_t))
        except (FeedChainError, FeedInventoryLinkError) as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        charge.produktionsprozess = {**(charge.produktionsprozess or {}), "lagerzugang": zugang}
        from app.services.produktion_rohwarenchargen import verknuepfe_mit_fertigcharge
        verknuepfe_mit_fertigcharge(db, tenant_id, auftrag.verbrauch, auftrag.chargen_id, zugang.get("movement_id"),
                                    payload.freigegeben_von or auftrag.freigegeben_von)
        auftrag.fertig_am = datetime.now()

        if not auftrag.fibu_journal_ref and zugang.get("article_id"):
            auftrag.fibu_journal_ref = _produktionsbuchung(db, tenant_id, auftrag, str(zugang["article_id"]))
        # Fehlende Bewertung sichtbar melden; ohne Beleg keine FiBu-Referenz setzen.
        if not auftrag.fibu_journal_ref:
            _report_missing_production_valuation(auftrag)

    auftrag.status = payload.status
    db.commit()
    db.refresh(auftrag)
    return _to_out(auftrag)


def _produktionsbuchung(db: Session, tenant_id: str, auftrag: ProduktionsAuftrag, erzeugnis_id: str) -> Optional[str]:
    """Buchungsentwurf Bestand Erzeugnis an Bestand Rohstoffe (PM-14) - oder None, wenn Bewertung/Konto fehlt."""
    from app.core.business_time import business_today
    from app.services.bestandsbewertung import BuchungNichtMoeglich
    from app.services.produktionsbewertung import entwerfe_produktionsbuchung

    referenz = f"PROD-{auftrag.chargen_id}"[:50]
    try:
        with db.begin_nested():  # ein gescheiterter Entwurf nimmt den Abschluss nicht mit
            return entwerfe_produktionsbuchung(
                db, tenant_id, referenz, f"Produktion {auftrag.chargen_id} {auftrag.rezept_name}", business_today(),
                erzeugnis_id, list(auftrag.verbrauch or []))
    except BuchungNichtMoeglich as grund:
        logger.warning("Produktionsabschluss %s ohne Buchungsentwurf: %s", auftrag.chargen_id, grund)
        return None


def _report_missing_production_valuation(auftrag: ProduktionsAuftrag) -> None:
    """Report the missing valuation; never produce a zero-value journal.

    Operational completion remains possible with fibu_journal_ref unset.
    A real booking requires a separately verified inventory valuation model.
    """
    from app.core.metrics import critical_data_path_errors_total

    critical_data_path_errors_total.labels(
        endpoint="produktion_mischfutter_fibu", error_type="valuation_missing"
    ).inc()
    logger.error(
        "Keine FiBu-Buchung fuer Produktionsabschluss %s: verifizierte Bestandsbewertung fehlt",
        auftrag.chargen_id,
    )


@router.get("/auftraege", response_model=list[ProduktionsauftragOut], summary="Auftraege auflisten")
async def list_auftraege(
    status: Optional[str] = Query(None),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Alle Produktionsauftraege auflisten."""
    q = db.query(ProduktionsAuftrag).filter(ProduktionsAuftrag.tenant_id == tenant_id)
    if status:
        q = q.filter(ProduktionsAuftrag.status == status)
    auftraege = q.order_by(ProduktionsAuftrag.created_at.desc()).all()
    return [_to_out(a) for a in auftraege]


@router.get("/auftraege/{ref}/trace", response_model=TypedObjectOut, summary="Belegkette Auftrag ↔ Charge ↔ Komponenten")
async def trace_auftrag(
    ref: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Rückverfolgung zu Auftrag-ID oder chargen_id (FEED-CHAIN-001)."""
    result = FeedProductionChainService(db, tenant_id).trace(ref)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Auftrag '{ref}' nicht gefunden")
    return result


@router.get("/auftraege/{ref}/etikett", response_model=TypedObjectOut,
            summary="Etikett der produzierten Charge (VO (EG) 767/2009)")
async def etikett_der_charge(
    ref: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """PM-13: Etikett aus Charge, Verbrauchs-Snapshot, Produktionsrezept und Firmenangaben; fehlt eine Pflichtangabe,
    antwortet der Weg 422 mit der Liste - ein unvollstaendiges Etikett entsteht nicht."""
    from app.services.futtermittel_etikett import ChargeUnbekannt, EtikettUnvollstaendig, etikett_der_charge as bauen

    try:
        return bauen(db, tenant_id, ref)
    except ChargeUnbekannt as exc:
        raise HTTPException(status_code=404, detail=f"Charge '{ref}' nicht gefunden") from exc
    except EtikettUnvollstaendig as exc:
        raise HTTPException(status_code=422, detail={"meldung": "Etikett unvollstaendig",
                                                     "fehlende_angaben": exc.fehlend}) from exc


@router.get("/inventory-links", response_model=TypedObjectOut, summary="Einzelfutter ↔ Lagerartikel-Mapping (FEED-CHAIN-004)")
async def list_inventory_links(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    mapped: bool | None = Query(None, description="true = nur verknuepfte, false = nur offene"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    return FeedInventoryLinkService(db, tenant_id).list_links(
        limit=limit, offset=offset, mapped=mapped
    )


@router.post(
    "/inventory-links/{einzelfutter_id}/ensure", response_model=TypedObjectOut,
    summary="Lagerartikel für Einzelfuttermittel anlegen oder verknüpfen", dependencies=SCHREIBEN["PRODUKTION"])
async def ensure_inventory_link(
    einzelfutter_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    try:
        result = FeedInventoryLinkService(db, tenant_id).ensure_article_link(einzelfutter_id)
        db.commit()
        return result
    except FeedInventoryLinkError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
