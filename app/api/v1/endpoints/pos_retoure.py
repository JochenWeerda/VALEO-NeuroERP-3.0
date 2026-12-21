"""POS: Abgleich offline kassierter Bons.

Der Bon wird ueber den Fiskalisierungsdienst signiert (§ 146a AO) - derselbe Dienst wie beim Barverkauf
(``app/services/pos_verkauf.py``). Rueckgabe und Storno laufen seit K3 ueber den Originalbon
(``app/services/pos_ruecknahme.py``); der fruehere Weg ``/pos/retoure`` nahm Artikel und Preise aus der Anfrage.

Bis zum 27.10.2026 antwortete ``/pos/checkout`` mit ``completed``, ohne irgendetwas zu speichern. Jetzt gilt: Mandant
aus dem Token; Erfolg nur, wenn signiert und gespeichert ist; sonst 422 (der Bon ist fachlich nicht buchbar und bleibt
in der Warteschlange sichtbar) oder 503 (spaeter erneut versuchen). Die Kennung der Offline-Transaktion macht den Weg
idempotent - ein wiederholter Abgleich signiert nicht doppelt.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.fiscalization.contracts import FinishTransactionCommand, FiscalLine, PaymentLine
from app.services.fiscalization.providers import FiscalProviderError
from app.services.fiscalization.service import (
    FiscalizationService,
    FiscalNotConfiguredError,
    FiscalTaxRateError,
)
from app.finance.steuerschluessel import Steuerklaerung, satz_des_schluessels

router = APIRouter()

CENT = Decimal("0.01")

#: Zahlarten der Kasse -> Zahlart der Fiskalisierung (wie ``payMap`` im Terminal).
ZAHLART = {"bar": "CASH", "ec": "NON_CASH", "paypal": "NON_CASH", "b2b": "INTERNAL", "gift_card": "INTERNAL"}



class KassenPosition(BaseModel):
    model_config = ConfigDict(extra="ignore")

    artikelnr: Optional[str] = None
    bezeichnung: str
    ean: Optional[str] = None
    preis: Decimal = Field(ge=0)
    menge: Decimal = Field(gt=0)
    rabatt_pct: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    vat_rate: Optional[Decimal] = None


class KassenZahlung(BaseModel):
    model_config = ConfigDict(extra="ignore")

    art: str
    betrag: Decimal


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    #: Kennung der Offline-Transaktion — zugleich Transaktionskennung der Signatur (Idempotenz).
    offline_id: str = Field(min_length=8, max_length=120)
    cart: List[KassenPosition] = Field(min_length=1)
    zahlungen: List[KassenZahlung] = Field(min_length=1)
    gesamt: Decimal = Field(gt=0)
    kassierer: Optional[str] = None
    timestamp: Optional[str] = None


class CheckoutResponse(BaseModel):
    bon_nr: str
    status: str
    offline_id: str
    gesamt: float
    signatur_zaehler: Optional[int] = None
    simuliert: bool = False


def _steuersatz_aus_stamm(db: Session, tenant_id: str, artikelnr: Optional[str]) -> Decimal:
    """Steuersatz eines Artikels aus seinem Verkaufs-Steuerschluessel (``satz_des_schluessels``) — nie angenommen."""
    if not artikelnr:
        raise HTTPException(422, "Position ohne Artikelnummer und ohne Steuersatz: nicht signierbar.")
    row = db.execute(
        text("SELECT steuerschluessel_verkauf FROM domain_inventory.articles "
             "WHERE tenant_id = :tid AND article_number = :nr LIMIT 1"),
        {"tid": tenant_id, "nr": artikelnr},
    ).first()
    if row is None:
        raise HTTPException(422, f"Artikel {artikelnr} ist nicht bekannt.")
    try:
        return satz_des_schluessels(db, tenant_id, row[0] or "", "verkauf")
    except Steuerklaerung as grund:
        raise HTTPException(422, f"Artikel {artikelnr}: {grund}") from grund


def _zahlart(art: str) -> str:
    methode = ZAHLART.get((art or "").strip().lower())
    if methode is None:
        raise HTTPException(422, f"Zahlart {art!r} ist unbekannt.")
    return methode


def _gleich(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) < CENT


def _kasse(service: FiscalizationService) -> dict[str, Any]:
    try:
        return service.require_config("cash_register_id", "client_id")
    except FiscalNotConfiguredError as exc:
        # 503 statt 409: Die Offline-Warteschlange behaelt den Bon und versucht es spaeter erneut.
        raise HTTPException(503, str(exc)) from exc


def _signiere(service: FiscalizationService, command: FinishTransactionCommand):
    """Start und Abschluss ueber den Fiskalisierungsdienst; beide sind ueber die Transaktionskennung idempotent.

    Eine Wiederholung muss denselben Vorgang meinen: Der Dienst gaebe sonst den frueher signierten Stand zurueck,
    waehrend der Aufrufer andere Positionen bucht.
    """
    brutto = sum((line.gross_amount for line in command.lines), Decimal("0"))
    frueher = service.stored_transaction(command.transaction_id)
    if frueher is not None and frueher["gross_total"] is not None             and not _gleich(Decimal(str(frueher["gross_total"])), brutto):
        raise HTTPException(409, "Diese Vorgangskennung wurde bereits mit anderen Betraegen signiert.")
    try:
        service.start(command)
        ergebnis = service.finish(command)
    except FiscalTaxRateError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (FiscalProviderError, RuntimeError, ValueError) as exc:
        raise HTTPException(503, f"Signatur nicht moeglich: {exc}") from exc
    if ergebnis.state != "FINISHED":
        raise HTTPException(503, f"Signatur nicht abgeschlossen (Status {ergebnis.state}).")
    return ergebnis


@router.post("/checkout", summary="Offline kassierten Bon nachtraeglich signieren",
             response_model=CheckoutResponse, dependencies=SCHREIBEN["VERKAUF"])
async def pos_checkout(
    data: CheckoutRequest,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Abgleich der Offline-Warteschlange: derselbe signierte Kassenbeleg wie beim Online-Verkauf."""
    service = FiscalizationService(db, tenant_id)
    kasse = _kasse(service)
    zeilen: list[FiscalLine] = []
    summe = Decimal("0")
    for pos in data.cart:
        # Den Satz vom Terminal prueft der Fiskalisierungsdienst gegen die Steuerschluessel des Mandanten.
        satz = pos.vat_rate if pos.vat_rate is not None else _steuersatz_aus_stamm(db, tenant_id, pos.artikelnr)
        brutto = (pos.preis * (Decimal("1") - pos.rabatt_pct / Decimal("100")) * pos.menge).quantize(CENT)
        summe += brutto
        zeilen.append(FiscalLine(text=pos.bezeichnung, quantity=pos.menge, gross_amount=brutto, vat_rate=satz))
    if not _gleich(summe, data.gesamt):
        raise HTTPException(422, f"Summe der Positionen {summe:.2f} weicht vom Gesamtbetrag {data.gesamt:.2f} ab.")
    zahlungen = [PaymentLine(method=_zahlart(z.art), amount=z.betrag) for z in data.zahlungen]
    if not _gleich(sum((z.amount for z in zahlungen), Decimal("0")), summe):
        raise HTTPException(422, "Die Zahlungen decken den Gesamtbetrag nicht genau.")
    signiert = _signiere(service, FinishTransactionCommand(
        terminal_id=(kasse.get("settings") or {}).get("terminal_id") or kasse["client_id"],
        cash_register_id=kasse["cash_register_id"],
        client_id=kasse["client_id"],
        transaction_id=data.offline_id,
        transaction_type="RECEIPT",
        lines=zeilen,
        payments=zahlungen,
    ))
    return CheckoutResponse(
        bon_nr=f"BON-{signiert.signature_counter}",
        status="completed",
        offline_id=data.offline_id,
        gesamt=float(summe),
        signatur_zaehler=signiert.signature_counter,
        simuliert=signiert.simulated,
    )
