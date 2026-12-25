"""Status von Tourstopp und Tour (Abnahme LO-04, 25.12.2026).

Der Stoppstatus war freier Text (``TourStopPatch.status``); ABGELIEFERT (Zustellnachweis, Mobil-Sync) und GELIEFERT
(Kettenspec) standen nebeneinander, und nichts setzte eine Tour auf UNTERWEGS oder ABGESCHLOSSEN - die Kennzahlen der
Tourenplanung blieben leer. Hier stehen Wertebereich und Uebergaenge eines Stopps und die Regel, nach der die Tour
ihren Status aus den Stopps nachzieht.
"""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

GEPLANT, ANGEFAHREN, ABGELIEFERT, PROBLEM, STORNIERT = "GEPLANT", "ANGEFAHREN", "ABGELIEFERT", "PROBLEM", "STORNIERT"
UNTERWEGS, ABGESCHLOSSEN = "UNTERWEGS", "ABGESCHLOSSEN"

#: Gleichbedeutende Altwerte: GELIEFERT schrieb das Kettenspec, ABGELIEFERT schreiben POD und Mobil-Sync.
_GLEICHBEDEUTEND = {"GELIEFERT": ABGELIEFERT}

#: Erlaubte Wechsel per PATCH. STORNIERT nur ueber den Storno-Weg; ABGELIEFERT und STORNIERT sind Endzustaende.
STOPP_UEBERGAENGE: dict[str, frozenset[str]] = {
    GEPLANT: frozenset({ANGEFAHREN, ABGELIEFERT, PROBLEM}),
    ANGEFAHREN: frozenset({GEPLANT, ABGELIEFERT, PROBLEM}),
    PROBLEM: frozenset({GEPLANT, ANGEFAHREN, ABGELIEFERT}),
    ABGELIEFERT: frozenset(),
    STORNIERT: frozenset(),
}
#: Stopps, die als geliefert gelten (auch Altwerte im Bestand).
GELIEFERT_WERTE = (ABGELIEFERT, "GELIEFERT")


class StoppStatusUngueltig(ValueError):
    """Wert ausserhalb des Wertebereichs (422)."""


class StoppWechselVerboten(ValueError):
    """Wechsel vom aktuellen Status nicht erlaubt (409)."""


def normiere(status: str | None) -> str:
    wert = (status or "").strip().upper()
    return _GLEICHBEDEUTEND.get(wert, wert)


def pruefe_stoppwechsel(alt: str | None, neu: str) -> str:
    """Normierter Zielstatus; wirft bei unbekanntem Wert oder verbotenem Wechsel."""
    ziel = normiere(neu)
    if ziel not in STOPP_UEBERGAENGE or ziel == STORNIERT:
        erlaubt = ", ".join(sorted(set(STOPP_UEBERGAENGE) - {STORNIERT}))
        raise StoppStatusUngueltig(f"Stoppstatus {neu!r} unbekannt (erlaubt: {erlaubt}; Storno ueber /cancel)")
    aktuell = normiere(alt) or GEPLANT
    if ziel == aktuell:
        return ziel
    if ziel not in STOPP_UEBERGAENGE.get(aktuell, frozenset()):
        raise StoppWechselVerboten(f"Stopp im Status {aktuell} kann nicht auf {ziel} wechseln")
    return ziel


def stoppstatus_fuer_patch(db: Session, tour_id: str, stop_id: str, tenant_id: str, neu: str) -> str:
    """Zielstatus fuer PATCH eines Stopps (Zeile gesperrt): 404 fehlt, 422 unbekannter Wert, 409 verbotener Wechsel."""
    vorher = db.execute(
        text("SELECT status FROM domain_logistics.tour_stops WHERE id = :s AND tour_id = :t AND tenant_id = :m FOR UPDATE"),
        {"s": stop_id, "t": tour_id, "m": tenant_id},
    ).first()
    if vorher is None:
        raise HTTPException(status_code=404, detail=f"Stopp {stop_id} nicht gefunden")
    try:
        return pruefe_stoppwechsel(vorher[0], neu)
    except StoppStatusUngueltig as fehler:
        raise HTTPException(status_code=422, detail=str(fehler)) from fehler
    except StoppWechselVerboten as fehler:
        raise HTTPException(status_code=409, detail=str(fehler)) from fehler


def tourstatus_aus_stopps(tourstatus: str | None, stoppstatus: list[str]) -> str | None:
    """Neuer Tourstatus nach den Stopps, ``None`` = unveraendert.

    Nur eine laufende Tour (GEPLANT, UNTERWEGS) zieht nach; STORNIERT und ABGESCHLOSSEN bleiben. Stornierte Stopps
    zaehlen nicht. Alle uebrigen geliefert -> ABGESCHLOSSEN; einer angefahren, geliefert oder mit Problem -> UNTERWEGS.
    """
    aktuell = normiere(tourstatus) or GEPLANT
    if aktuell not in (GEPLANT, UNTERWEGS):
        return None
    offen = [normiere(s) for s in stoppstatus if normiere(s) != STORNIERT]
    if not offen:
        return None
    if all(s == ABGELIEFERT for s in offen):
        ziel = ABGESCHLOSSEN
    elif any(s != GEPLANT for s in offen):
        ziel = UNTERWEGS
    else:
        ziel = GEPLANT
    return ziel if ziel != aktuell else None


def tourstatus_nachziehen(db: Session, tour_id: str, tenant_id: str) -> str | None:
    """Tourstatus nach den Stopps setzen (ohne Commit); liefert den neuen Status oder ``None``."""
    tour = db.execute(
        text("SELECT status FROM domain_logistics.tours WHERE id = :t AND tenant_id = :m FOR UPDATE"),
        {"t": tour_id, "m": tenant_id},
    ).first()
    if tour is None:
        return None
    stopps = db.execute(
        text("SELECT status FROM domain_logistics.tour_stops WHERE tour_id = :t AND tenant_id = :m"),
        {"t": tour_id, "m": tenant_id},
    ).scalars().all()
    neu = tourstatus_aus_stopps(tour[0], list(stopps))
    if neu:
        db.execute(
            text("UPDATE domain_logistics.tours SET status = :s WHERE id = :t AND tenant_id = :m"),
            {"s": neu, "t": tour_id, "m": tenant_id},
        )
    return neu
