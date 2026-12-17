"""Merkmale, Artikelvorlagen und Varianten (ADR artikelvarianten-katalogquellen-20261215, Punkte 1-6; A2a).

Eine Variante ist ein Handelsartikel (``articles``) mit ``vorlage_id``; es gibt keine zweite Artikeltabelle. Die
Vorlage gehoert einer Warengruppe, traegt Merkmale mit Vererbungsregel und Feldvorbelegungen:

* ``fest``        - die Variante uebernimmt den Wert und darf ihn nicht aendern;
* ``vorbelegt``   - Uebernahme bei Anlage, danach frei;
* ``je_variante`` - die Variante setzt den Wert selbst (nur Merkmale).

Varianten entstehen einzeln (keine kartesische Erzeugung); die Kombination der Identitaetsmerkmale ist je Vorlage
eindeutig (``identitaet_schluessel``). Eine Vorlagenaenderung wirkt nie still: ``anwenden_vorschau`` zeigt, was sich
an welchen Varianten aendern wuerde, ``anwenden`` setzt es nach Bestaetigung und protokolliert jede Aenderung.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services.artikel_protokoll import protokollieren

DATENTYPEN = ("text", "zahl", "zahl_einheit", "auswahl", "janein", "datum", "referenz")
MERKMALSARTEN = ("identitaet", "spezifikation", "information", "regulatorik")
REGELN = ("fest", "vorbelegt", "je_variante")
VORBELEGBARE_FELDER = ("unit", "category", "mengeneinheitengruppe_id", "steuerschluessel_verkauf",
                       "steuerschluessel_einkauf", "chargenpflicht", "qs_pruefung_erforderlich", "gefahrgutklasse")
_BOOL_FELDER = ("chargenpflicht", "qs_pruefung_erforderlich")

_SQL_MERKMAL = ("SELECT id, schluessel, bezeichnung, datentyp, einheit, auswahlwerte, referenz_auf, merkmalsart, aktiv "
                "FROM domain_inventory.merkmal_definitionen WHERE tenant_id = :t")
_SQL_VORLAGE = ("SELECT v.id, v.warengruppe_id, w.bezeichnung AS warengruppe, v.bezeichnung, v.aktiv, v.angelegt_von, "
                "v.angelegt_am, (SELECT count(*) FROM domain_inventory.articles a WHERE a.tenant_id = v.tenant_id "
                "AND a.vorlage_id = v.id) AS varianten FROM domain_inventory.artikel_vorlagen v "
                "LEFT JOIN domain_shared.warengruppen w ON w.id = v.warengruppe_id AND w.tenant_id = v.tenant_id "
                "WHERE v.tenant_id = :t")
_SQL_MERKMAL_EINS = _SQL_MERKMAL + " AND (id = :m OR schluessel = :m)"
_SQL_MERKMALE_ALLE = _SQL_MERKMAL + " ORDER BY merkmalsart, schluessel"
_SQL_VORLAGE_EINS = _SQL_VORLAGE + " AND v.id = :v"
_SQL_VORLAGEN_ALLE = _SQL_VORLAGE + " ORDER BY v.bezeichnung"
_SQL_VORLAGE_MERKMALE = (
    "SELECT m.id AS merkmal_id, m.schluessel, m.bezeichnung, m.datentyp, m.einheit, m.auswahlwerte, m.merkmalsart, "
    "vm.regel, vm.pflicht, vm.wert, vm.reihenfolge FROM domain_inventory.vorlage_merkmale vm "
    "JOIN domain_inventory.merkmal_definitionen m ON m.id = vm.merkmal_id AND m.tenant_id = vm.tenant_id "
    "WHERE vm.tenant_id = :t AND vm.vorlage_id = :v ORDER BY vm.reihenfolge, m.schluessel")
_SQL_VORBELEGUNGEN = ("SELECT feld, wert, regel FROM domain_inventory.vorlage_vorbelegungen "
                      "WHERE tenant_id = :t AND vorlage_id = :v ORDER BY feld")
_SQL_WERTE = ("SELECT m.schluessel, w.wert, w.quelle FROM domain_inventory.artikel_merkmalwerte w "
              "JOIN domain_inventory.merkmal_definitionen m ON m.id = w.merkmal_id AND m.tenant_id = w.tenant_id "
              "WHERE w.tenant_id = :t AND w.artikel_id = :a")
_SQL_WERT_SETZEN = (
    "INSERT INTO domain_inventory.artikel_merkmalwerte (tenant_id, artikel_id, merkmal_id, wert, quelle) "
    "VALUES (:t, :a, :m, CAST(:w AS jsonb), :q) ON CONFLICT (artikel_id, merkmal_id) DO UPDATE "
    "SET wert = EXCLUDED.wert, quelle = EXCLUDED.quelle, geaendert_am = now()")
_SQL_IDENTITAET = ("UPDATE domain_inventory.articles SET identitaet_schluessel = :s, updated_at = now() "
                   "WHERE tenant_id = :t AND id = :a")
_SQL_VARIANTE_ZU_SCHLUESSEL = ("SELECT article_number FROM domain_inventory.articles WHERE tenant_id = :t "
                               "AND vorlage_id = :v AND identitaet_schluessel = :s")
# Feldnamen kommen nur aus VORBELEGBARE_FELDER (Whitelist, im Schema per CHECK abgesichert).
_SQL_FELD_SETZEN = {f: f"UPDATE domain_inventory.articles SET {f} = :w, updated_at = now() "  # nosec B608
                       "WHERE tenant_id = :t AND id = :a" for f in VORBELEGBARE_FELDER}
_SQL_FELDER_LESEN = ("SELECT id, article_number, name, vorlage_id, identitaet_schluessel, "
                     + ", ".join(VORBELEGBARE_FELDER)
                     + " FROM domain_inventory.articles WHERE tenant_id = :t AND id = :a")
_SQL_VARIANTEN = ("SELECT id, article_number, name, is_active, " + ", ".join(VORBELEGBARE_FELDER)
                  + " FROM domain_inventory.articles WHERE tenant_id = :t AND vorlage_id = :v ORDER BY article_number")


def _j(wert: Any) -> str:
    return json.dumps(wert, ensure_ascii=False, sort_keys=True)


# ------------------------------------------------------------------------------------------------ Merkmale

def wert_pruefen(merkmal: dict[str, Any], wert: Any) -> Any:
    """Prueft und normalisiert einen Merkmalwert nach dem Datentyp; ``None`` bleibt ``None``."""
    if wert is None or (isinstance(wert, str) and not wert.strip()):
        return None
    typ, name = merkmal["datentyp"], merkmal["bezeichnung"]
    try:
        if typ in ("text", "referenz"):
            return str(wert).strip()
        if typ in ("zahl", "zahl_einheit"):
            zahl = Decimal(str(wert).replace(",", "."))
            if not zahl.is_finite():
                raise InvalidOperation
            return int(zahl) if zahl == zahl.to_integral_value() else float(zahl)
        if typ == "janein":
            if isinstance(wert, bool):
                return wert
            if str(wert).strip().lower() in ("ja", "true", "1"):
                return True
            if str(wert).strip().lower() in ("nein", "false", "0"):
                return False
            raise ValueError
        if typ == "datum":
            return (wert if isinstance(wert, date) else date.fromisoformat(str(wert).strip())).isoformat()
        if typ == "auswahl":
            erlaubt = merkmal["auswahlwerte"] or []
            if str(wert) not in [str(e) for e in erlaubt]:
                raise ValidationFailedError(f"{name}: {wert!r} ist keine erlaubte Auswahl ({', '.join(map(str, erlaubt))})")
            return str(wert)
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValidationFailedError(f"{name}: {wert!r} passt nicht zum Typ {typ}") from exc
    raise ValidationFailedError(f"{name}: unbekannter Datentyp {typ}")


_SQL_REF_SORTE = "SELECT 1 FROM domain_shared.agrar_sorten WHERE tenant_id = :t AND id = :w"
_SQL_REF_ZULASSUNG = ("SELECT 1 FROM domain_agrar.psm_saetze WHERE tenant_id = :t AND tabelle IN ('mittel', "
                      "'mittel_abgelaufen') AND kennr = :w LIMIT 1")


def referenz_pruefen(db: Session, tenant_id: str, merkmal: dict[str, Any], wert: Any) -> Any:
    """Ein Referenzmerkmal zeigt auf einen vorhandenen Satz: Sorte auf das Sortenregister, Zulassung auf den
    PSM-Stamm. Ohne die Pruefung stand dort beliebiger Text - und die Aufzeichnungen nach SaatAufzV fanden keine
    Sortenbezeichnung."""
    if wert is None or merkmal.get("datentyp") != "referenz":
        return wert
    sql = {"sorte": _SQL_REF_SORTE, "zulassung": _SQL_REF_ZULASSUNG}.get(merkmal.get("referenz_auf") or "")
    if sql and db.execute(text(sql), {"t": tenant_id, "w": wert}).first() is None:
        ziel = "Sortenregister" if merkmal["referenz_auf"] == "sorte" else "PSM-Stamm (Zulassungsnummer)"
        raise ValidationFailedError(f"{merkmal['bezeichnung']}: {wert!r} steht nicht im {ziel}.")
    return wert


def merkmal_anlegen(db: Session, tenant_id: str, *, schluessel: str, bezeichnung: str, datentyp: str,
                    merkmalsart: str, einheit: Optional[str] = None, auswahlwerte: Optional[list[str]] = None,
                    referenz_auf: Optional[str] = None) -> dict[str, Any]:
    if datentyp not in DATENTYPEN:
        raise ValidationFailedError(f"Unbekannter Datentyp {datentyp!r}. Erlaubt: {', '.join(DATENTYPEN)}")
    if merkmalsart not in MERKMALSARTEN:
        raise ValidationFailedError(f"Unbekannte Merkmalsart {merkmalsart!r}. Erlaubt: {', '.join(MERKMALSARTEN)}")
    if (datentyp == "zahl_einheit") != bool(einheit):
        raise ValidationFailedError("Eine Einheit gehoert genau zum Datentyp 'zahl_einheit'.")
    if (datentyp == "auswahl") != bool(auswahlwerte):
        raise ValidationFailedError("Auswahlwerte gehoeren genau zum Datentyp 'auswahl'.")
    if (datentyp == "referenz") != bool(referenz_auf):
        raise ValidationFailedError("Das Referenzziel (sorte, zulassung) gehoert genau zum Datentyp 'referenz'.")
    mid = str(uuid.uuid4())
    try:
        with db.begin_nested():
            db.execute(text(
                "INSERT INTO domain_inventory.merkmal_definitionen (id, tenant_id, schluessel, bezeichnung, datentyp, "
                "einheit, auswahlwerte, referenz_auf, merkmalsart) VALUES (:id, :t, :s, :b, :d, :e, "
                "CAST(:aw AS jsonb), :r, :art)"),
                {"id": mid, "t": tenant_id, "s": schluessel, "b": bezeichnung.strip(), "d": datentyp, "e": einheit,
                 "aw": _j(auswahlwerte) if auswahlwerte else None, "r": referenz_auf, "art": merkmalsart})
    except IntegrityError as exc:
        raise ValidationFailedError(f"Merkmal {schluessel!r} gibt es schon oder der Schluessel ist ungueltig "
                                    "(klein, Buchstaben/Ziffern/_).") from exc
    return merkmal(db, tenant_id, mid)


def merkmal(db: Session, tenant_id: str, merkmal_id: str) -> dict[str, Any]:
    zeile = db.execute(text(_SQL_MERKMAL_EINS),
                       {"t": tenant_id, "m": merkmal_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Merkmal", merkmal_id)
    return dict(zeile)


def merkmale(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(_SQL_MERKMALE_ALLE),
                                        {"t": tenant_id}).mappings()]


# ------------------------------------------------------------------------------------------------ Vorlagen

def vorlage_anlegen(db: Session, tenant_id: str, *, warengruppe_id: str, bezeichnung: str, akteur: str,
                    merkmale_: list[dict[str, Any]] | None = None,
                    vorbelegungen: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Legt eine Vorlage mit Merkmalprofil (``merkmal``, ``regel``, ``pflicht``, ``wert``) und Vorbelegungen
    (``feld``, ``wert``, ``regel``) an."""
    vid = str(uuid.uuid4())
    try:
        with db.begin_nested():
            db.execute(text(
                "INSERT INTO domain_inventory.artikel_vorlagen (id, tenant_id, warengruppe_id, bezeichnung, angelegt_von) "
                "VALUES (:id, :t, :w, :b, :a)"),
                {"id": vid, "t": tenant_id, "w": warengruppe_id, "b": bezeichnung.strip(), "a": akteur})
    except IntegrityError as exc:
        raise ValidationFailedError(f"Vorlage {bezeichnung!r} gibt es schon, oder die Warengruppe fehlt.") from exc
    for i, eintrag in enumerate(merkmale_ or []):
        _vorlage_merkmal_setzen(db, tenant_id, vid, eintrag, reihenfolge=i)
    for eintrag in vorbelegungen or []:
        _vorbelegung_setzen(db, tenant_id, vid, eintrag)
    protokollieren(db, tenant_id, "vorlage", vid, "anlage", None,
                   {"bezeichnung": bezeichnung, "warengruppe_id": warengruppe_id}, akteur)
    return vorlage(db, tenant_id, vid)


def _vorlage_merkmal_setzen(db: Session, tenant_id: str, vorlage_id: str, eintrag: dict[str, Any],
                            reihenfolge: int) -> None:
    m = merkmal(db, tenant_id, eintrag["merkmal"])
    regel = eintrag.get("regel", "je_variante")
    if regel not in REGELN:
        raise ValidationFailedError(f"Unbekannte Regel {regel!r}. Erlaubt: {', '.join(REGELN)}")
    wert = referenz_pruefen(db, tenant_id, m, wert_pruefen(m, eintrag.get("wert")))
    if (regel == "je_variante") != (wert is None):
        raise ValidationFailedError(f"{m['bezeichnung']}: Regel {regel} " + (
            "traegt keinen Vorlagenwert." if regel == "je_variante" else "braucht einen Vorlagenwert."))
    db.execute(text(
        "INSERT INTO domain_inventory.vorlage_merkmale (tenant_id, vorlage_id, merkmal_id, regel, pflicht, wert, "
        "reihenfolge) VALUES (:t, :v, :m, :r, :p, CAST(:w AS jsonb), :o) ON CONFLICT (vorlage_id, merkmal_id) "
        "DO UPDATE SET regel = EXCLUDED.regel, pflicht = EXCLUDED.pflicht, wert = EXCLUDED.wert"),
        {"t": tenant_id, "v": vorlage_id, "m": m["id"], "r": regel,
         "p": bool(eintrag.get("pflicht")) or m["merkmalsart"] == "identitaet",
         "w": None if wert is None else _j(wert), "o": eintrag.get("reihenfolge", reihenfolge)})


def _vorbelegung_setzen(db: Session, tenant_id: str, vorlage_id: str, eintrag: dict[str, Any]) -> None:
    feld, regel = eintrag["feld"], eintrag.get("regel", "vorbelegt")
    if feld not in VORBELEGBARE_FELDER:
        raise ValidationFailedError(f"Feld {feld!r} ist nicht vorbelegbar. Erlaubt: {', '.join(VORBELEGBARE_FELDER)}")
    if regel not in ("fest", "vorbelegt"):
        raise ValidationFailedError("Vorbelegungen sind fest oder vorbelegt.")
    if eintrag.get("wert") is None or eintrag.get("wert") == "":
        raise ValidationFailedError(f"Vorbelegung {feld}: Wert fehlt.")
    if feld in _BOOL_FELDER and not isinstance(eintrag["wert"], bool):
        text_wert = str(eintrag["wert"]).strip().lower()
        if text_wert not in ("ja", "nein", "true", "false", "1", "0"):
            raise ValidationFailedError(f"Vorbelegung {feld}: ja oder nein erwartet.")
        eintrag = {**eintrag, "wert": text_wert in ("ja", "true", "1")}
    db.execute(text(
        "INSERT INTO domain_inventory.vorlage_vorbelegungen (tenant_id, vorlage_id, feld, wert, regel) "
        "VALUES (:t, :v, :f, CAST(:w AS jsonb), :r) ON CONFLICT (vorlage_id, feld) "
        "DO UPDATE SET wert = EXCLUDED.wert, regel = EXCLUDED.regel"),
        {"t": tenant_id, "v": vorlage_id, "f": feld, "w": _j(eintrag["wert"]), "r": regel})


def vorlage(db: Session, tenant_id: str, vorlage_id: str) -> dict[str, Any]:
    kopf = db.execute(text(_SQL_VORLAGE_EINS), {"t": tenant_id, "v": vorlage_id}).mappings().first()
    if kopf is None:
        raise EntityNotFoundError("Artikelvorlage", vorlage_id)
    p = {"t": tenant_id, "v": vorlage_id}
    return {**kopf, "merkmale": [dict(z) for z in db.execute(text(_SQL_VORLAGE_MERKMALE), p).mappings()],
            "vorbelegungen": [dict(z) for z in db.execute(text(_SQL_VORBELEGUNGEN), p).mappings()]}


def vorlagen(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(_SQL_VORLAGEN_ALLE), {"t": tenant_id}).mappings()]


def vorlage_aendern(db: Session, tenant_id: str, vorlage_id: str, akteur: str, *,
                    merkmale_: list[dict[str, Any]] | None = None,
                    vorbelegungen: list[dict[str, Any]] | None = None, grund: Optional[str] = None) -> dict[str, Any]:
    """Aendert Merkmalregeln/-werte und Vorbelegungen der Vorlage. Die Varianten bleiben unberuehrt, bis die
    Aenderung mit ``anwenden`` bestaetigt wird."""
    vorher = vorlage(db, tenant_id, vorlage_id)
    for eintrag in merkmale_ or []:
        _vorlage_merkmal_setzen(db, tenant_id, vorlage_id, eintrag, reihenfolge=len(vorher["merkmale"]))
    for eintrag in vorbelegungen or []:
        _vorbelegung_setzen(db, tenant_id, vorlage_id, eintrag)
    nachher = vorlage(db, tenant_id, vorlage_id)
    alt = {f"merkmal.{m['schluessel']}": [m["regel"], m["wert"]] for m in vorher["merkmale"]}
    alt |= {f"feld.{v['feld']}": [v["regel"], v["wert"]] for v in vorher["vorbelegungen"]}
    for m in nachher["merkmale"]:
        if alt.get(f"merkmal.{m['schluessel']}") != [m["regel"], m["wert"]]:
            protokollieren(db, tenant_id, "vorlage", vorlage_id, f"merkmal.{m['schluessel']}",
                           alt.get(f"merkmal.{m['schluessel']}"), [m["regel"], m["wert"]], akteur, grund=grund)
    for v in nachher["vorbelegungen"]:
        if alt.get(f"feld.{v['feld']}") != [v["regel"], v["wert"]]:
            protokollieren(db, tenant_id, "vorlage", vorlage_id, f"feld.{v['feld']}",
                           alt.get(f"feld.{v['feld']}"), [v["regel"], v["wert"]], akteur, grund=grund)
    return nachher


# ------------------------------------------------------------------------------------------------ Varianten

def merkmale_aus_text(zeilen: Optional[str]) -> dict[str, str]:
    """``schluessel=wert`` je Zeile (Maskeneingabe) als Merkmalwerte."""
    werte: dict[str, str] = {}
    for zeile in (zeilen or "").splitlines():
        if not zeile.strip():
            continue
        if "=" not in zeile:
            raise ValidationFailedError(f"Merkmalzeile {zeile.strip()!r}: erwartet schluessel=wert")
        schluessel, wert = zeile.split("=", 1)
        werte[schluessel.strip()] = wert.strip()
    return werte


def identitaet_schluessel(werte: dict[str, Any]) -> str:
    """SHA-256 ueber die Identitaetsmerkmale (Schluessel -> Wert, sortiert)."""
    return hashlib.sha256(_j({k: werte[k] for k in sorted(werte)}).encode("utf-8")).hexdigest()


def _identitaet(profil: list[dict[str, Any]], werte: dict[str, Any]) -> str:
    return identitaet_schluessel({m["schluessel"]: werte.get(m["schluessel"]) for m in profil
                                  if m["merkmalsart"] == "identitaet"})


def _feldwert(feld: str, wert: Any) -> Any:
    return bool(wert) if feld in _BOOL_FELDER else (None if wert is None else str(wert))


def variante_anlegen(db: Session, tenant_id: str, vorlage_id: str, *, artikelnummer: str, bezeichnung: str,
                     akteur: str, merkmalwerte: dict[str, Any] | None = None, felder: dict[str, Any] | None = None,
                     verkaufspreis: Optional[Decimal] = None) -> dict[str, Any]:
    """Legt eine Variante als Handelsartikel an. Feste Werte der Vorlage gelten und duerfen nicht abweichen,
    vorbelegte gelten, wenn nichts anderes kommt; je-Variante-Pflichtmerkmale (alle Identitaetsmerkmale) muessen
    gesetzt sein."""
    v = vorlage(db, tenant_id, vorlage_id)
    if not v["aktiv"]:
        raise ValidationFailedError(f"Vorlage {v['bezeichnung']} ist nicht aktiv.")
    eingabe = dict(merkmalwerte or {})
    unbekannt = set(eingabe) - {m["schluessel"] for m in v["merkmale"]}
    if unbekannt:
        raise ValidationFailedError(f"Merkmale nicht in der Vorlage: {', '.join(sorted(unbekannt))}")
    werte: dict[str, tuple[Any, str]] = {}
    for m in v["merkmale"]:
        gegeben = referenz_pruefen(db, tenant_id, m, wert_pruefen(m, eingabe.get(m["schluessel"])))
        if m["regel"] == "fest":
            if gegeben is not None and gegeben != m["wert"]:
                raise ValidationFailedError(f"{m['bezeichnung']} ist in der Vorlage fest {m['wert']!r}.")
            werte[m["schluessel"]] = (m["wert"], "vorlage")
        elif gegeben is not None:
            werte[m["schluessel"]] = (gegeben, "hand")
        elif m["regel"] == "vorbelegt":
            werte[m["schluessel"]] = (m["wert"], "vorlage")
        elif m["pflicht"]:
            raise ValidationFailedError(f"{m['bezeichnung']} fehlt (Pflicht je Variante).")
    feldwerte: dict[str, Any] = {}
    gegebene_felder = dict(felder or {})
    unbekannt = set(gegebene_felder) - set(VORBELEGBARE_FELDER)
    if unbekannt:
        raise ValidationFailedError(f"Felder nicht vorbelegbar: {', '.join(sorted(unbekannt))}")
    for vb in v["vorbelegungen"]:
        if vb["regel"] == "fest" and vb["feld"] in gegebene_felder and gegebene_felder[vb["feld"]] != vb["wert"]:
            raise ValidationFailedError(f"Feld {vb['feld']} ist in der Vorlage fest {vb['wert']!r}.")
        feldwerte[vb["feld"]] = vb["wert"]
    feldwerte |= {f: w for f, w in gegebene_felder.items() if w is not None}
    schluessel = _identitaet(v["merkmale"], {k: w for k, (w, _) in werte.items()})
    andere = db.execute(text(_SQL_VARIANTE_ZU_SCHLUESSEL),
                        {"t": tenant_id, "v": vorlage_id, "s": schluessel}).scalar()
    if andere:
        raise ValidationFailedError(f"Diese Merkmalskombination ist in der Vorlage schon vergeben: Artikel {andere}.")
    aid = str(uuid.uuid4())
    try:
        with db.begin_nested():
            db.execute(text(
                "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, warengruppe_id, "
                "vorlage_id, identitaet_schluessel, sales_price, is_active, created_at, updated_at) "
                "VALUES (:id, :t, :nr, :name, :wg, :v, :s, :vk, TRUE, now(), now())"),
                {"id": aid, "t": tenant_id, "nr": artikelnummer.strip(), "name": bezeichnung.strip(),
                 "wg": v["warengruppe_id"], "v": vorlage_id, "s": schluessel, "vk": verkaufspreis})
    except IntegrityError as exc:
        raise ValidationFailedError(f"Artikelnummer {artikelnummer} ist vergeben, oder die Kombination ist doppelt."
                                    ) from exc
    for feld, wert in feldwerte.items():
        db.execute(text(_SQL_FELD_SETZEN[feld]), {"t": tenant_id, "a": aid, "w": _feldwert(feld, wert)})
    profil = {m["schluessel"]: m for m in v["merkmale"]}
    for schl, (wert, quelle) in werte.items():
        db.execute(text(_SQL_WERT_SETZEN), {"t": tenant_id, "a": aid, "m": profil[schl]["merkmal_id"],
                                            "w": _j(wert), "q": quelle})
    protokollieren(db, tenant_id, "artikel", aid, "anlage", None,
                   {"artikelnummer": artikelnummer, "vorlage_id": vorlage_id,
                    "merkmale": {k: w for k, (w, _) in werte.items()}, "felder": feldwerte}, akteur, quelle="vorlage")
    return variante(db, tenant_id, aid)


def variante(db: Session, tenant_id: str, artikel_id: str) -> dict[str, Any]:
    zeile = db.execute(text(_SQL_FELDER_LESEN), {"t": tenant_id, "a": artikel_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Artikel", artikel_id)
    werte = {z["schluessel"]: z["wert"] for z in db.execute(text(_SQL_WERTE), {"t": tenant_id, "a": artikel_id})
             .mappings()}
    return {**zeile, "merkmale": werte}


def varianten(db: Session, tenant_id: str, vorlage_id: str) -> list[dict[str, Any]]:
    vorlage(db, tenant_id, vorlage_id)
    ergebnis = []
    for z in db.execute(text(_SQL_VARIANTEN), {"t": tenant_id, "v": vorlage_id}).mappings():
        werte = {w["schluessel"]: w["wert"] for w in db.execute(text(_SQL_WERTE), {"t": tenant_id, "a": z["id"]})
                 .mappings()}
        ergebnis.append({**z, "merkmale": werte})
    return ergebnis


def merkmalwert_setzen(db: Session, tenant_id: str, artikel_id: str, schluessel: str, wert: Any, akteur: str, *,
                       quelle: str = "hand", grund: Optional[str] = None) -> dict[str, Any]:
    """Setzt einen Merkmalwert; bei einer Variante gelten die Regeln der Vorlage und die Eindeutigkeit der
    Identitaetskombination."""
    art = variante(db, tenant_id, artikel_id)
    m = merkmal(db, tenant_id, schluessel)
    neu = referenz_pruefen(db, tenant_id, m, wert_pruefen(m, wert))
    if art["vorlage_id"]:
        profil = {p["schluessel"]: p for p in vorlage(db, tenant_id, art["vorlage_id"])["merkmale"]}
        regel = profil.get(schluessel)
        if regel is None:
            raise ValidationFailedError(f"Merkmal {schluessel} gehoert nicht zur Vorlage dieses Artikels.")
        if regel["regel"] == "fest" and quelle != "vorlage":
            raise ValidationFailedError(f"{m['bezeichnung']} ist in der Vorlage fest; aendern nur ueber die Vorlage.")
        if neu is None and regel["pflicht"]:
            raise ValidationFailedError(f"{m['bezeichnung']} ist Pflicht.")
    alt = art["merkmale"].get(schluessel)
    if alt == neu:
        return art
    neuer_schluessel = None
    if art["vorlage_id"] and m["merkmalsart"] == "identitaet":
        neuer_schluessel = _identitaet(list(profil.values()), {**art["merkmale"], schluessel: neu})
        andere = db.execute(text(_SQL_VARIANTE_ZU_SCHLUESSEL),
                            {"t": tenant_id, "v": art["vorlage_id"], "s": neuer_schluessel}).scalar()
        if andere and andere != art["article_number"]:
            raise ValidationFailedError(f"Diese Merkmalskombination ist in der Vorlage schon vergeben: Artikel {andere}.")
    if neu is None:
        db.execute(text("DELETE FROM domain_inventory.artikel_merkmalwerte WHERE tenant_id = :t AND artikel_id = :a "
                        "AND merkmal_id = :m"), {"t": tenant_id, "a": artikel_id, "m": m["id"]})
    else:
        db.execute(text(_SQL_WERT_SETZEN), {"t": tenant_id, "a": artikel_id, "m": m["id"], "w": _j(neu), "q": quelle})
    if neuer_schluessel:
        db.execute(text(_SQL_IDENTITAET), {"t": tenant_id, "a": artikel_id, "s": neuer_schluessel})
    protokollieren(db, tenant_id, "artikel", artikel_id, f"merkmal.{schluessel}", alt, neu, akteur,
                   quelle=quelle, grund=grund)
    return variante(db, tenant_id, artikel_id)


# ------------------------------------------------------------------------------------------------ Vorlage anwenden

def anwenden_vorschau(db: Session, tenant_id: str, vorlage_id: str) -> list[dict[str, Any]]:
    """Was ``anwenden`` aendern wuerde: je Variante und Feld der Ist- und der Sollwert aus festen Regeln."""
    v = vorlage(db, tenant_id, vorlage_id)
    fest_m = [m for m in v["merkmale"] if m["regel"] == "fest"]
    fest_f = [f for f in v["vorbelegungen"] if f["regel"] == "fest"]
    aenderungen = []
    for art in varianten(db, tenant_id, vorlage_id):
        for m in fest_m:
            if art["merkmale"].get(m["schluessel"]) != m["wert"]:
                aenderungen.append({"id": f"{art['id']}:merkmal.{m['schluessel']}", "artikel_id": art["id"],
                                    "artikelnummer": art["article_number"], "feld": f"merkmal.{m['schluessel']}",
                                    "ist": art["merkmale"].get(m["schluessel"]), "soll": m["wert"]})
        for f in fest_f:
            if _feldwert(f["feld"], art[f["feld"]]) != _feldwert(f["feld"], f["wert"]):
                aenderungen.append({"id": f"{art['id']}:feld.{f['feld']}", "artikel_id": art["id"],
                                    "artikelnummer": art["article_number"], "feld": f"feld.{f['feld']}",
                                    "ist": art[f["feld"]], "soll": f["wert"]})
    return aenderungen


def anwenden(db: Session, tenant_id: str, vorlage_id: str, akteur: str, *, erwartet: int,
             grund: Optional[str] = None) -> list[dict[str, Any]]:
    """Setzt die festen Werte der Vorlage in ihren Varianten. ``erwartet`` ist die Zahl der Aenderungen aus der
    Vorschau, die bestaetigt wurde: weicht sie ab, hat sich inzwischen etwas geaendert, und nichts wird gesetzt."""
    vorschau = anwenden_vorschau(db, tenant_id, vorlage_id)
    if len(vorschau) != erwartet:
        raise ValidationFailedError(f"Die Vorschau hat sich geaendert ({len(vorschau)} statt {erwartet} Aenderungen); "
                                    "bitte erneut pruefen.")
    for a in vorschau:
        art, feld = a["feld"].split(".", 1)
        if art == "merkmal":
            merkmalwert_setzen(db, tenant_id, a["artikel_id"], feld, a["soll"], akteur, quelle="vorlage",
                               grund=grund)
        else:
            db.execute(text(_SQL_FELD_SETZEN[feld]),
                       {"t": tenant_id, "a": a["artikel_id"], "w": _feldwert(feld, a["soll"])})
            protokollieren(db, tenant_id, "artikel", a["artikel_id"], f"feld.{feld}", a["ist"], a["soll"], akteur,
                           quelle="vorlage", grund=grund)
    return vorschau
