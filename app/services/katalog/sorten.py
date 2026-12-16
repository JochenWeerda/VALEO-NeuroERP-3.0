"""Sorte als Referenz aus dem Bundessortenamt und Gebuehren je Wirtschaftsjahr (ADR Punkte 24, 30, 32; Schritt K4b).

* ``sorte_uebernehmen``: ein BSA-Katalogeintrag legt eine Sorte an oder schreibt ihre Identitaet fort.
  Sortenzulassung (NLI): Registerkennung, Antragsnummer, UPOV-Code, Art, amtliche Bezeichnung, Status, Ende.
  Sortenschutz (PBR): Sortenschutzart ``D`` und Schutzinhaber (Unternehmen aus Inhaber/Antragsteller) an der schon
  uebernommenen Sorte gleicher Bezeichnung und Art. Das BSA hat fuer die Sortenidentitaet Vorrang (Punkt 30);
  Reifezahl, Qualitaetsgruppe, Beschreibung und Zuechterangabe pflegt der Mandant - der Katalog aendert sie nicht.
* ``eigenschaften``: agronomische Noten der Sorte aus Katalogeintraegen ``sorteneigenschaft`` (Beschreibende
  Sortenliste bundesweit, Landessortenversuche Niedersachsen mit Empfehlung je Standortgruppe; K4c) - gleiche Bezeichnung und, wenn die Sorte ihre botanische Art kennt, gleiche Gattung und Art
  (``Julia`` ist Wintergerste und Phazelie). Eine Zeile je Merkmal, neueste Liste zuerst.
* ``gebuehr_setzen``/``gebuehr_am``: Lizenz- und Nachbaugebuehr in EUR/dt je Sorte und Wirtschaftsjahr. Das
  Wirtschaftsjahr beginnt am 1. Juli (``2026/27`` = 01.07.2026 bis 30.06.2027); massgeblich ist der Liefertag.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.uuid7 import uuid7
from app.services.katalog import abgleich, register

QUELLEN = ("bsa_sortenzulassung", "bsa_sortenschutz")
#: UPOV-Gattung -> Kulturart der Ernteannahme; gesetzt nur, wenn die Sorte noch keine hat.
KULTUR = {"TRITI_AES": "WHEAT", "TRITI_DUR": "WHEAT", "HORDE_VUL": "BARLEY", "ZEAAA_MAY": "MAIZE",
          "AVENA_SAT": "OATS", "BRASS_NAP": "RAPESEED", "SECAL_CER": "RYE", "TRITL": "TRITICALE"}

_SPALTEN = ("id, variety_number, name, crop_type, zulassungsjahr, reifezahl, qualitaetsgruppe, bsa_kennung, bsa_nr, "
            "upov_code, art_botanisch, eu_katalog_kennung, stv_zahlencode, sortenschutz_art, schutzinhaber, "
            "bsa_status, bsa_gueltig_bis, bsa_quelle_stand, katalog_eintrag_id, aktiv")
_SQL_EINE = "SELECT " + _SPALTEN + " FROM domain_shared.agrar_sorten WHERE tenant_id = :t AND id = :id"
_SQL_NACH_KENNUNG = "SELECT id FROM domain_shared.agrar_sorten WHERE tenant_id = :t AND bsa_kennung = :k"
_NAME = "btrim(regexp_replace(lower(name), '[^a-z0-9]+', ' ', 'g'))"
_SQL_NACH_NAME = ("SELECT id FROM domain_shared.agrar_sorten WHERE tenant_id = :t AND " + _NAME + " = :n "
                  "AND (upov_code = :u OR upov_code IS NULL) AND (:ohne_kennung = false OR bsa_kennung IS NULL) "
                  "ORDER BY (upov_code = :u) DESC NULLS LAST, id LIMIT 2")
_SQL_NUMMER_FREI = "SELECT 1 FROM domain_shared.agrar_sorten WHERE tenant_id = :t AND variety_number = :nr"
_SQL_NEU = (
    "INSERT INTO domain_shared.agrar_sorten (id, tenant_id, variety_number, name, crop_type, zulassungsjahr, aktiv, "
    "created_at, bsa_kennung, bsa_nr, upov_code, art_botanisch, bsa_status, bsa_gueltig_bis, bsa_quelle_stand, "
    "katalog_eintrag_id) VALUES (:id, :t, :nr, :name, :kultur, :jahr, true, now(), :k, :bsa_nr, :u, :art, :st, :bis, "
    ":stand, :e)")
_SQL_ZULASSUNG = (
    "UPDATE domain_shared.agrar_sorten SET name = :name, crop_type = COALESCE(crop_type, :kultur), "
    "zulassungsjahr = COALESCE(zulassungsjahr, :jahr), bsa_kennung = :k, bsa_nr = :bsa_nr, upov_code = :u, "
    "art_botanisch = :art, bsa_status = :st, bsa_gueltig_bis = :bis, bsa_quelle_stand = :stand, "
    "katalog_eintrag_id = :e, updated_at = now() WHERE tenant_id = :t AND id = :id")
_SQL_SCHUTZ = (
    "UPDATE domain_shared.agrar_sorten SET sortenschutz_art = :art, schutzinhaber = :inhaber, updated_at = now() "
    "WHERE tenant_id = :t AND id = :id")
_GEBUEHR = ("g.id, g.sorte_id, s.name AS sorte, s.variety_number, g.wirtschaftsjahr, g.lizenzgebuehr_eur_dt, "
            "g.nachbaugebuehr_eur_dt, g.ust_satz, g.quelle, g.angelegt_von, g.angelegt_am")
_SQL_GEBUEHREN = (
    "SELECT " + _GEBUEHR + " FROM domain_agrar.agrar_sorten_gebuehren g JOIN domain_shared.agrar_sorten s "
    "ON s.id = g.sorte_id AND s.tenant_id = g.tenant_id WHERE g.tenant_id = :t "
    "AND (CAST(:s AS text) IS NULL OR g.sorte_id = :s) ORDER BY s.name, g.wirtschaftsjahr DESC LIMIT :l")
_SQL_GEBUEHR_WJ = ("SELECT " + _GEBUEHR + " FROM domain_agrar.agrar_sorten_gebuehren g "
                   "JOIN domain_shared.agrar_sorten s ON s.id = g.sorte_id AND s.tenant_id = g.tenant_id "
                   "WHERE g.tenant_id = :t AND g.sorte_id = :s AND g.wirtschaftsjahr = :wj")
_SQL_GEBUEHR_SETZEN = (
    "INSERT INTO domain_agrar.agrar_sorten_gebuehren (tenant_id, sorte_id, wirtschaftsjahr, lizenzgebuehr_eur_dt, "
    "nachbaugebuehr_eur_dt, ust_satz, quelle, angelegt_von) VALUES (:t, :s, :wj, :liz, :nach, :ust, :q, :von) "
    "ON CONFLICT ON CONSTRAINT uq_sortengebuehr DO UPDATE SET lizenzgebuehr_eur_dt = EXCLUDED.lizenzgebuehr_eur_dt, "
    "nachbaugebuehr_eur_dt = EXCLUDED.nachbaugebuehr_eur_dt, ust_satz = EXCLUDED.ust_satz, quelle = EXCLUDED.quelle, "
    "angelegt_von = EXCLUDED.angelegt_von, angelegt_am = now()")


def wirtschaftsjahr(tag: date) -> str:
    """Wirtschaftsjahr des Tages: ab 1. Juli das neue (``2026-07-01`` -> ``2026/27``)."""
    beginn = tag.year if tag.month >= 7 else tag.year - 1
    return f"{beginn}/{(beginn + 1) % 100:02d}"


def sorte(db: Session, tenant_id: str, sorte_id: str) -> dict[str, Any]:
    z = db.execute(text(_SQL_EINE), {"t": tenant_id, "id": sorte_id}).mappings().first()
    if z is None:
        raise EntityNotFoundError("Sorte", sorte_id)
    return dict(z)


def _kultur(upov: Optional[str]) -> Optional[str]:
    if not upov:
        return None
    return KULTUR.get(upov) or KULTUR.get(upov.split("_")[0])


def _nach_name(db: Session, tenant_id: str, name: str, upov: Optional[str], ohne_kennung: bool) -> Optional[str]:
    treffer = db.execute(text(_SQL_NACH_NAME), {"t": tenant_id, "n": abgleich.normalisiert(name), "u": upov,
                                                "ohne_kennung": ohne_kennung}).scalars().all()
    if len(treffer) > 1:
        raise ValidationFailedError(f"Mehrere Sorten heissen {name!r}; bitte zuerst bereinigen.")
    return treffer[0] if treffer else None


def sorte_uebernehmen(db: Session, tenant_id: str, eintrag_id: str, akteur: str, *,
                      sortennummer: Optional[str] = None) -> dict[str, Any]:
    """Legt aus einem BSA-Eintrag eine Sorte an oder schreibt ihre amtliche Identitaet fort."""
    e = abgleich.eintrag(db, tenant_id, eintrag_id)
    if e["quelle"] not in QUELLEN:
        raise ValidationFailedError("Als Sorte uebernehmen lassen sich nur Eintraege des Bundessortenamts.")
    if not e["synthetisch"] and not register.ist_freigeschaltet(db, tenant_id, e["quelle"]):
        raise ValidationFailedError(f"Die Quelle {e['quelle']} ist fuer diesen Mandanten nicht freigeschaltet.")
    d = e["daten"] or {}
    upov = d.get("upov_code")
    if e["quelle"] == "bsa_sortenschutz":
        ziel = _nach_name(db, tenant_id, e["bezeichnung"], upov, ohne_kennung=False)
        if ziel is None:
            raise ValidationFailedError(f"Keine Sorte {e['bezeichnung']!r} vorhanden; zuerst aus der Sortenzulassung "
                                        "uebernehmen.")
        inhaber = (d.get("inhaber") or d.get("antragsteller") or [None])[0]
        db.execute(text(_SQL_SCHUTZ), {"art": "D" if e["status"] == "aktiv" else None, "inhaber": inhaber,
                                       "t": tenant_id, "id": ziel})
        return sorte(db, tenant_id, ziel)
    eingetragen = d.get("eingetragen_am")
    werte = {"t": tenant_id, "name": e["bezeichnung"], "kultur": _kultur(upov),
             "jahr": int(eingetragen[:4]) if eingetragen else None, "k": e["externe_id"], "bsa_nr": d.get("bsa_nr"),
             "u": upov, "art": d.get("art_botanisch"), "st": d.get("bsa_status"), "bis": e["gueltig_bis"],
             "stand": e["quelle_stand"], "e": e["id"]}
    ziel = (db.execute(text(_SQL_NACH_KENNUNG), {"t": tenant_id, "k": e["externe_id"]}).scalar()
            or _nach_name(db, tenant_id, e["bezeichnung"], upov, ohne_kennung=True))
    if ziel is not None:
        db.execute(text(_SQL_ZULASSUNG), {**werte, "id": ziel})
        return sorte(db, tenant_id, ziel)
    nummer = (sortennummer or d.get("bsa_nr") or e["externe_id"]).strip()[:20]
    if db.execute(text(_SQL_NUMMER_FREI), {"t": tenant_id, "nr": nummer}).first():
        raise ValidationFailedError(f"Die Sortennummer {nummer} ist vergeben; bitte eine andere angeben.")
    neu = str(uuid7())
    db.execute(text(_SQL_NEU), {**werte, "id": neu, "nr": nummer})
    return sorte(db, tenant_id, neu)


# ------------------------------------------------------------------------------------------------ Eigenschaften

_SQL_EIGENSCHAFTEN = (
    "SELECT quelle, bezeichnung, daten, synthetisch, aktualisiert_am FROM domain_shared.katalog_eintraege "
    "WHERE tenant_id = :t AND eintragstyp = 'sorteneigenschaft' "
    "AND btrim(regexp_replace(lower(bezeichnung), '[^a-z0-9]+', ' ', 'g')) = :n "
    "ORDER BY (daten->>'jahr') DESC NULLS LAST, quelle, externe_id")


_VORSPALTEN = (("reife", "Reife"), ("resistenz", "Resistenzen"), ("eingetragen_seit", "Eingetragen seit"))


def _gattung_art(botanisch: Optional[str]) -> Optional[str]:
    teile = re.findall(r"[a-z]+", (botanisch or "").lower())
    return " ".join(teile[:2]) if len(teile) >= 2 else None


def eigenschaften(db: Session, tenant_id: str, sorte_id: str) -> list[dict[str, Any]]:
    """Merkmale der Sorte aus allen eingelesenen Sortenlisten, eine Zeile je Merkmal."""
    s = sorte(db, tenant_id, sorte_id)
    art = _gattung_art(s.get("art_botanisch"))
    zeilen: list[dict[str, Any]] = []
    for e in db.execute(text(_SQL_EIGENSCHAFTEN), {"t": tenant_id, "n": abgleich.normalisiert(s["name"])}).mappings():
        d = e["daten"] or {}
        if art and _gattung_art(d.get("art_botanisch")) not in (None, art):
            continue
        art_text = " ".join(t for t in (d.get("art"), d.get("nutzung")) if t)
        basis = {"skala": d.get("skala"), "art": art_text or None, "region": d.get("region") or "Deutschland",
                 "jahr": d.get("jahr"), "quelle": e["quelle"], "neu": bool(d.get("neu") or d.get("vorlaeufig")),
                 "synthetisch": e["synthetisch"], "stand": e["aktualisiert_am"]}
        eintraege = [*((f"Empfehlung {ort}", wert) for ort, wert in (d.get("empfehlungen") or {}).items()),
                     *(((n, d[k]) for k, n in _VORSPALTEN if d.get(k))),
                     *((d.get("merkmale") or {}).items())]
        for merkmal, wert in eintraege:
            zeilen.append({**basis, "merkmal": merkmal, "wert": str(wert)})
    return zeilen


# ------------------------------------------------------------------------------------------------ Gebuehren

def gebuehren(db: Session, tenant_id: str, sorte_id: Optional[str] = None, limit: int = 200) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(_SQL_GEBUEHREN), {"t": tenant_id, "s": sorte_id, "l": limit}).mappings()]


def gebuehr_setzen(db: Session, tenant_id: str, sorte_id: str, wirtschaftsjahr_: str, akteur: str, *,
                   lizenzgebuehr_eur_dt: Optional[Decimal] = None, nachbaugebuehr_eur_dt: Optional[Decimal] = None,
                   ust_satz: Optional[Decimal] = None, quelle: str) -> dict[str, Any]:
    """Setzt die Gebuehren eines Wirtschaftsjahres; ein Folgejahr bekommt eine eigene Zeile (historisiert)."""
    sorte(db, tenant_id, sorte_id)
    if lizenzgebuehr_eur_dt is None and nachbaugebuehr_eur_dt is None:
        raise ValidationFailedError("Lizenz- oder Nachbaugebuehr angeben.")
    if not (quelle or "").strip():
        raise ValidationFailedError("Quelle der Gebuehr angeben (z. B. STV-Gebuehrenliste 2026/27).")
    db.execute(text(_SQL_GEBUEHR_SETZEN), {"t": tenant_id, "s": sorte_id, "wj": wirtschaftsjahr_,
                                           "liz": lizenzgebuehr_eur_dt, "nach": nachbaugebuehr_eur_dt,
                                           "ust": ust_satz, "q": quelle.strip(), "von": akteur})
    return dict(db.execute(text(_SQL_GEBUEHR_WJ), {"t": tenant_id, "s": sorte_id, "wj": wirtschaftsjahr_}
                           ).mappings().one())


def gebuehr_am(db: Session, tenant_id: str, sorte_id: str, tag: date) -> Optional[dict[str, Any]]:
    """Gebuehren, die am Liefertag gelten (Wirtschaftsjahr dieses Tages), sonst ``None``."""
    z = db.execute(text(_SQL_GEBUEHR_WJ), {"t": tenant_id, "s": sorte_id, "wj": wirtschaftsjahr(tag)}
                   ).mappings().first()
    return dict(z) if z else None


__all__ = ["KULTUR", "QUELLEN", "eigenschaften", "gebuehr_am", "gebuehr_setzen", "gebuehren", "sorte", "sorte_uebernehmen",
           "wirtschaftsjahr"]
