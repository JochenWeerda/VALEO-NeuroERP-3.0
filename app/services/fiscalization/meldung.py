"""Kassenmeldung nach Paragraf 146a Abs. 4 AO (ADR-FIN-CASH-001).

Wer ein elektronisches Aufzeichnungssystem mit TSE verwendet, meldet es dem Finanzamt ueber ELSTER: Anschaffung und
Ausserbetriebnahme jeweils innerhalb eines Monats (Mitteilung seit 01.01.2025 ueber "Mein ELSTER" bzw. ERiC). VALEO
uebermittelt nicht selbst. Es stellt den Datensatz je Kasse zusammen, benennt fehlende Angaben und die Frist.

Quellen:
- Unternehmen und Betriebsstaette aus den Mandanteneinstellungen (wie der Bon).
- Seriennummer der TSE aus dem zuletzt signierten Vorgang der Kasse.
- Angaben, die nur der Mandant kennt (Hersteller, Modell, Seriennummer der Kasse, BSI-Zertifizierungs-ID der TSE,
  Anschaffung, Ausserbetriebnahme, Tag der Meldung), aus ``settings.meldung`` der Fiskalisierungskonfiguration.

Mock- und Sandbox-TSE sind nicht meldepflichtig: gemeldet wird nur ein Produktivsystem mit LIVE-TSE.
"""
from __future__ import annotations

import calendar
from datetime import date
from typing import Any, Optional

from sqlalchemy import text

from app.core.business_time import business_today

SOFTWARE = "VALEO NeuroERP"
#: Art der Sicherheitseinrichtung je Provider (Angabe in der Meldung)
TSE_ART = {"fiskaly": "Cloud-TSE", "swissbit_cloud": "Cloud-TSE", "swissbit_gateway": "Hardware-TSE"}

#: Pflichtangaben der Meldung: (Bereich, Feld, Titel)
PFLICHT = (
    ("unternehmen", "name", "Name des Unternehmens"),
    ("unternehmen", "steuernummer", "Steuernummer"),
    ("betriebsstaette", "strasse", "Straße der Betriebsstätte"),
    ("betriebsstaette", "plz", "PLZ der Betriebsstätte"),
    ("betriebsstaette", "ort", "Ort der Betriebsstätte"),
    ("sicherheitseinrichtung", "art", "Art der TSE"),
    ("sicherheitseinrichtung", "bsi_zertifizierungs_id", "BSI-Zertifizierungs-ID der TSE"),
    ("sicherheitseinrichtung", "seriennummer", "Seriennummer der TSE"),
    ("aufzeichnungssystem", "hersteller", "Hersteller des Kassensystems"),
    ("aufzeichnungssystem", "modell", "Modell des Kassensystems"),
    ("aufzeichnungssystem", "seriennummer", "Seriennummer des Kassensystems"),
    ("aufzeichnungssystem", "anschaffung", "Datum der Anschaffung"),
)


def _datum(wert: Any) -> Optional[date]:
    if not wert:
        return None
    if isinstance(wert, date):
        return wert
    try:
        return date.fromisoformat(str(wert)[:10])
    except ValueError:
        return None


def monat_spaeter(tag: date) -> date:
    """Ein Monat nach ``tag``; am Monatsende der letzte Tag des Folgemonats (31.01. -> 28./29.02.)."""
    jahr, monat = (tag.year + 1, 1) if tag.month == 12 else (tag.year, tag.month + 1)
    return date(jahr, monat, min(tag.day, calendar.monthrange(jahr, monat)[1]))


def kassenmeldung(db, tenant_id: str, config: dict[str, Any], *, umgebung: str,
                  tse: Optional[dict[str, Any]] = None, heute: Optional[date] = None) -> dict[str, Any]:
    """Meldedatensatz der Kasse mit Status ``nicht_meldepflichtig``, ``unvollstaendig``, ``zu_melden``,
    ``ueberfaellig`` oder ``gemeldet``. ``tse``: was der Provider ueber die TSS meldet (Seriennummer,
    BSI-Zertifizierung); Angaben des Mandanten gehen vor."""
    heute = heute or business_today()
    tse = tse or {}
    eigene = (config.get("settings") or {}).get("meldung") or {}
    name, einstellungen = db.execute(text(
        "SELECT name, COALESCE(settings, '{}'::jsonb) FROM domain_shared.tenants WHERE id = :t"),
        {"t": tenant_id}).one()
    anschrift = eigene.get("betriebsstaette") or einstellungen.get("anschrift") or einstellungen.get("standort") or {}
    seriennummer_tse = db.execute(text(
        "SELECT serial_number FROM domain_docflow.pos_fiscal_transactions "
        "WHERE tenant_id = :t AND cash_register_id = :k AND serial_number IS NOT NULL AND NOT simulated "
        "ORDER BY started_at DESC LIMIT 1"), {"t": tenant_id, "k": config.get("cash_register_id")}).scalar()
    anschaffung, ausser = _datum(eigene.get("anschaffung")), _datum(eigene.get("ausserbetriebnahme"))
    datensatz = {
        "unternehmen": {"name": name, "steuernummer": einstellungen.get("steuernummer") or None},
        "betriebsstaette": {f: anschrift.get(f) or None for f in ("strasse", "plz", "ort")},
        "sicherheitseinrichtung": {
            "art": TSE_ART.get(str(config.get("provider"))),
            "bsi_zertifizierungs_id": eigene.get("tse_bsi_zertifizierungs_id") or tse.get("bsi_zertifizierung") or None,
            "seriennummer": eigene.get("tse_seriennummer") or seriennummer_tse or tse.get("seriennummer") or None,
        },
        "aufzeichnungssystem": {
            "art": "Computergestütztes Kassensystem", "software": SOFTWARE,
            "softwareversion": eigene.get("softwareversion") or None,
            "hersteller": eigene.get("hersteller") or None, "modell": eigene.get("modell") or None,
            "seriennummer": eigene.get("seriennummer") or config.get("client_id"),
            "anschaffung": anschaffung, "ausserbetriebnahme": ausser,
        },
    }
    fehlend = [titel for bereich, feld, titel in PFLICHT if not datensatz[bereich][feld]]
    anlass = ausser or anschaffung
    frist = monat_spaeter(anlass) if anlass else None
    gemeldet = _datum(eigene.get("gemeldet_am"))
    # Die Ausserbetriebnahme ist eine eigene Meldung: eine fruehere Meldung der Anschaffung deckt sie nicht.
    gemeldet_fuer_anlass = gemeldet is not None and anlass is not None and gemeldet >= anlass
    if umgebung != "LIVE":
        status = "nicht_meldepflichtig"
    elif gemeldet_fuer_anlass:
        status = "gemeldet"
    elif fehlend:
        status = "unvollstaendig"
    elif frist and heute > frist:
        status = "ueberfaellig"
    else:
        status = "zu_melden"
    return {
        "kasse": config.get("cash_register_id"), "umgebung": umgebung, "status": status,
        "anlass": "Ausserbetriebnahme" if ausser else "Anschaffung" if anschaffung else None,
        "frist": frist, "gemeldet_am": gemeldet, "fehlende_angaben": fehlend, "datensatz": datensatz,
    }
