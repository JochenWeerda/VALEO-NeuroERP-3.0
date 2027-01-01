"""Pflege der Lohnparameter: erfassen und durch eine zweite Person freigeben (Nutzerentscheidung 01.01.2027).

Zeilen werden nie geaendert: ein neuer Wert ist eine neue Zeile, die eine alte ueber ``ersetzt_id`` abloest. Die
Datenbank haelt Vier Augen (``freigegeben_von <> erfasst_von``), Unveraenderbarkeit nach Freigabe und die
Begruendung rueckwirkender Werte selbst fest; hier werden ihre Absagen in verstaendliche Meldungen uebersetzt.

Die Tabelle gilt fuer alle Mandanten. Erfassen und Freigeben sind darum Plattformrecht, wie die Freigabe eines
Mandantenantrags; lesen darf das Personalwesen.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.services.dienst_ankuendigungen import lohnparameter_ankuendigen

STATUS = ("enacted", "transitional", "draft", "unverified")
SZENARIEN = ("verbindlich", "entwurf")


NICHT_GEFUNDEN = "Lohnparameter nicht gefunden"


class PflegeAbgelehnt(ValueError):
    """Fachliche Absage (422) oder Konflikt (409) - ``konflikt`` unterscheidet."""

    def __init__(self, meldung: str, *, konflikt: bool = False) -> None:
        super().__init__(meldung)
        self.konflikt = konflikt


_LISTE = text("""
    SELECT p.id::text AS id, p.schluessel, p.block, p.wert, p.einheit, p.gueltig_ab, p.gueltig_bis,
           p.anwendbar_ab_periode, p.veroeffentlicht_am, p.status, p.szenario, p.quelle_fundstelle, p.quelle_url,
           p.rueckrechnung_grundlage, p.ersetzt_id::text AS ersetzt_id, p.erfasst_von, p.erfasst_am,
           p.freigegeben_von, p.freigegeben_am,
           CASE WHEN p.freigegeben_von IS NULL THEN 'offen'
                WHEN EXISTS (SELECT 1 FROM domain_hr.lohn_parameter n
                              WHERE n.ersetzt_id = p.id AND n.freigegeben_von IS NOT NULL) THEN 'abgeloest'
                ELSE 'gueltig' END AS stand
      FROM domain_hr.lohn_parameter p
     WHERE (CAST(:schluessel AS text) IS NULL OR p.schluessel = :schluessel)
       AND (CAST(:id AS text) IS NULL OR p.id::text = :id)
       AND (CAST(:stand AS text) IS NULL OR
            CASE WHEN p.freigegeben_von IS NULL THEN 'offen'
                 WHEN EXISTS (SELECT 1 FROM domain_hr.lohn_parameter n
                               WHERE n.ersetzt_id = p.id AND n.freigegeben_von IS NOT NULL) THEN 'abgeloest'
                 ELSE 'gueltig' END = :stand)
     ORDER BY p.schluessel, p.szenario, p.gueltig_ab DESC, p.erfasst_am DESC
     LIMIT :limit
""")


def liste(db: Session, *, schluessel: str | None = None, stand: str | None = None, limit: int = 500,
          zeile_id: str | None = None) -> list[dict[str, Any]]:
    zeilen = db.execute(_LISTE, {"schluessel": schluessel, "stand": stand, "limit": limit,
                                 "id": zeile_id}).mappings().all()
    return [dict(z) for z in zeilen]


def _art(db: Session, schluessel: str) -> tuple[str, str]:
    """Block und Einheit eines bekannten Schluessels; neue Schluessel kennt erst der Rechenkern (Code)."""
    # Abgeloeste Zeilen zaehlen nicht: eine Korrektur (z. B. der Einheit) entsteht oft in derselben Transaktion wie
    # ihre Vorgaengerin, gleiche Zeitstempel machten die Wahl sonst zufaellig (CI 01.01.2027: EUR/Jahr statt Satz).
    zeile = db.execute(text("""
        SELECT p.block, p.einheit FROM domain_hr.lohn_parameter p
         WHERE p.schluessel = :s
           AND NOT EXISTS (SELECT 1 FROM domain_hr.lohn_parameter n
                            WHERE n.ersetzt_id = p.id AND n.freigegeben_von IS NOT NULL)
         ORDER BY p.gueltig_ab DESC, p.erfasst_am DESC, p.id
         LIMIT 1
    """), {"s": schluessel}).first()
    if zeile is None:
        raise PflegeAbgelehnt(f"Unbekannter Lohnparameter {schluessel!r}: nur Werte, die die Lohnrechnung kennt")
    return str(zeile[0]), str(zeile[1])


def erfassen(db: Session, daten: dict[str, Any], erfasser: str) -> dict[str, Any]:
    """Neue, noch nicht freigegebene Zeile. Vorgabe der Anwendbarkeit: der Monat des Gueltigkeitsbeginns."""
    schluessel = str(daten["schluessel"]).strip()
    block, einheit = _art(db, schluessel)
    gueltig_ab: date = daten["gueltig_ab"]
    anwendbar = daten.get("anwendbar_ab_periode") or gueltig_ab.replace(day=1)
    ersetzt = daten.get("ersetzt_id")
    if ersetzt:
        vorgaenger = db.execute(text(
            "SELECT schluessel, szenario, freigegeben_von FROM domain_hr.lohn_parameter WHERE id = CAST(:i AS uuid)"
        ), {"i": str(ersetzt)}).first()
        if vorgaenger is None:
            raise PflegeAbgelehnt("Die abzuloesende Zeile gibt es nicht")
        if vorgaenger[0] != schluessel or vorgaenger[1] != daten["szenario"]:
            raise PflegeAbgelehnt("Abgeloest werden kann nur eine Zeile desselben Schluessels und Szenarios")
        if vorgaenger[2] is None:
            raise PflegeAbgelehnt("Eine noch nicht freigegebene Zeile wird nicht abgeloest, sondern nicht freigegeben")
    werte = {
        "schluessel": schluessel, "block": block, "wert": Decimal(str(daten["wert"])), "einheit": einheit,
        "gueltig_ab": gueltig_ab, "gueltig_bis": daten.get("gueltig_bis"), "anwendbar": anwendbar,
        "veroeffentlicht": daten.get("veroeffentlicht_am"), "grundlage": daten.get("rueckrechnung_grundlage"),
        "status": daten["status"], "szenario": daten["szenario"],
        "fundstelle": str(daten["quelle_fundstelle"]).strip(), "url": daten.get("quelle_url"),
        "abgerufen": daten.get("quelle_abgerufen_am"), "ersetzt": str(ersetzt) if ersetzt else None,
        "erfasser": erfasser,
    }
    try:
        with db.begin_nested():
            neu = db.execute(text("""
                INSERT INTO domain_hr.lohn_parameter
                    (schluessel, block, wert, einheit, gueltig_ab, gueltig_bis, anwendbar_ab_periode,
                     veroeffentlicht_am, rueckrechnung_grundlage, status, szenario, quelle_fundstelle, quelle_url,
                     quelle_abgerufen_am, ersetzt_id, erfasst_von)
                VALUES (:schluessel, :block, :wert, :einheit, :gueltig_ab, :gueltig_bis, :anwendbar,
                        :veroeffentlicht, :grundlage, :status, :szenario, :fundstelle, :url,
                        :abgerufen, CAST(:ersetzt AS uuid), :erfasser)
                RETURNING id::text
            """), werte).scalar_one()
    except IntegrityError as fehler:
        raise PflegeAbgelehnt(_meldung(fehler)) from None
    return _eine(db, neu)


def freigeben(db: Session, zeile_id: str, pruefer: str) -> dict[str, Any]:
    vorhanden = db.execute(text(
        "SELECT erfasst_von, freigegeben_von FROM domain_hr.lohn_parameter WHERE id = CAST(:i AS uuid)"
    ), {"i": zeile_id}).first()
    if vorhanden is None:
        raise PflegeAbgelehnt(NICHT_GEFUNDEN)
    if vorhanden[1] is not None:
        raise PflegeAbgelehnt("Die Zeile ist bereits freigegeben", konflikt=True)
    if vorhanden[0] == pruefer:
        raise PflegeAbgelehnt("Vier Augen: Wer einen Wert erfasst, gibt ihn nicht selbst frei", konflikt=True)
    try:
        with db.begin_nested():
            db.execute(text(
                "UPDATE domain_hr.lohn_parameter SET freigegeben_von = :p, freigegeben_am = now() "
                "WHERE id = CAST(:i AS uuid)"
            ), {"p": pruefer, "i": zeile_id})
            # Dieselbe Transaktion: kein freigegebener verbindlicher Wert ohne Ankuendigung an die Mandanten.
            lohnparameter_ankuendigen(db, zeile_id, pruefer)
    except (IntegrityError, DBAPIError) as fehler:
        raise PflegeAbgelehnt(_meldung(fehler), konflikt=True) from None
    return _eine(db, zeile_id)


def _eine(db: Session, zeile_id: str) -> dict[str, Any]:
    return liste(db, zeile_id=zeile_id, limit=1)[0]


_CHECKS = {
    "ck_lohn_parameter_vier_augen": "Vier Augen: Wer einen Wert erfasst, gibt ihn nicht selbst frei",
    "ck_lohn_parameter_entwurf": "Im Szenario entwurf hat jeder Wert den Status draft",
    "ck_lohn_parameter_rueckwirkung_begruendet": "Rueckwirkend anwendbar nur mit Rechtsgrundlage "
                                                 "(z. B. § 41c Abs. 1 EStG, korrigierte Beitragsnachweise)",
    "ck_lohn_parameter_anwendbar_monat": "Anwendbar ab ist ein Monatserster und nicht vor dem Gueltigkeitsbeginn",
}


def _meldung(fehler: Exception) -> str:
    text_ = str(getattr(fehler, "orig", fehler))
    for name, meldung in _CHECKS.items():
        if name in text_:
            return meldung
    return "Der Wert verletzt eine Regel der Parametertabelle: " + text_.splitlines()[0][:200]
