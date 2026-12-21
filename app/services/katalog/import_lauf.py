"""Protokollierter Katalogimport (ADR artikelvarianten-katalogquellen-20261215, Punkte 16, 18, 19).

Ein Lauf ruft die Quelle ueber ihren Provider ab, bildet die SHA-256 der Rohdaten und gleicht die normalisierten
Saetze mit den Katalogeintraegen des Mandanten ab: neu, geaendert (andere Pruefsumme), unveraendert, entfallen (nicht
mehr geliefert). Katalogeintraege sind Referenzdaten - ein Lauf legt nie einen Handelsartikel an.

Ein echter Lauf setzt eine aktive Freischaltung voraus (Dienst und Trigger ``tr_katalog_importlauf_pruefen``). Ein
synthetischer Lauf (Testdaten aus dem Repository) braucht sie nicht und kennzeichnet seine Eintraege; er beruehrt
keine echten Eintraege und umgekehrt.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Callable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services.katalog import register
from app.services.katalog.provider import KatalogSatz, Provider, kanonisch, pruefsumme, rohdaten_pruefsumme
from app.services.katalog.provider_bsa_upov import BsaUpovProvider
from app.services.katalog.provider_bsl import BslProvider
from app.services.katalog.provider_gs1_gdsn import Gs1GdsnProvider
from app.services.katalog.provider_lwk_lsv import LwkLsvProvider
from app.services.katalog.provider_bvl_psm import BvlPsmProvider

#: Quellen mit Abruf-Provider. Dateiquellen (Hersteller, Lieferanten) laufen ueber ``dateiquellen`` (K3a);
#: STV, EU-Sortenkatalog und LWK folgen mit K4.
PROVIDER: dict[str, Callable[[], Provider]] = {
    "bvl_psm": BvlPsmProvider,
    "bsa_sortenzulassung": lambda: BsaUpovProvider("bsa_sortenzulassung"),
    "bsa_sorten": lambda: BslProvider(),
    "lwk_sortenempfehlung": lambda: LwkLsvProvider(),
    "bsa_sortenschutz": lambda: BsaUpovProvider("bsa_sortenschutz"),
    "gs1_gdsn": lambda: Gs1GdsnProvider(),
}


def provider_fuer(schluessel: str) -> Provider:
    erzeuger = PROVIDER.get(schluessel)
    if erzeuger is None:
        raise EntityNotFoundError("Katalog-Provider", schluessel)
    return erzeuger()


def _satz_pruefsumme(satz: KatalogSatz) -> str:
    return pruefsumme({"bezeichnung": satz.bezeichnung, "daten": satz.daten, "status": satz.status,
                       "gueltig_bis": satz.gueltig_bis.isoformat() if satz.gueltig_bis else None})


_LAUF_SPALTEN = ("id, quelle, synthetisch, status, quelle_stand, pruefsumme, anzahl_neu, anzahl_geaendert, "
                 "anzahl_unveraendert, anzahl_entfallen, anzahl_fehlerhaft, fehler, gestartet_von, gestartet_am, "
                 "beendet_am, dateiquelle_id, datei_name, datei_pruefsumme")
_SQL_LAUF = "SELECT " + _LAUF_SPALTEN + " FROM domain_shared.katalog_importlaeufe WHERE id = :id AND tenant_id = :t"
#: Letzter vollstaendiger Lauf derselben Quelle, Dateiquelle und Datenart - Grundlage der Versionserkennung (Punkt 29).
_SQL_LETZTER = (
    "SELECT quelle_stand, pruefsumme, datei_pruefsumme FROM domain_shared.katalog_importlaeufe "
    "WHERE tenant_id = :t AND quelle = :q AND dateiquelle_id IS NOT DISTINCT FROM :dq AND synthetisch = :s "
    "AND status IN ('fertig', 'unveraendert') AND id <> :lauf ORDER BY gestartet_am DESC, id DESC LIMIT 1")
_SQL_UNVERAENDERT = (
    "UPDATE domain_shared.katalog_importlaeufe SET status = 'unveraendert', quelle_stand = :stand, pruefsumme = :summe, "
    "anzahl_unveraendert = :n, anzahl_fehlerhaft = :fehlerhaft, fehler = :fehler, beendet_am = clock_timestamp() "
    "WHERE id = :id AND tenant_id = :t")


def _lauf(db: Session, tenant_id: str, lauf_id: str) -> dict[str, Any]:
    return dict(db.execute(text(_SQL_LAUF), {"id": lauf_id, "t": tenant_id}).mappings().one())


def ausfuehren(db: Session, tenant_id: str, quelle: str, akteur: str, *, provider: Optional[Provider] = None,
               synthetisch: bool = False, heute: Optional[date] = None, dateiquelle_id: Optional[str] = None,
               datei_name: Optional[str] = None, datei_pruefsumme: Optional[str] = None) -> dict[str, Any]:
    """Fuehrt einen Lauf aus und gibt ihn zurueck; ein Abruffehler endet als Lauf mit Status ``fehler``.

    Versionserkennung (Punkt 29): Gleiche Datei (SHA-256) oder gleicher Stand mit gleichen Rohdaten wie der letzte
    vollstaendige Lauf ergibt den Status ``unveraendert`` - protokolliert, aber ohne Schreibzugriff auf die Eintraege.
    Der Aufrufer committet - auch im Fehlerfall, damit der gescheiterte Lauf protokolliert bleibt.
    """
    register.quelle(db, quelle)
    if not synthetisch and not register.ist_freigeschaltet(db, tenant_id, quelle):
        raise ValidationFailedError(
            f"Katalogquelle {quelle} ist fuer diesen Mandanten nicht freigeschaltet; nur synthetische Testlaeufe.")
    provider = provider or provider_fuer(quelle)
    heute = heute or business_today()
    lauf_id = db.execute(text(
        "INSERT INTO domain_shared.katalog_importlaeufe (tenant_id, quelle, synthetisch, gestartet_von, "
        "dateiquelle_id, datei_name, datei_pruefsumme) VALUES (:t, :q, :s, :a, :dq, :dn, :ds) RETURNING id"),
        {"t": tenant_id, "q": quelle, "s": synthetisch, "a": akteur, "dq": dateiquelle_id, "dn": datei_name,
         "ds": datei_pruefsumme}).scalar_one()
    letzter = db.execute(text(_SQL_LETZTER), {"t": tenant_id, "q": quelle, "dq": dateiquelle_id, "s": synthetisch,
                                              "lauf": lauf_id}).mappings().first()
    if letzter and datei_pruefsumme and letzter["datei_pruefsumme"] == datei_pruefsumme:
        anzahl = db.execute(text(
            "SELECT count(*) FROM domain_shared.katalog_eintraege WHERE tenant_id = :t AND quelle = :q "
            "AND dateiquelle_id IS NOT DISTINCT FROM :dq AND synthetisch = :s AND status <> 'entfallen'"),
            {"t": tenant_id, "q": quelle, "dq": dateiquelle_id, "s": synthetisch}).scalar_one()
        db.execute(text(_SQL_UNVERAENDERT), {"stand": letzter["quelle_stand"], "summe": letzter["pruefsumme"],
                                             "n": anzahl, "fehlerhaft": 0, "fehler": None, "id": lauf_id,
                                             "t": tenant_id})
        return _lauf(db, tenant_id, lauf_id)

    try:
        roh = provider.abrufen()
        saetze = [s for s in (provider.normalisieren(r, heute) for r in roh.saetze) if s is not None]
        roh_summe = rohdaten_pruefsumme(roh.saetze)
    except Exception as exc:  # Quelle nicht erreichbar oder Antwort unbrauchbar: als Fehlerlauf protokollieren
        db.execute(text(
            "UPDATE domain_shared.katalog_importlaeufe SET status = 'fehler', fehler = :f, beendet_am = clock_timestamp() "
            "WHERE id = :id AND tenant_id = :t"),
            {"f": f"{type(exc).__name__}: {exc}"[:2000], "id": lauf_id, "t": tenant_id})
        return _lauf(db, tenant_id, lauf_id)

    fehlerhaft = getattr(provider, "anzahl_fehlerhaft", 0)
    meldungen = "\n".join(getattr(provider, "fehlerhaft", []))[:2000] or None
    if letzter and letzter["pruefsumme"] == roh_summe and letzter["quelle_stand"] == roh.stand:
        db.execute(text(_SQL_UNVERAENDERT), {"stand": roh.stand, "summe": roh_summe, "n": len(saetze),
                                             "fehlerhaft": fehlerhaft, "fehler": meldungen, "id": lauf_id,
                                             "t": tenant_id})
        return _lauf(db, tenant_id, lauf_id)

    vorhanden = {(z["eintragstyp"], z["externe_id"]): (z["pruefsumme"], z["status"]) for z in db.execute(text(
        "SELECT eintragstyp, externe_id, pruefsumme, status FROM domain_shared.katalog_eintraege "
        "WHERE tenant_id = :t AND quelle = :q AND dateiquelle_id IS NOT DISTINCT FROM :dq AND synthetisch = :s"),
        {"t": tenant_id, "q": quelle, "dq": dateiquelle_id, "s": synthetisch}).mappings()}
    zaehler = {"neu": 0, "geaendert": 0, "unveraendert": 0}
    gesehen: set[tuple[str, str]] = set()
    for satz in saetze:
        schluessel = (satz.eintragstyp, satz.externe_id)
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        summe = _satz_pruefsumme(satz)
        alt = vorhanden.get(schluessel)
        art = "neu" if alt is None else ("unveraendert" if alt == (summe, satz.status) else "geaendert")
        zaehler[art] += 1
        db.execute(text(
            "INSERT INTO domain_shared.katalog_eintraege (tenant_id, quelle, eintragstyp, externe_id, bezeichnung, "
            "daten, pruefsumme, gueltig_bis, status, synthetisch, erster_lauf_id, letzter_lauf_id, dateiquelle_id) "
            "VALUES (:t, :q, :typ, :ext, :bez, CAST(:daten AS jsonb), :summe, :bis, :status, :s, :lauf, :lauf, :dq) "
            "ON CONFLICT ON CONSTRAINT uq_katalog_eintraege DO UPDATE SET bezeichnung = EXCLUDED.bezeichnung, "
            "daten = EXCLUDED.daten, pruefsumme = EXCLUDED.pruefsumme, gueltig_bis = EXCLUDED.gueltig_bis, "
            "status = EXCLUDED.status, synthetisch = EXCLUDED.synthetisch, letzter_lauf_id = EXCLUDED.letzter_lauf_id, "
            "aktualisiert_am = CASE WHEN katalog_eintraege.pruefsumme = EXCLUDED.pruefsumme "
            "AND katalog_eintraege.status = EXCLUDED.status THEN katalog_eintraege.aktualisiert_am ELSE now() END"),
            {"t": tenant_id, "q": quelle, "typ": satz.eintragstyp, "ext": satz.externe_id, "bez": satz.bezeichnung,
             "daten": kanonisch(satz.daten), "summe": summe, "bis": satz.gueltig_bis, "status": satz.status,
             "s": synthetisch, "lauf": lauf_id, "dq": dateiquelle_id})

    entfallen = [k for k, (_, status) in vorhanden.items() if k not in gesehen and status != "entfallen"]
    for typ, ext in entfallen:
        db.execute(text(
            "UPDATE domain_shared.katalog_eintraege SET status = 'entfallen', letzter_lauf_id = :lauf, "
            "aktualisiert_am = now() WHERE tenant_id = :t AND quelle = :q AND eintragstyp = :typ AND externe_id = :ext "
            "AND dateiquelle_id IS NOT DISTINCT FROM :dq AND synthetisch = :s"),
            {"lauf": lauf_id, "t": tenant_id, "q": quelle, "typ": typ, "ext": ext, "dq": dateiquelle_id,
             "s": synthetisch})

    db.execute(text(
        "UPDATE domain_shared.katalog_importlaeufe SET status = 'fertig', quelle_stand = :stand, pruefsumme = :summe, "
        "anzahl_neu = :neu, anzahl_geaendert = :geaendert, anzahl_unveraendert = :unveraendert, "
        "anzahl_entfallen = :entfallen, anzahl_fehlerhaft = :fehlerhaft, fehler = :fehler, "
        "beendet_am = clock_timestamp() WHERE id = :id AND tenant_id = :t"),
        {"stand": roh.stand, "summe": roh_summe, **zaehler, "entfallen": len(entfallen), "fehlerhaft": fehlerhaft,
         "fehler": meldungen, "id": lauf_id, "t": tenant_id})
    return _lauf(db, tenant_id, lauf_id)


_SQL_LAEUFE = ("SELECT " + _LAUF_SPALTEN + " FROM domain_shared.katalog_importlaeufe "
               "WHERE tenant_id = :t AND (CAST(:q AS text) IS NULL OR quelle = :q) "
               "ORDER BY gestartet_am DESC, id LIMIT :l")


def laeufe(db: Session, tenant_id: str, quelle: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(_SQL_LAEUFE), {"t": tenant_id, "q": quelle, "l": limit}).mappings()]


_EINTRAG_FILTER = ("tenant_id = :t AND (CAST(:q AS text) IS NULL OR quelle = :q) "
                   "AND (CAST(:st AS text) IS NULL OR status = :st) "
                   "AND (CAST(:such AS text) IS NULL OR bezeichnung ILIKE :such OR externe_id ILIKE :such)")
_SQL_EINTRAEGE_ANZAHL = "SELECT count(*) FROM domain_shared.katalog_eintraege WHERE " + _EINTRAG_FILTER
_SQL_EINTRAEGE = ("SELECT id, quelle, eintragstyp, externe_id, bezeichnung, gueltig_bis, status, synthetisch, "
                  "aktualisiert_am, letzter_lauf_id FROM domain_shared.katalog_eintraege WHERE " + _EINTRAG_FILTER
                  + " ORDER BY bezeichnung, externe_id LIMIT :l OFFSET :o")


def eintraege(db: Session, tenant_id: str, quelle: Optional[str] = None, suche: Optional[str] = None,
              status: Optional[str] = None, limit: int = 50, offset: int = 0) -> dict[str, Any]:
    parameter = {"t": tenant_id, "q": quelle, "st": status, "such": f"%{suche.strip()}%" if suche and suche.strip()
                 else None}
    gesamt = db.execute(text(_SQL_EINTRAEGE_ANZAHL),
                        parameter).scalar_one()
    zeilen = [dict(z) for z in db.execute(text(_SQL_EINTRAEGE), {**parameter, "l": limit, "o": offset}).mappings()]
    from app.services.katalog.rechte import herkunft  # Quellenkennzeichnung je Eintrag (ADR Punkt 28)

    je_lauf: dict[tuple[str, str], dict[str, Any]] = {}
    for zeile in zeilen:
        schluessel = (zeile["quelle"], zeile["letzter_lauf_id"])
        if schluessel not in je_lauf:
            je_lauf[schluessel] = herkunft(db, tenant_id, *schluessel)
        zeile["herkunft"] = je_lauf[schluessel]
        zeile["quellenangabe"] = je_lauf[schluessel]["quellenangabe"]
    return {"items": zeilen, "total": gesamt}
