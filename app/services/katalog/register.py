"""Datenquellen- und Lizenzregister mit Freischaltung je Mandant (ADR artikelvarianten-katalogquellen-20261215, 17).

Die Rechtelage einer Quelle ist global (``katalog_quellen``); freigeschaltet wird je Mandant. Freischalten darf nur
die Plattformverwaltung, und nur wenn die Quelle kommerziell nutzbar und speicherbar ist - bei einer Mandantenquelle
(Hersteller-, Lieferantenliste) erst mit bestaetigtem Nutzungsrecht. Der Trigger
``tr_katalog_freigabe_pruefen`` erzwingt dasselbe in der Datenbank; dieser Dienst meldet es vorher verstaendlich.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError

_SPALTEN = ("q.schluessel, q.schluessel AS id, q.bezeichnung, q.anbieter, q.zugriffsart, q.fundstelle, q.lizenz, "
            "q.lizenz_fundstelle, "
            "q.kommerziell, q.speicherung, q.weitergabe, q.quellenangabe, q.mandantenquelle, q.rechtsklaerung, "
            "q.geprueft_am")


_SQL_QUELLEN = (
        "SELECT " + _SPALTEN + ", coalesce(f.aktiv, false) AS freigeschaltet, f.freigegeben_von, f.freigegeben_am, "
        "f.nutzungsrecht_bestaetigt, "
        "(q.mandantenquelle OR (q.kommerziell = 'ja' AND q.speicherung = 'ja')) AS freischaltbar "
        "FROM domain_shared.katalog_quellen q "
        "LEFT JOIN domain_shared.katalog_quellen_freigaben f ON f.quelle = q.schluessel AND f.tenant_id = :t "
        "ORDER BY q.schluessel")
_SQL_QUELLE = "SELECT " + _SPALTEN + " FROM domain_shared.katalog_quellen q WHERE q.schluessel = :s"


def quellen(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    """Alle Quellen mit Rechtelage und Freischaltung des Mandanten."""
    return [dict(z) for z in db.execute(text(_SQL_QUELLEN), {"t": tenant_id}).mappings()]


def quelle(db: Session, schluessel: str) -> dict[str, Any]:
    zeile = db.execute(text(_SQL_QUELLE),
                       {"s": schluessel}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Katalogquelle", schluessel)
    return dict(zeile)


def freischalten(db: Session, tenant_id: str, schluessel: str, akteur: str, nutzungsrecht_bestaetigt: bool = False,
                 bemerkung: Optional[str] = None) -> dict[str, Any]:
    q = quelle(db, schluessel)
    if q["mandantenquelle"]:
        if not nutzungsrecht_bestaetigt:
            raise ValidationFailedError(
                f"{q['bezeichnung']}: Das Nutzungsrecht aus der Lieferbeziehung muss bestaetigt werden.")
    elif q["kommerziell"] != "ja" or q["speicherung"] != "ja":
        raise ValidationFailedError(
            f"{q['bezeichnung']}: Rechte nicht geklaert (kommerzielle Nutzung {q['kommerziell']}, "
            f"Speicherung {q['speicherung']}). {q['rechtsklaerung'] or ''}".strip())
    db.execute(text(
        "INSERT INTO domain_shared.katalog_quellen_freigaben "
        "(tenant_id, quelle, aktiv, nutzungsrecht_bestaetigt, bemerkung, freigegeben_von) "
        "VALUES (:t, :q, true, :n, :b, :a) "
        "ON CONFLICT ON CONSTRAINT pk_katalog_quellen_freigaben DO UPDATE SET aktiv = true, "
        "nutzungsrecht_bestaetigt = EXCLUDED.nutzungsrecht_bestaetigt, bemerkung = EXCLUDED.bemerkung, "
        "freigegeben_von = EXCLUDED.freigegeben_von, freigegeben_am = now()"),
        {"t": tenant_id, "q": schluessel, "n": nutzungsrecht_bestaetigt, "b": bemerkung, "a": akteur})
    return next(z for z in quellen(db, tenant_id) if z["schluessel"] == schluessel)


def sperren(db: Session, tenant_id: str, schluessel: str, akteur: str) -> dict[str, Any]:
    quelle(db, schluessel)
    geaendert = db.execute(text(
        "UPDATE domain_shared.katalog_quellen_freigaben SET aktiv = false, freigegeben_von = :a, "
        "freigegeben_am = now() WHERE tenant_id = :t AND quelle = :q AND aktiv"),
        {"t": tenant_id, "q": schluessel, "a": akteur}).rowcount
    if not geaendert:
        raise ValidationFailedError(f"Katalogquelle {schluessel} ist nicht freigeschaltet.")
    return next(z for z in quellen(db, tenant_id) if z["schluessel"] == schluessel)


def ist_freigeschaltet(db: Session, tenant_id: str, schluessel: str) -> bool:
    return bool(db.execute(text(
        "SELECT 1 FROM domain_shared.katalog_quellen_freigaben WHERE tenant_id = :t AND quelle = :q AND aktiv"),
        {"t": tenant_id, "q": schluessel}).first())
