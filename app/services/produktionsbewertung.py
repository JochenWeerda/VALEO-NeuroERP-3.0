"""PM-14: Bewertete Produktion - Rohstoffe zum gleitenden Durchschnitt, Erzeugnis zum Rohstoffwert.

Freigabe: Jede abgebuchte Komponente erhaelt ihren Wert zum gleitenden Durchschnitt (``wert_eur`` im Snapshot).
Ein Abgang aendert den Durchschnitt nicht; bewertet wird nach der Abbuchung zum Freigabetag.
Fertigmeldung: Das Erzeugnis geht mit dem Einstandspreis Rohstoffwert / Menge zu (damit fuehrt sein Durchschnitt den
Herstellwert), und ein Buchungsentwurf "Bestand Erzeugnis an Bestand Rohstoff" je Komponente entsteht. Gebucht wird
ueber den Freigabeweg des Hauptbuchs (APPROVAL-001).

Fail-closed: Fehlt fuer eine Komponente der Durchschnitt oder fuer einen Artikel das Bestandskonto, entsteht kein
Entwurf und kein Einstandspreis - kein Nullwert, keine Teilbuchung. Der Abschluss bleibt moeglich und meldet die
fehlende Bewertung wie bisher.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError
from app.services.bestandsbewertung import BuchungNichtMoeglich, BewertungNichtBestimmbar, _lagerkonten, bewerte

CENT = Decimal("0.01")


def bewerte_verbrauch(db: Session, tenant_id: str, snapshot: list[dict], artikel_je_futter: dict[str, str],
                      stichtag: date) -> list[dict]:
    """Snapshot mit ``artikel_id`` und ``wert_eur`` je Komponente; ``wert_eur`` None, wenn nicht bewertbar."""
    bewertet = []
    for zeile in snapshot:
        neu = dict(zeile)
        artikel = artikel_je_futter.get(str(zeile.get("einzelfutter_id")))
        menge = abs(Decimal(str(zeile.get("menge_t") or 0)))
        wert: Optional[Decimal] = None
        if artikel and menge > 0:
            try:
                wert = bewerte(db, tenant_id, artikel, menge, "t", stichtag)
            except BewertungNichtBestimmbar:
                wert = None
        neu["artikel_id"] = artikel
        neu["wert_eur"] = float(wert) if wert is not None else None
        bewertet.append(neu)
    return bewertet


def herstellwert(snapshot: list[dict] | None) -> Optional[Decimal]:
    """Summe der Rohstoffwerte - None, wenn eine Komponente nicht bewertet ist (kein Teilwert)."""
    if not snapshot:
        return None
    werte = [zeile.get("wert_eur") for zeile in snapshot if Decimal(str(zeile.get("menge_t") or 0)) != 0]
    if not werte or any(w is None for w in werte):
        return None
    return sum((Decimal(str(w)) for w in werte), Decimal("0")).quantize(CENT)


def einstandspreis_je_t(snapshot: list[dict] | None, menge_t) -> Optional[Decimal]:
    wert = herstellwert(snapshot)
    menge = Decimal(str(menge_t or 0))
    if wert is None or wert <= 0 or menge <= 0:
        return None
    return (wert / menge).quantize(Decimal("0.0001"))


def entwerfe_produktionsbuchung(db: Session, tenant_id: str, referenz: str, beschreibung: str, datum: date,
                                erzeugnis_artikel_id: str, snapshot: list[dict]) -> str:
    """Buchungsentwurf Bestand Erzeugnis (Soll) an Bestand je Rohstoff (Haben); Summe = Herstellwert."""
    from app.services.finance_transaction_service import FinanceTransactionService

    wert = herstellwert(snapshot)
    if wert is None:
        raise BuchungNichtMoeglich("Nicht jede Komponente ist zum gleitenden Durchschnitt bewertet.")
    if wert <= 0:
        raise BuchungNichtMoeglich("Keine Wertaenderung.")
    buchung = FinanceTransactionService(db, tenant_id, commit_on_success=False)

    def bestandskonto(artikel_id: str) -> str:
        konten = _lagerkonten(db, tenant_id, artikel_id)
        if not konten or not konten.get("bestandskonto"):
            raise BuchungNichtMoeglich(f"Artikel {artikel_id}: keine Lagerkonten-Zuordnung fuer die Warengruppe.")
        try:
            return buchung.account_id_for_number(str(konten["bestandskonto"]))
        except ValidationFailedError as fehler:
            raise BuchungNichtMoeglich(f"Bestandskonto {konten['bestandskonto']}: {fehler}") from fehler

    text_ = beschreibung[:150]
    zeilen = [{"account_id": bestandskonto(erzeugnis_artikel_id), "debit_amount": wert,
               "credit_amount": Decimal("0"), "description": text_}]
    for zeile in snapshot:
        betrag = Decimal(str(zeile.get("wert_eur") or 0)).quantize(CENT)
        if betrag == 0:
            continue
        zeilen.append({"account_id": bestandskonto(str(zeile["artikel_id"])), "debit_amount": Decimal("0"),
                       "credit_amount": betrag, "description": f"{text_} {str(zeile.get('name') or '')[:40]}"})
    try:
        eintrag = buchung.create(entry_number=referenz, description=beschreibung[:200], entry_date=datum,
                                 reference=referenz, source="produktionsbewertung", lines=zeilen)
    except ValidationFailedError as fehler:
        raise BuchungNichtMoeglich(str(fehler)) from fehler
    return str(eintrag.id)
