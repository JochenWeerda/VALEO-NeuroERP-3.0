"""Lohnparameter aus ``domain_hr.lohn_parameter`` fuer einen Abrechnungsmonat (Nutzerentscheidung 01.01.2027).

Zwei Stichtage: der fachliche Monat (welche Gueltigkeit) und der Stand des Abrechnungslaufs (welche Zeilen waren
da schon anwendbar). Je Schluessel gilt die freigegebene Zeile, deren Gueltigkeit den Monatsersten einschliesst,
die zum Stand anwendbar ist und zu diesem Stand nicht ersetzt war. So bleibt die im Januar versandte Abrechnung
mit Stand Januar nachrechenbar, waehrend die Rueckrechnung im Mai den nachgetragenen Tarif nimmt. Fehlt
ein Pflichtwert oder gelten zwei Zeilen zugleich, haelt die Vorschau an - sie raet nie. Im Szenario ``entwurf``
ueberdecken freigegebene Entwurfszeilen die verbindlichen desselben Schluessels.
"""
from __future__ import annotations

import hashlib
from dataclasses import fields
from datetime import date
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.lohn_service import (
    STATUS_ENTWURF,
    STATUS_UEBERGANG,
    STATUS_UNGEPRUEFT,
    STATUS_VERKUENDET,
    SZENARIO_ENTWURF,
    SZENARIO_VERBINDLICH,
    PayrollParameterSet,
)

BLOCK_ATTRIBUT = {"sozialversicherung": "sv_status", "lohnsteuer": "steuer_status",
                  "beitragssaetze": "beitragssaetze_status"}
# Je Block zaehlt die schwaechste Herkunft seiner Werte.
_RANG = {STATUS_VERKUENDET: 0, STATUS_UEBERGANG: 1, STATUS_UNGEPRUEFT: 2, STATUS_ENTWURF: 3}
_OPTIONAL = {"bbg_knappschaft_month", "bezugsgroesse_month", "jaeg_year", "jaeg_6_7_year", "jaeg_6_8_year"}
_WERTFELDER = [f.name for f in fields(PayrollParameterSet) if f.type in ("Decimal", "Decimal | None")]

_SQL = text("""
    SELECT p.id::text, p.schluessel, p.block, p.wert, p.status, p.szenario, p.quelle_fundstelle,
           p.anwendbar_ab_periode, p.rueckrechnung_grundlage
      FROM domain_hr.lohn_parameter p
     WHERE p.freigegeben_von IS NOT NULL
       AND p.szenario = ANY(:szenarien)
       AND p.gueltig_ab <= :stichtag AND (p.gueltig_bis IS NULL OR p.gueltig_bis >= :stichtag)
       AND p.anwendbar_ab_periode <= :stand
       AND NOT EXISTS (SELECT 1 FROM domain_hr.lohn_parameter n
                        WHERE n.ersetzt_id = p.id AND n.freigegeben_von IS NOT NULL
                          AND n.anwendbar_ab_periode <= :stand)
""")


def abrechnungsmonat(wert: str) -> date:
    """``YYYY-MM`` als Monatserster; anderes ist ein Eingabefehler."""
    try:
        jahr, monat = wert.split("-")
        if len(jahr) != 4 or len(monat) != 2:
            raise ValueError
        return date(int(jahr), int(monat), 1)
    except ValueError as exc:
        raise ValueError(f"Abrechnungsmonat muss YYYY-MM sein, nicht {wert!r}") from exc


def lade_parametersatz(
    db: Session, monat: date, szenario: str = SZENARIO_VERBINDLICH, *, stand: date | None = None,
) -> PayrollParameterSet:
    """``stand``: Abrechnungslauf, dessen Kenntnisstand gilt; ohne Angabe der Monat selbst (regulaerer Lauf)."""
    if szenario not in (SZENARIO_VERBINDLICH, SZENARIO_ENTWURF):
        raise ValueError(f"Unbekanntes Szenario {szenario}")
    stichtag = monat.replace(day=1)
    stand = (stand or stichtag).replace(day=1)
    if stand < stichtag:
        raise ValueError(f"Stand {stand:%Y-%m} liegt vor dem Abrechnungsmonat {stichtag:%Y-%m}")
    szenarien = [SZENARIO_VERBINDLICH, SZENARIO_ENTWURF] if szenario == SZENARIO_ENTWURF else [SZENARIO_VERBINDLICH]
    zeilen = db.execute(_SQL, {"szenarien": szenarien, "stichtag": stichtag, "stand": stand}).fetchall()
    if szenario == SZENARIO_ENTWURF and not any(z.szenario == SZENARIO_ENTWURF for z in zeilen):
        raise ValueError(f"Keine Entwurfs-Payroll-Parameter fuer {stichtag:%Y-%m}")

    gewaehlt: dict[str, object] = {}
    for schluessel in {z.schluessel for z in zeilen}:
        kandidaten = [z for z in zeilen if z.schluessel == schluessel]
        entwurf = [z for z in kandidaten if z.szenario == SZENARIO_ENTWURF]
        kandidaten = entwurf or kandidaten
        if len(kandidaten) > 1:
            raise ValueError(f"Lohnparameter {schluessel} fuer {stichtag:%Y-%m} mehrdeutig: "
                             f"{len(kandidaten)} freigegebene Zeilen gelten zugleich")
        gewaehlt[schluessel] = kandidaten[0]

    fehlend = sorted(set(_WERTFELDER) - _OPTIONAL - set(gewaehlt))
    if fehlend:
        raise ValueError(f"Keine Payroll-Parameter fuer {stichtag:%Y-%m}: es fehlen {', '.join(fehlend)}")

    status = {block: STATUS_VERKUENDET for block in BLOCK_ATTRIBUT}
    for z in gewaehlt.values():
        if _RANG[z.status] > _RANG[status[z.block]]:
            status[z.block] = z.status
    # Erst nach dem Monat anwendbar geworden: der Monat ist nach dieser Grundlage neu zu rechnen.
    rueckrechnung = tuple(sorted({f"{z.schluessel}: {z.rueckrechnung_grundlage}" for z in gewaehlt.values()
                                  if z.anwendbar_ab_periode > stichtag}))
    kennung = hashlib.sha256(",".join(sorted(z.id for z in gewaehlt.values())).encode()).hexdigest()[:8]
    art = "ENTWURF" if szenario == SZENARIO_ENTWURF else "PREVIEW"
    return PayrollParameterSet(
        version=f"DE-PAYROLL-{stichtag:%Y-%m}-{art}-{kennung}",
        year=stichtag.year,
        **{schluessel: Decimal(str(z.wert)) for schluessel, z in gewaehlt.items() if schluessel in _WERTFELDER},
        **{BLOCK_ATTRIBUT[block]: wert for block, wert in status.items()},
        rueckrechnung=rueckrechnung,
        source_refs=tuple(sorted({z.quelle_fundstelle for z in gewaehlt.values()})) + (
            "BMF PAP must be implemented/certified before productive payroll.",
            "DATEV LODAS/Lohn und Gehalt target format requires tax-advisor approval.",
        ),
    )
