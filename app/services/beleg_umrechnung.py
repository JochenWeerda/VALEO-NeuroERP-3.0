"""Belege in fremder Waehrung: steuerliche Umrechnung bei der Freigabe festhalten (Nutzervorgabe 03.12.2026).

Rechtsrahmen (§ 16 Abs. 6 UStG, Abschn. 16.4 UStAE, Art. 230 MwStSystRL; Vorgabe
``docs/specs/steuer/steuerfindung-vorgabe-20261203.md`` Abschnitt 11): Die Steuer wird mit dem BMF-Umsatzsteuer-
Umrechnungskurs des Leistungsmonats in Euro umgerechnet und in Euro ausgewiesen. Der EZB-Tageskurs ist **kein**
Ersatz dafuer - er bleibt Handelskurs (Preise), nie endgueltiger Steuerkurs.

Verhaeltnismaessigkeit (Nutzer 03.12.2026): Eine Rechnung wird nicht gesperrt, nur weil der Monatskurs noch nicht
veroeffentlicht ist (das BMF veroeffentlicht am ersten Werktag des Folgemonats). Sie wird freigegeben mit dem Status
``vorlaeufig``; sobald der Kurs abgerufen ist, gleicht ``abgleichen`` den Beleg ab und protokolliert das.

Baustein ``umrechnung`` (nur vom System geschrieben):

- ``status``: ``endgueltig`` (BMF-Monatskurs) oder ``vorlaeufig`` (Monatskurs fehlt noch)
- ``steuermonat``, ``kurs``, ``kursart``, ``quelle``, ``angabe`` (fuer Druck und E-Rechnung)
- ``netto_eur``, ``steuer_eur``, ``brutto_eur`` (nur ``endgueltig``)
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.business_time import business_today

_CENT = Decimal("0.01")
_MONATE = ("Januar", "Februar", "Maerz", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
           "November", "Dezember")


def _tag(wert: Any) -> Optional[date]:
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    if isinstance(wert, str) and wert:
        return date.fromisoformat(wert[:10])
    return None


def _eur(betrag: Any, kurs: Decimal) -> str:
    return str((Decimal(str(betrag or 0)) / kurs).quantize(_CENT, rounding=ROUND_HALF_UP))


def steuermonat(header: dict[str, Any]) -> date:
    """Monat der Leistung: Liefertermin, sonst Belegdatum (erster Tag des Monats)."""
    bausteine = header.get("bausteine") or {}
    tag = _tag((bausteine.get("lieferung") or {}).get("liefertermin")) or _tag(header.get("document_date")) \
        or business_today()
    return tag.replace(day=1)


def umrechnung(db: Session, tenant_id: str, header: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Steuerliche Umrechnung des Belegs oder ``None`` (Euro-Beleg). Sperrt nie."""
    from app.services.waehrungskurse import UST_MONAT, kurs_fuer

    waehrung = str(header.get("currency") or "EUR").upper()
    if waehrung == "EUR":
        return None
    monat = steuermonat(header)
    kurs = kurs_fuer(db, tenant_id, waehrung, monat, UST_MONAT)
    if kurs is None or kurs.art != UST_MONAT:
        return {"waehrung": waehrung, "status": "vorlaeufig", "steuermonat": monat.isoformat(),
                "angabe": f"Steuerlicher Umrechnungskurs: BMF-Monatskurs {_MONATE[monat.month - 1]} {monat.year} "
                          f"fuer {waehrung} noch nicht abgerufen - Abgleich folgt (§ 16 Abs. 6 UStG)."}
    return {"waehrung": waehrung, "status": "endgueltig", "steuermonat": monat.isoformat(),
            "kurs": format(kurs.kurs.normalize(), "f"), "kursart": kurs.art, "quelle": kurs.quelle,
            "angabe": kurs.beschreibung,
            "netto_eur": _eur(header.get("total_net"), kurs.kurs), "steuer_eur": _eur(header.get("total_tax"), kurs.kurs),
            "brutto_eur": _eur(header.get("total_gross"), kurs.kurs)}


def abgleichen(db: Session, tenant_id: str) -> int:
    """Vorlaeufig umgerechnete Belege mit inzwischen abgerufenem BMF-Monatskurs abschliessen; liefert die Anzahl.

    Der Abgleich ergaenzt nur den vorlaeufigen Baustein (Status, Kurs, Euro-Betraege, ``abgeglichen_am``) und
    protokolliert ihn im Belegprotokoll - Positionen und Betraege in Belegwaehrung bleiben unberuehrt.
    """
    import json

    from sqlalchemy import text

    from app.services.docflow_service import DocflowService

    offen = db.execute(text(
        "SELECT id, doc_type, currency, document_date, total_net, total_tax, total_gross, bausteine "
        "FROM domain_docflow.document_headers WHERE tenant_id = :t AND deleted_at IS NULL "
        "AND bausteine #>> '{umrechnung,status}' = 'vorlaeufig'"), {"t": tenant_id}).mappings().all()
    svc = DocflowService(db, tenant_id, "system:kursabgleich")
    anzahl = 0
    for kopf in offen:
        neu = umrechnung(db, tenant_id, dict(kopf))
        if not neu or neu["status"] != "endgueltig":
            continue
        neu = {**neu, "abgeglichen_am": business_today().isoformat()}
        db.execute(text(
            "UPDATE domain_docflow.document_headers SET bausteine = jsonb_set(bausteine, '{umrechnung}', "
            "CAST(:u AS jsonb)), updated_at = now() WHERE id = :id AND tenant_id = :t"),
            {"u": json.dumps(neu), "id": kopf["id"], "t": tenant_id})
        svc._protokolliere("umrechnung_abgleich", str(kopf["id"]), {"vorher": "vorlaeufig", "kurs": neu["kurs"],
                                                                       "steuermonat": neu["steuermonat"]})
        anzahl += 1
    return anzahl
