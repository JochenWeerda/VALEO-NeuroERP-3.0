"""Genossenschaft - Schritte des Ergebnisverwendungslaufs als Maskenaktionen (M3, ADR-087, Schnitt 8).

Die Studio-Maske ``genossenschaft/ergebnisverwendung`` ruft hier jeden Schritt als Fachaktion auf. Der Weg delegiert an
denselben Schritt wie ``POST /genossenschaft/ergebnisverwendung/{jahr}/aktionen/{aktion}`` und haengt die Rahmenregeln
der Maskenaktionen an (``run_delegated_mask_action``): Ein Trockenlauf prueft nur Lauf, Zustand und Angaben und schreibt
nichts; die Ausfuehrung schreibt Audit und Ereignis in derselben Einheit, eine Wiederholung mit demselben Schluessel
liefert das fruehere Ergebnis. Ohne diesen Weg haette die Vorschau der Maske (``_mode: dryRun``) den Schritt echt
ausgefuehrt.

Die Eingabedialoge der Maske senden Zahlen als Zahl und die Deckung flach (``deckung_vortrag`` ...); beides wird hier
in die Form des Laufwegs gebracht. Spartensaetze der Rückvergütung sind eine Tabelle und gehen (noch) nicht ueber den
Dialog - ohne Sparten beschlossen, wird die Buchung nachgewiesen (ADR-087, Schnitt 5).
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.genossenschaft_ergebnisverwendung import AKTIONEN, AktionIn, _schritt
from app.auth.finance_roles import finance_admin
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError
from app.core.tenant import get_tenant_id
from app.services import genossenschaft_ergebnisverwendung_service as dienst
from app.services.mask_action_runtime_service import MaskActionResult, run_delegated_mask_action

router = APIRouter(prefix="/genossenschaft/ergebnisverwendung", tags=["mask-actions"])

#: Schritte, deren Dialog ein Datum verlangt (Beschluss-, Versammlungs- bzw. Auszahlungstag).
MIT_DATUM = frozenset({"rueckverguetung_beschliessen", "feststellen", "beschliessen", "verlustdeckung_beschliessen",
                       "auszahlen"})
_DECKUNG = ("vortrag", "andere_ruecklagen", "gesetzliche_ruecklage", "kapitalruecklage", "geschaeftsguthaben")
_ZAHLEN = ("rueckverguetung", "dividendensatz", "dividendenbasis", "weitere_gesetzliche", "weitere_andere")


def angaben(aktion: str, payload: dict[str, Any]) -> AktionIn:
    """Die Dialogwerte in der Form des Laufwegs; unbekannte Felder lehnt der Lauf selbst nicht ab, hier schon."""
    werte = dict(payload)
    deckung = {feld: werte.pop(f"deckung_{feld}") for feld in _DECKUNG if f"deckung_{feld}" in werte}
    for feld in (*_ZAHLEN, *deckung):
        quelle = deckung if feld in deckung else werte
        if isinstance(quelle.get(feld), (int, float)) and not isinstance(quelle.get(feld), bool):
            quelle[feld] = str(quelle[feld])
    if deckung:
        werte["deckung"] = {k: v for k, v in deckung.items() if v not in (None, "")}
    unbekannt = set(werte) - set(AktionIn.model_fields)
    if unbekannt:
        raise ValueError(f"Unbekannte Angaben: {', '.join(sorted(unbekannt))}")
    body = AktionIn(**werte)
    if aktion in MIT_DATUM and body.datum is None:
        raise ValueError("Datum fehlt.")
    if aktion == "verlustdeckung_beschliessen" and not (body.deckung and body.deckung.model_dump(exclude_none=True)):
        raise ValueError("Mindestens eine Deckungsart angeben.")
    if aktion == "rueckverguetung_nachweisen" and not body.journal_entry_id:
        raise ValueError("Beleg der Rückvergütungsbuchung fehlt.")
    return body


def _jahr(entity_id: str) -> int:
    if not entity_id.isdigit() or len(entity_id) != 4:
        raise ValueError("Das Geschaeftsjahr ist vierstellig anzugeben.")
    return int(entity_id)


def _blockiert(meldung: str) -> list[dict]:
    return [{"field": "_entity", "message": meldung, "severity": "blocking"}]


async def _maskenschritt(aktion: str, entity_id: str, body: dict[str, Any], request: Request, db: Session,
                         tenant_id: str) -> MaskActionResult:
    akteur = gepruefter_akteur_aus_request(request)

    def pruefen(session: Session, payload: dict, eid: str, tid: str) -> list[dict]:
        try:
            jahr = _jahr(eid)
            angaben(aktion, payload)
        except (ValueError, ValidationError) as exc:
            return _blockiert(str(exc))
        try:
            lauf = dienst.lies(session, tid, jahr)
        except EntityNotFoundError:
            return _blockiert(f"Fuer {jahr} besteht kein Ergebnisverwendungslauf.")
        erlaubt = dienst.SCHRITT_ZUSTAENDE[aktion]
        if lauf["status"] not in erlaubt:
            return _blockiert(f"Der Lauf {jahr} steht auf {lauf['status']}; dieser Schritt geht nur aus "
                              f"{', '.join(erlaubt)}.")
        return []

    def ausfuehren(session: Session, payload: dict, eid: str, tid: str) -> str:
        lauf = _schritt(session, tid, _jahr(eid), aktion, angaben(aktion, payload), akteur)
        return f"Ergebnisverwendung {lauf['geschaeftsjahr']}: {lauf['status']}."

    return await run_delegated_mask_action(
        db, action_key=aktion, entity_type="geno_ergebnisverwendung", entity_id=entity_id, tenant_id=tenant_id,
        body=body, check_fn=pruefen, delegate_fn=ausfuehren, outbox_event_type=f"genossenschaft.ergebnisverwendung.{aktion}",
        performed_by=akteur)


def _route(aktion: str) -> None:
    async def schritt(entity_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict),
                      db: Session = Depends(get_db), tenant_id: str = Depends(get_tenant_id)) -> MaskActionResult:
        return await _maskenschritt(aktion, entity_id, body, request, db, tenant_id)

    schritt.__name__ = f"maskenschritt_{aktion}"
    router.add_api_route(f"/{{entity_id}}/actions/{aktion}", schritt, methods=["POST"], response_model=MaskActionResult,
                         summary=f"Ergebnisverwendung: {aktion.replace('_', ' ')} (Maskenaktion)",
                         dependencies=[Depends(finance_admin)])


for _aktion in AKTIONEN:
    _route(_aktion)


@router.post("/actions/anlegen", response_model=MaskActionResult,
             summary="Ergebnisverwendung: Lauf anlegen (Maskenaktion)", dependencies=[Depends(finance_admin)])
async def maskenschritt_anlegen(request: Request, body: dict[str, Any] = Body(default_factory=dict),
                                db: Session = Depends(get_db),
                                tenant_id: str = Depends(get_tenant_id)) -> MaskActionResult:
    """Das Geschaeftsjahr steht im Rumpf (``geschaeftsjahr``); es ist zugleich die Kennung des neuen Laufs."""
    akteur = gepruefter_akteur_aus_request(request)
    jahr_angabe = body.get("geschaeftsjahr")
    entity_id = str(jahr_angabe) if isinstance(jahr_angabe, (int, str)) and not isinstance(jahr_angabe, bool) else ""

    def pruefen(session: Session, payload: dict, eid: str, tid: str) -> list[dict]:
        if set(payload) - {"geschaeftsjahr"}:
            return _blockiert(f"Unbekannte Angaben: {', '.join(sorted(set(payload) - {'geschaeftsjahr'}))}")
        try:
            jahr = _jahr(eid)
        except ValueError as exc:
            return _blockiert(str(exc))
        try:
            dienst.lies(session, tid, jahr)
        except EntityNotFoundError:
            return []
        return _blockiert(f"Fuer {jahr} besteht bereits ein Ergebnisverwendungslauf.")

    def ausfuehren(session: Session, payload: dict, eid: str, tid: str) -> str:
        lauf = dienst.lege_an(session, tid, _jahr(eid), akteur=akteur)
        return f"Ergebnisverwendung {lauf['geschaeftsjahr']} angelegt."

    return await run_delegated_mask_action(
        db, action_key="anlegen", entity_type="geno_ergebnisverwendung", entity_id=entity_id, tenant_id=tenant_id,
        body=body, check_fn=pruefen, delegate_fn=ausfuehren, outbox_event_type="genossenschaft.ergebnisverwendung.angelegt",
        performed_by=akteur)
