"""Lesender Belegweg: jeder Beleg in der Form des Belegvertrags (BELEG-011).

Die Belegmaske, ein MCP-Werkzeug und jede andere Stelle lesen Belege hier — nicht aus dem Speicher der Domaene.
Heute liefert DocFlow; weitere belegfuehrende Domaenen haengen einen eigenen Adapter ein.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.beleg_roles import darf, verlange
from app.auth.deps import get_current_user
from app.core.belegvertrag import BELEGARTEN, Beleg
from app.core.screen_definitions_beleg import zustandsfeld
from app.core.database import get_db
from app.core.mask_screen_summary_common import build_tab_page
from app.core.tenant import get_tenant_id
from app.services import docflow_belegaktionen
from app.services.docflow_belegadapter import lies_beleg
from app.services.mask_action_runtime_service import MaskActionResult, run_delegated_mask_action
from app.services.docflow_service import DocflowService
from app.api.v1.schemas.base import TypedObjectOut
from app.api.v1.schemas.beleg_liste_schemas import BelegListe
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)

router = APIRouter()


@router.get("/{belegart}", response_model=BelegListe, summary="Belege einer Belegart (DocFlow, einziger Belegspeicher)")
def beleg_liste(
    belegart: str,
    status: Optional[str] = Query(None, max_length=40),
    beleg_nr: Optional[str] = Query(None, max_length=60),
    partner: Optional[str] = Query(None, max_length=80),
    limit: int = Query(200, ge=1, le=500),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Die Liste der Belegmaske: dieselben Rechte wie der Einzelbeleg, Betraege nur mit Preisrecht."""
    if belegart not in BELEGARTEN:
        raise HTTPException(status_code=404, detail="Belegart nicht bekannt")
    verlange(nutzer, "lesen", belegart)
    from app.services.beleg_liste import beleg_zeilen

    items = beleg_zeilen(db, tenant_id, lambda recht, art: darf(nutzer, recht, art), arten=[belegart],
                         status=status, beleg_nr=beleg_nr, partner=partner, limit=limit)
    return {"items": items, "total": len(items)}


class NummernReservierung(BaseModel):
    doc_number: str
    reserviert_bis: str


@router.post("/{belegart}/nummer-reservieren", response_model=NummernReservierung,
             summary="Naechste Belegnummer fuer die Anlage reservieren (dieselbe Person: dieselbe Nummer, 24 h)",
             dependencies=SCHREIBEN["BELEGE"])
def beleg_nummer_reservieren(
    belegart: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Nutzervorgabe 02.12.2026: die Anlagemaske zeigt beim Oeffnen die naechste Nummer als reserviert. Die Anlage
    bindet sie (ohne mitgeschickte Nummer), die Freigabe behaelt sie; Unverbrauchtes geht in den Pool zurueck."""
    if belegart not in BELEGARTEN:
        raise HTTPException(404, 'Belegvariante nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    akteur = str((nutzer or {}).get("sub") or "").strip() if isinstance(nutzer, dict) else ""
    if not akteur:
        raise HTTPException(403, "Gepruefter Bearbeiter fehlt")
    from app.services.beleg_nummernreservierung import reservieren

    ergebnis = reservieren(db, tenant_id, belegart, akteur)
    db.commit()
    return ergebnis


class EntwurfTreffer(BaseModel):
    id: str
    doc_number: str


@router.get("/{belegart}/entwurf", response_model=EntwurfTreffer,
            summary="Gespeicherten Entwurf einer Belegart ueber seine Belegnummer finden")
def beleg_entwurf_nach_nummer(
    belegart: str, nummer: str = Query(..., min_length=1, max_length=60),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Wie in L3: Nummer eingeben, Entwurf oeffnen. Nur Entwuerfe dieses Mandanten und dieser Belegart; ein
    freigegebener Beleg wird hier nicht gefunden (der steht in der Liste)."""
    if belegart not in BELEGARTEN:
        raise HTTPException(404, 'Belegvariante nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    from sqlalchemy import text

    treffer = db.execute(text("""
        SELECT id, doc_number FROM domain_docflow.document_headers
        WHERE tenant_id = :tenant AND doc_type = :art AND doc_number = :nummer
          AND status = 'draft' AND deleted_at IS NULL
    """), {"tenant": tenant_id, "art": belegart, "nummer": nummer.strip()}).mappings().first()
    if not treffer:
        raise HTTPException(404, "Kein Entwurf mit dieser Belegnummer.")
    return {"id": str(treffer["id"]), "doc_number": str(treffer["doc_number"])}


@router.get("/{belegart}/partner-auswahl",response_model=TypedObjectOut, summary="Mandantengebundene Partnerauswahl fuer Belegentwuerfe")
def beleg_partner_auswahl(
    belegart: str, q: str = Query('', max_length=120), limit: int = Query(25, ge=1, le=50),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    if belegart not in BELEGARTEN:
        raise HTTPException(404, 'Belegvariante nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    from app.services.docflow_creation_context import search_partners
    return {'items': search_partners(db, tenant_id, belegart, q.strip(), limit)}


@router.get("/{belegart}/artikel-auswahl", response_model=TypedObjectOut,
            summary="Artikelauswahl fuer Belegpositionen (Suchbegriff, Nummer, Name)")
def beleg_artikel_auswahl(
    belegart: str, q: str = Query('', max_length=120), limit: int = Query(25, ge=1, le=50),
    partner: Optional[str] = Query(None, max_length=64),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Mit ``partner``: Artikel aus frueheren Belegen des Partners zuerst (ohne Eingabe nur diese)."""
    if belegart not in BELEGARTEN:
        raise HTTPException(404, 'Belegvariante nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    from app.services.beleg_artikel import suche_artikel
    spalte = "supplier_id" if BELEGARTEN[belegart].partnerrolle == "lieferant" else "customer_id"
    return {'items': suche_artikel(db, tenant_id, q, limit, partner_spalte=spalte, partner=(partner or "").strip() or None)}


@router.get("/{belegart}/artikel-vorbelegung", response_model=TypedObjectOut,
            summary="Vorschlaege fuer eine Belegposition: Stammdaten, Chargen (FEFO), Lagerplatz, Preise")
async def beleg_artikel_vorbelegung(
    belegart: str, artikel: str = Query(..., min_length=1, max_length=80),
    partner: Optional[str] = Query(None, max_length=64), menge: float = Query(1, ge=0),
    waehrung: Optional[str] = Query(None, min_length=3, max_length=3),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Alles ist Vorschlag; der Server prueft beim Speichern wie bisher. Preise nur mit Preisrecht.

    ``waehrung`` = Belegwaehrung: der Preisvorschlag wird mit dem EZB-Tageskurs dorthin umgerechnet."""
    if belegart not in BELEGARTEN:
        raise HTTPException(404, 'Belegvariante nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    from app.services.beleg_artikel import vorbelegung
    daten = vorbelegung(db, tenant_id, belegart, artikel.strip(), partner)
    if daten is None:
        raise HTTPException(404, 'Artikel im Mandanten nicht gefunden')
    if not (daten.pop('mit_preisen') and darf(nutzer, 'preise', belegart)):
        for feld in ('stammpreis', 'letzter_preis_erhalten', 'letzter_preis_angeboten'):
            daten[feld] = None
        return {**daten, 'preis': None}
    preis = await _preisvorschlag(db, tenant_id, belegart, daten, partner, menge)
    return {**daten, 'preis': _in_belegwaehrung(db, tenant_id, preis, waehrung)}


def _in_belegwaehrung(db: Session, tenant_id: str, preis: dict[str, Any], waehrung: Optional[str]) -> dict[str, Any]:
    """Preisvorschlag in die Belegwaehrung (EZB-Tageskurs); ohne Kurs kein Preis, aber der Grund."""
    from decimal import Decimal

    from app.core.business_time import business_today
    from app.services.waehrungskurse import umrechnen

    von = preis.pop('waehrung', 'EUR') or 'EUR'
    if preis.get('unit_price') is None or not waehrung or waehrung.upper() == von.upper():
        return preis
    ergebnis = umrechnen(db, tenant_id, Decimal(str(preis['unit_price'])), von, waehrung, business_today())
    if ergebnis is None:
        return {**preis, 'unit_price': None,
                'fehler': f'Kein Tageskurs fuer {von}/{waehrung.upper()} - bitte die amtlichen Kurse abrufen.'}
    return {**preis, 'unit_price': float(ergebnis[0]), 'umrechnung': ergebnis[1]}


async def _preisvorschlag(db: Session, tenant_id: str, belegart: str, daten: dict[str, Any],
                          partner: Optional[str], menge: float) -> dict[str, Any]:
    """Verkauf: die Preiskaskade (eine Quelle, ``pricing.calculate_price``). Einkauf: letzter Einkaufspreis beim
    Lieferanten, sonst der Einkaufspreis des Stamms."""
    from decimal import Decimal

    if BELEGARTEN[belegart].richtung == 'einkauf':
        letzter = daten.get('letzter_preis_erhalten')
        if letzter:
            return {'unit_price': letzter['preis'], 'discount_percent': letzter['rabatt_prozent'], 'quelle': 'letzter_einkauf',
                    'waehrung': letzter.get('waehrung') or 'EUR'}
        return {'unit_price': daten['stammpreis'], 'discount_percent': 0, 'quelle': 'stamm'}
    from app.api.v1.endpoints.pricing import calculate_price
    try:
        ergebnis = await calculate_price(article_id=daten['artikel_id'], customer_id=partner,
                                         quantity=Decimal(str(menge or 1)), contract_id=None, user_role=None,
                                         tenant_id=tenant_id, db=db)
    except HTTPException as exc:
        # Wer einen Preis nicht vollstaendig ermitteln kann, nennt keinen (Preiskaskade); der Bearbeiter sieht warum.
        return {'unit_price': None, 'discount_percent': None, 'quelle': None, 'fehler': str(exc.detail)}
    return {'unit_price': float(ergebnis.list_price), 'discount_percent': float(ergebnis.discount),
            'quelle': ergebnis.source}


@router.get("/{belegart}/abladestellen", response_model=TypedObjectOut,
            summary="Abladestellen (Anschriften) des Belegpartners, zuletzt benutzte zuerst")
def beleg_abladestellen(
    belegart: str, partner: Optional[str] = Query(None, max_length=64), q: str = Query('', max_length=120),
    artikel: Optional[str] = Query(None, max_length=80), limit: int = Query(25, ge=1, le=50),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    if belegart not in BELEGARTEN:
        raise HTTPException(404, 'Belegvariante nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    from app.services.beleg_abladestellen import abladestellen
    return {'items': abladestellen(db, tenant_id, belegart, partner, q, artikel, limit)}


@router.get("/{belegart}/kopfauswahl/{baustein}/{feld}", response_model=TypedObjectOut,
            summary="Auswahlwerte eines Kopffelds aus dem Stamm (Zahlungsbedingung, Niederlassung, Kostenstelle, Lager)")
def beleg_kopfauswahl(
    belegart: str, baustein: str, feld: str, q: str = Query('', max_length=120), limit: int = Query(25, ge=1, le=50),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db), nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    from app.services.beleg_kopfauswahl import kopfauswahl, quelle
    if belegart not in BELEGARTEN or quelle(baustein, feld) is None:
        raise HTTPException(404, 'Auswahl nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    return {'items': kopfauswahl(db, tenant_id, baustein, feld, q, limit)}


@router.get("/{belegart}/positionsauswahl/{feld}", response_model=TypedObjectOut,
            summary="Auswahlwerte eines Positionsfelds (Charge, Einheit, Steuerschluessel, Kontrakt, Lager)")
def beleg_positionsauswahl(
    belegart: str, feld: str, q: str = Query('', max_length=120), artikel: Optional[str] = Query(None, max_length=80),
    partner: Optional[str] = Query(None, max_length=64), limit: int = Query(25, ge=1, le=50),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db), nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    from app.services.beleg_positionsauswahl import FELDER, positionsauswahl
    if belegart not in BELEGARTEN or feld not in FELDER:
        raise HTTPException(404, 'Auswahl nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    return {'items': positionsauswahl(db, tenant_id, belegart, feld, q, artikel, partner, limit)}


class _NeueAbladestelle(BaseModel):
    name_1: str = Field(..., min_length=1, max_length=255)
    name_2: Optional[str] = Field(None, max_length=255)
    street: str = Field(..., min_length=1, max_length=255)
    house_number: Optional[str] = Field(None, max_length=20)
    postal_code: str = Field(..., min_length=1, max_length=20)
    city: str = Field(..., min_length=1, max_length=255)
    country: Optional[str] = Field(None, max_length=60)


@router.post("/{belegart}/abladestellen", response_model=TypedObjectOut, status_code=201,
             summary="Neue Abladestelle als Lieferanschrift am Geschaeftspartner anlegen",
             dependencies=SCHREIBEN["CRM"])
def beleg_abladestelle_anlegen(
    belegart: str, daten: _NeueAbladestelle, partner: str = Query(..., min_length=1, max_length=64),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Stammdaten, nicht nur Beleg: die Anschrift steht danach in der Kundenakte und in jeder weiteren Auswahl."""
    if belegart not in BELEGARTEN:
        raise HTTPException(404, 'Belegvariante nicht gefunden')
    verlange(nutzer, 'bearbeiten', belegart)
    from app.services.beleg_abladestellen import abladestelle_anlegen
    return abladestelle_anlegen(db, tenant_id, belegart, partner, daten.model_dump(exclude_none=True))


@router.get("/{belegart}/kennzahlen", response_model=TypedObjectOut, summary="Kennzahlen einer Belegart fuer Cockpits")
def beleg_kennzahlen(
    belegart: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Offene Belege, Volumen und Partner einer Belegart aus DocFlow (BELEG-052).

    Ersetzt die alte Bestellstatistik, deren Schluessel nie zu den Cockpit-Kacheln passten. Offen: freigegeben oder
    bestaetigt. Volumen: Brutto aller ausgestellten, nicht stornierten Belege - nur mit Preisrecht, sonst ``None``.
    """
    from sqlalchemy import text

    if belegart not in BELEGARTEN:
        raise HTTPException(status_code=404, detail="Belegart nicht bekannt")
    verlange(nutzer, "lesen", belegart)
    zeile = db.execute(text("""
        SELECT COUNT(*) FILTER (WHERE status IN ('open', 'confirmed')) AS offen,
               COALESCE(SUM(total_gross) FILTER (WHERE status NOT IN ('draft', 'cancelled', 'reversed')), 0) AS volumen,
               COUNT(DISTINCT COALESCE(supplier_id, customer_id))
                   FILTER (WHERE status NOT IN ('draft', 'cancelled', 'reversed')) AS partner
        FROM domain_docflow.document_headers
        WHERE tenant_id = :t AND doc_type = :art AND deleted_at IS NULL
    """), {"t": tenant_id, "art": belegart}).mappings().one()
    mit_preisen = BELEGARTEN[belegart].mit_preisen and darf(nutzer, "preise", belegart)
    return {"offen": int(zeile["offen"]), "volumen": round(float(zeile["volumen"]), 2) if mit_preisen else None,
            "partner": int(zeile["partner"])}


def _lies(belegart: str, beleg_id: str, tenant_id: str, db: Session, nutzer: Any) -> Beleg:
    return beleg_lesen(belegart, beleg_id, tenant_id, db, nutzer)


class BelegDruckOut(BaseModel):
    dateiname: str
    pdf: str


@router.get("/{belegart}/{beleg_id}/druck", response_model=BelegDruckOut, summary="Beleg als PDF (Belegdruck)")
def beleg_druck(
    belegart: str,
    beleg_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, str]:
    """Derselbe Beleg und dieselben Rechte wie der Belegvertrag; ohne Preisrecht ohne Preise. Schreibt nichts."""
    from app.services.beleg_druck import beleg_druck as drucken

    return drucken(_lies(belegart, beleg_id, tenant_id, db, nutzer))


@router.get("/{belegart}/{beleg_id}/kopf", response_model=TypedObjectOut, summary="Belegkopf fuer die Belegmaske")
def beleg_kopf(
    belegart: str,
    beleg_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Der Kopf des Belegs als flache Felder — dieselben Daten und Rechte wie der Belegvertrag."""
    beleg = _lies(belegart, beleg_id, tenant_id, db, nutzer)
    kopf: dict[str, Any] = {
        "beleg_id": beleg.beleg_id, "belegart": beleg.belegart, "beleg_nr": beleg.beleg_nr, "status": beleg.status,
        "belegdatum": beleg.belegdatum.isoformat(), "version": beleg.version,
        "partner_nummer": beleg.partner.nummer if beleg.partner else None,
        "partner_name": beleg.partner.name if beleg.partner else None,
        "partner_id": beleg.partner.kennung if beleg.partner else None,
        "preise_sichtbar": beleg.preise_sichtbar,
        "buchungsstand": beleg.buchung.stand, "buchungsgrund": beleg.buchung.grund,
        "aktionen": [a.model_dump(mode="json") for a in beleg.aktionen],
        # Was gerade nicht geht, und warum — fuer den Menschen an der Maske.
        # Dazu, was beim Ausfuehren im Pruefkorb vermerkt wird (``hinweis`` an einer erlaubten Aktion).
        "aktionshinweis": "\n".join(
            f"{a.bezeichnung}: {a.hinweis if a.erlaubt else a.grund}"
            for a in beleg.aktionen if (a.hinweis if a.erlaubt else a.grund)
        ) or None,
    }
    # Kopfbausteine (Lieferung, Zahlung, Texte, Kontakt, Referenzen) flach: ``<baustein>__<feld>``.
    from app.core.belegvertrag import BAUSTEIN_FELDER, KOPFBAUSTEINE, TRENNER, kopfbausteine_flach

    # Jedes Feld der Bausteine der Belegart steht im Kopf (leer = None): der Feldvertrag der Maske haelt.
    kopf.update({f"{name}{TRENNER}{feld}": None for name in KOPFBAUSTEINE.get(belegart, ())
                 for feld, _label, _typ in BAUSTEIN_FELDER[name]})
    if BELEGARTEN[belegart].mit_preisen:
        from app.core.belegvertrag import UMRECHNUNG_FELDER

        kopf.update({f"umrechnung__{feld}": None for feld, _label, _typ in UMRECHNUNG_FELDER})
    kopf.update(kopfbausteine_flach(beleg.bausteine))
    # Je Aktion ein Feld, an dem der Knopf der Maske haengt (``enabledWhen``). Was der Beleg nicht anbietet, fehlt.
    for aktion in beleg.aktionen:
        kopf[zustandsfeld(aktion.key)] = aktion.erlaubt
    if beleg.summen is not None:
        kopf.update(waehrung=beleg.waehrung, netto=str(beleg.summen.netto), steuer=str(beleg.summen.steuer),
                    brutto=str(beleg.summen.brutto))
    if BELEGARTEN[belegart].mit_preisen:
        kopf["steuerhinweise"] = _steuerhinweise(db, tenant_id, beleg.beleg_id)
    return kopf


def _steuerpruefung(db: Session, tenant_id: str, beleg_id: str) -> list[dict[str, Any]]:
    from app.finance.steuerfindung.beleg import steuerpruefung
    from app.services.docflow_service import DocflowService

    svc = DocflowService(db, tenant_id, "lesen")
    return steuerpruefung(db, tenant_id, svc.fetch_header(beleg_id) or {}, svc.fetch_items(beleg_id))


def _steuerhinweise(db: Session, tenant_id: str, beleg_id: str) -> Optional[str]:
    from app.finance.steuerfindung.beleg import hinweistext

    return hinweistext(_steuerpruefung(db, tenant_id, beleg_id))


@router.get("/{belegart}/{beleg_id}/steuerpruefung", response_model=TypedObjectOut,
            summary="Steuerfindung je Position mit Abgleich gegen den gewaehlten Steuerschluessel")
def beleg_steuerpruefung(belegart: str, beleg_id: str, tenant_id: str = Depends(get_tenant_id),
                         db: Session = Depends(get_db), nutzer: Any = Depends(get_current_user)) -> dict[str, Any]:
    _lies(belegart, beleg_id, tenant_id, db, nutzer)  # Recht und Mandant wie beim Lesen des Belegs
    return {"items": _steuerpruefung(db, tenant_id, beleg_id)}


@router.get("/{belegart}/{beleg_id}/tabs/{reiter}", response_model=TypedObjectOut, summary="Reiter der Belegmaske")
def beleg_reiter(
    belegart: str,
    beleg_id: str,
    reiter: str,
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=50),
    q: str | None = Query(None),
    sort: str | None = Query(None),
    sort_dir: str | None = Query(None, pattern="^(asc|desc)$"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Positionen, Belegkette, Dokumente oder Verlauf als Seite — aus dem Belegvertrag, nicht aus Tabellen."""
    if reiter not in ("positionen", "kette", "dokumente", "historie"):
        raise HTTPException(status_code=404, detail="Reiter nicht bekannt")
    beleg = _lies(belegart, beleg_id, tenant_id, db, nutzer)
    zeilen = [z.model_dump(mode="json", exclude={"bausteine"}) for z in getattr(beleg, reiter)]
    if reiter == "kette":
        for z in zeilen:
            z["bezeichnung"] = BELEGARTEN[z["belegart"]].bezeichnung if z["belegart"] in BELEGARTEN else z["belegart"]
            z["richtung"] = "Vorgänger" if z["richtung"] == "vorgaenger" else "Nachfolger"
    return build_tab_page(tab_key=reiter, table_key=reiter, items=zeilen, page=page, limit=limit, q=q,
                          sort=sort, sort_dir=sort_dir)


@router.post("/{belegart}/{beleg_id}/actions/{aktion}", response_model=MaskActionResult,
             summary="Aktion der Belegmaske ausfuehren (Masken-CommandEndpoint)", dependencies=SCHREIBEN["BELEGE"])
async def beleg_aktion(
    belegart: str,
    beleg_id: str,
    aktion: str,
    request: Request,
    body: dict[str, Any] = Body(default_factory=dict),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> MaskActionResult:
    """Buchen, Stornieren, Freigeben, Folgebeleg erstellen, Freigabe anfragen und entscheiden.

    ``aktion`` ist der Schluessel aus ``aktionen`` des Belegvertrags. Der Trockenlauf nennt den Sperrgrund, ohne zu
    schreiben; ausgefuehrt wird das eine Fachkommando von DocFlow bzw. der Approval Engine.
    """
    if belegart not in BELEGARTEN:
        raise HTTPException(status_code=404, detail="Belegart nicht bekannt")
    verlange(nutzer, "lesen", belegart)
    if aktion == "drucken" and isinstance(nutzer, dict):
        # Der Druckvermerk nennt den Aussteller der Anmeldung - aus dem geprueften Token, nie aus dem Rumpf.
        nutzer = {**nutzer, "iss": (getattr(request.state, "token_claims", None) or {}).get("iss")}
    if aktion == "stornieren" and not str(body.get("grund") or "").strip() and body.get("_auditReason"):
        # Studio-Katalogaktion ``stornieren``: Ihre Pflichtbegruendung ist der Stornogrund.
        body = {**body, "grund": body["_auditReason"]}

    async def pruefe(pruef_db: Session, eingaben: dict[str, Any], entity_id: str, tid: str) -> list[dict[str, Any]]:
        return docflow_belegaktionen.pruefe(pruef_db, tid, belegart, entity_id, aktion, nutzer, eingaben)

    async def fuehre_aus(schreib_db: Session, eingaben: dict[str, Any], entity_id: str, tid: str) -> str:
        return docflow_belegaktionen.fuehre_aus(schreib_db, tid, belegart, entity_id, aktion, nutzer, eingaben)

    return await run_delegated_mask_action(
        db, action_key=aktion, entity_type=f"beleg_{belegart}", entity_id=beleg_id, tenant_id=tenant_id,
        body=body, check_fn=pruefe, delegate_fn=fuehre_aus, outbox_event_type="beleg.aktion.ausgefuehrt",
    )


@router.get("/{belegart}/{beleg_id}", response_model=Beleg, summary="Beleg in Vertragsform lesen")
def beleg_lesen(
    belegart: str,
    beleg_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    nutzer: Any = Depends(get_current_user),
) -> Beleg:
    """Kopf, Partner, Positionen, Summen, Buchungsstand, Belegkette, Historie und Aktionen.

    Ohne Preisrecht kommen weder Preisfelder noch Summen; Aktionen ohne Recht sind gesperrt.
    """
    if belegart not in BELEGARTEN:
        raise HTTPException(status_code=404, detail="Belegart nicht bekannt")
    # Vor dem ersten Datenbankzugriff: Wer die Belegart nicht lesen darf, erfaehrt auch nicht, ob es den Beleg gibt.
    verlange(nutzer, "lesen", belegart)
    leser = str(nutzer.get("sub") or "") if isinstance(nutzer, dict) else None
    beleg = lies_beleg(DocflowService(db, tenant_id), beleg_id, lambda recht, art: darf(nutzer, recht, art), leser)
    # Ein Beleg anderer Art unter dieser Adresse ist nicht dieser Beleg.
    if beleg is None or beleg.belegart != belegart:
        raise HTTPException(status_code=404, detail="Beleg nicht gefunden")
    return beleg
