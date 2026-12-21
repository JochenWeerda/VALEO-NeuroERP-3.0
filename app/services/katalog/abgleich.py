"""Katalogabgleich: Dublettenpruefung, Aenderungsvorschau, Uebernahme mit Feldherkunft (ADR Punkte 21, 22, 28, 30; K3b).

Ablauf je Katalogeintrag:

1. **Dublettenpruefung** (``kandidaten``): Artikel mit derselben GTIN, BVL-Kennnummer, STV-Code oder Herstellernummer
   (``artikel_kennungen``, *eindeutig*), mit derselben normalisierten Bezeichnung (*moeglich*) oder schon aus diesem
   Eintrag uebernommen (*zugeordnet*).
2. **Aenderungsvorschau** (``vorschau``): je Zielfeld Ist, Soll und Aktion:

   * ``setzen`` - Feld ist leer oder stammt aus dem Katalog und wurde seither nicht von Hand geaendert;
   * ``vorschlag`` - kaufmaennisches Feld (Bezeichnung, Beschreibung), von Hand gepflegter Wert oder ein Wechsel der
     BVL-Kennnummer/des STV-Codes: kommt in den Pruefkorb, wird nie still ueberschrieben (Punkt 22);
   * ``vorrang`` - eine Quelle mit hoeherem Feldvorrang haelt das Feld (BVL fuer Zulassung, BSA fuer Sortenidentitaet,
     Hersteller fuer Gebinde und Produktmerkmale; Punkt 30);
   * ``gleich`` - Wert stimmt schon; die Herkunft wird bei der Uebernahme festgehalten;
   * ``hinweis`` - nicht uebernehmbar (kein Merkmal angelegt, Vorlage fest, GTIN gehoert einem anderen Artikel,
     abgelehnter Vorschlag).
3. **Uebernahme** (``uebernehmen``) nur mit der bestaetigten Zahl der Aenderungen (``setzen`` + ``vorschlag``): weicht
   sie ab, hat sich inzwischen etwas geaendert, und nichts wird geschrieben.

Preise uebernimmt die Mandantenpreisliste (K3c), nicht dieser Abgleich.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services import artikel_kennungen, artikel_vorlagen
from app.services.artikel_protokoll import protokollieren
from app.services.katalog import register

# Feldbezogener Quellenvorrang (Punkt 30): vorne steht die massgebliche Quelle. Nicht genannte Quellen haben den
# niedrigsten Rang; gleicher Rang darf fortschreiben.
_SORTE = ("bsa_sortenzulassung", "bsa_sorten", "eu_sorten", "stv_vertragssorten", "hersteller_liste")
_PRODUKT = ("hersteller_liste", "lieferant_preisliste", "gs1_gdsn")
VORRANG: dict[str, tuple[str, ...]] = {
    "kennung.bvl_kennnummer": ("bvl_psm",),
    "merkmal.zulassungsende": ("bvl_psm",),
    "merkmal.wirkstoffe": ("bvl_psm", "hersteller_liste"),
    "merkmal.wirkstoffgehalte": ("bvl_psm", "hersteller_liste"),
    "merkmal.formulierung": ("bvl_psm", "hersteller_liste"),
    "merkmal.sorte": _SORTE,
    "merkmal.fruchtart": _SORTE,
    "merkmal.zuechter": ("bsa_sortenschutz",) + _SORTE,
    "kennung.stv_zahlencode": ("stv_vertragssorten",),
    "kennung.gtin": _PRODUKT,
    "kennung.herstellernummer": _PRODUKT,
    "merkmal.gebinde_menge": _PRODUKT,
    "merkmal.gebinde_einheit": _PRODUKT,
    "merkmal.verpackungseinheit": _PRODUKT,
    "merkmal.koerner_je_eh": _PRODUKT,
    "merkmal.beizung": _PRODUKT,
}

# Katalogfeld -> Artikelfeld. Kaufmaennische Felder werden nur vorgeschlagen.
KAUFMAENNISCH = {"bezeichnung": ("feld.name", "name"), "beschreibung": ("feld.description", "description")}
KENNUNGEN = {"gtin": "gtin", "zulassungsnummer": "bvl_kennnummer", "stv_code": "stv_zahlencode",
             "hersteller_nr": "herstellernummer"}
EINMALIG = {"bvl_kennnummer", "stv_zahlencode"}  # eine aktive je Artikel; ein Wechsel ist ein Vorschlag
OHNE_ZIEL = {"externe_id", "gueltig_bis", "warengruppe", "wirtschaftsjahr", "sdb_url", "gebinde", "preis",
             "waehrung", "preiseinheit", "gueltig_ab", "staffel_ab", "z_lizenzgebuehr", "handelsbezeichnung",
             "abgelaufen", "merkmale", "gdsn"}
AENDERND = ("setzen", "vorschlag")

_SQL_EINTRAG = (
    "SELECT e.id, e.quelle, e.dateiquelle_id, e.eintragstyp, e.externe_id, e.bezeichnung, e.daten, e.gueltig_bis, "
    "e.status, e.synthetisch, l.quelle_stand FROM domain_shared.katalog_eintraege e "
    "LEFT JOIN domain_shared.katalog_importlaeufe l ON l.id = e.letzter_lauf_id AND l.tenant_id = e.tenant_id "
    "WHERE e.tenant_id = :t AND e.id = :id")
_AKTIV = "(k.gueltig_ab IS NULL OR k.gueltig_ab <= CURRENT_DATE) AND (k.gueltig_bis IS NULL OR k.gueltig_bis >= CURRENT_DATE)"
_SQL_KENNUNG_TREFFER = (
    "SELECT k.artikel_id, k.typ, a.article_number, a.name FROM domain_inventory.artikel_kennungen k "
    "JOIN domain_inventory.articles a ON a.id = k.artikel_id AND a.tenant_id = k.tenant_id "
    "WHERE k.tenant_id = :t AND k.typ = :typ AND k.code = :c AND " + _AKTIV)
_NORM_SQL = "btrim(regexp_replace(lower(a.name), '[^a-z0-9]+', ' ', 'g'))"
_SQL_NAME_TREFFER = ("SELECT a.id AS artikel_id, a.article_number, a.name FROM domain_inventory.articles a "
                     "WHERE a.tenant_id = :t AND " + _NORM_SQL + " = :n LIMIT 20")
_SQL_ZUGEORDNET = (
    "SELECT DISTINCT h.artikel_id, a.article_number, a.name FROM domain_inventory.artikel_feldherkunft h "
    "JOIN domain_inventory.articles a ON a.id = h.artikel_id AND a.tenant_id = h.tenant_id "
    "WHERE h.tenant_id = :t AND h.katalog_eintrag_id = :e")
_SQL_ARTIKEL = ("SELECT id, article_number, name, description, vorlage_id FROM domain_inventory.articles "
                "WHERE tenant_id = :t AND id = :a")
_SQL_ARTIKEL_NR = "SELECT id FROM domain_inventory.articles WHERE tenant_id = :t AND article_number = :n"
_SQL_HERKUNFT = ("SELECT feld, quelle, wert FROM domain_inventory.artikel_feldherkunft "
                 "WHERE tenant_id = :t AND artikel_id = :a")
_SQL_KENNUNGEN_ARTIKEL = ("SELECT k.id, k.typ, k.code FROM domain_inventory.artikel_kennungen k "
                          "WHERE k.tenant_id = :t AND k.artikel_id = :a AND " + _AKTIV)
_SQL_GTIN_FREMD = ("SELECT a.article_number FROM domain_inventory.artikel_kennungen k "
                   "JOIN domain_inventory.articles a ON a.id = k.artikel_id AND a.tenant_id = k.tenant_id "
                   "WHERE k.tenant_id = :t AND k.typ = 'gtin' AND k.code = :c AND k.artikel_id <> :a")
_SQL_ABGELEHNT = ("SELECT 1 FROM domain_inventory.artikel_aenderungsvorschlaege WHERE tenant_id = :t "
                  "AND artikel_id = :a AND feld = :f AND quelle = :q AND status = 'abgelehnt' "
                  "AND soll = CAST(:soll AS jsonb) LIMIT 1")
_SQL_HERKUNFT_SETZEN = (
    "INSERT INTO domain_inventory.artikel_feldherkunft (tenant_id, artikel_id, feld, quelle, dateiquelle_id, "
    "katalog_eintrag_id, externe_id, quelle_stand, wert, synthetisch, uebernommen_von) VALUES (:t, :a, :f, :q, :dq, "
    ":e, :x, :st, CAST(:w AS jsonb), :syn, :von) ON CONFLICT ON CONSTRAINT pk_artikel_feldherkunft DO UPDATE SET "
    "quelle = EXCLUDED.quelle, dateiquelle_id = EXCLUDED.dateiquelle_id, katalog_eintrag_id = "
    "EXCLUDED.katalog_eintrag_id, externe_id = EXCLUDED.externe_id, quelle_stand = EXCLUDED.quelle_stand, "
    "wert = EXCLUDED.wert, synthetisch = EXCLUDED.synthetisch, uebernommen_von = EXCLUDED.uebernommen_von, "
    "uebernommen_am = now()")
_SQL_VORSCHLAG_SETZEN = (
    "INSERT INTO domain_inventory.artikel_aenderungsvorschlaege (tenant_id, artikel_id, feld, ist, soll, grund, "
    "quelle, katalog_eintrag_id, externe_id, quelle_stand) VALUES (:t, :a, :f, CAST(:ist AS jsonb), "
    "CAST(:soll AS jsonb), :g, :q, :e, :x, :st) ON CONFLICT (tenant_id, artikel_id, feld, quelle) "
    "WHERE status = 'offen' DO UPDATE SET ist = EXCLUDED.ist, soll = EXCLUDED.soll, grund = EXCLUDED.grund, "
    "katalog_eintrag_id = EXCLUDED.katalog_eintrag_id, externe_id = EXCLUDED.externe_id, "
    "quelle_stand = EXCLUDED.quelle_stand, angelegt_am = now()")
_VORSCHLAG_SPALTEN = ("v.id, v.artikel_id, a.article_number AS artikelnummer, a.name AS artikel, v.feld, v.ist, "
                      "v.soll, v.grund, v.quelle, q.bezeichnung AS quelle_bezeichnung, v.katalog_eintrag_id, "
                      "v.externe_id, v.quelle_stand, v.status, v.angelegt_am, v.entschieden_von, v.entschieden_am, "
                      "v.bemerkung")
_SQL_VORSCHLAEGE = (
    "SELECT " + _VORSCHLAG_SPALTEN + " FROM domain_inventory.artikel_aenderungsvorschlaege v "
    "JOIN domain_inventory.articles a ON a.id = v.artikel_id AND a.tenant_id = v.tenant_id "
    "JOIN domain_shared.katalog_quellen q ON q.schluessel = v.quelle WHERE v.tenant_id = :t "
    "AND (CAST(:st AS text) IS NULL OR v.status = :st) AND (CAST(:a AS text) IS NULL OR v.artikel_id = :a) "
    "ORDER BY v.angelegt_am DESC, v.id LIMIT :l")
_SQL_VORSCHLAG = ("SELECT " + _VORSCHLAG_SPALTEN + " FROM domain_inventory.artikel_aenderungsvorschlaege v "
                  "JOIN domain_inventory.articles a ON a.id = v.artikel_id AND a.tenant_id = v.tenant_id "
                  "JOIN domain_shared.katalog_quellen q ON q.schluessel = v.quelle "
                  "WHERE v.tenant_id = :t AND v.id = :id")
_SQL_VORSCHLAG_ENTSCHEIDEN = (
    "UPDATE domain_inventory.artikel_aenderungsvorschlaege SET status = :st, entschieden_von = :von, "
    "entschieden_am = now(), bemerkung = :b WHERE tenant_id = :t AND id = :id AND status = 'offen'")
_SQL_ABGLEICH_EINTRAEGE = (
    "SELECT e.id FROM domain_shared.katalog_eintraege e WHERE e.tenant_id = :t AND e.status <> 'entfallen' "
    "AND e.eintragstyp <> 'preis' AND (CAST(:q AS text) IS NULL OR e.quelle = :q) "
    "AND (CAST(:dq AS text) IS NULL OR e.dateiquelle_id = :dq) ORDER BY e.bezeichnung, e.id LIMIT :l")
_SQL_FELD_SETZEN = {
    "name": "UPDATE domain_inventory.articles SET name = :w WHERE tenant_id = :t AND id = :a",
    "description": "UPDATE domain_inventory.articles SET description = :w WHERE tenant_id = :t AND id = :a",
}
_SQL_OFFENE_JE_EINTRAG = ("SELECT count(*) FROM domain_inventory.artikel_aenderungsvorschlaege "
                          "WHERE tenant_id = :t AND katalog_eintrag_id = :e AND status = 'offen'")


def normalisiert(bezeichnung: Optional[str]) -> str:
    """Bezeichnung fuer den Namensvergleich: klein, nur Buchstaben und Ziffern (ASCII), Einzelleerzeichen."""
    return re.sub(r"[^a-z0-9]+", " ", (bezeichnung or "").lower()).strip()


def _j(wert: Any) -> str:
    return json.dumps(wert, ensure_ascii=False, sort_keys=True, default=str)


def _rang(feld: str, quelle: str) -> int:
    reihe = VORRANG.get(feld, ())
    return reihe.index(quelle) if quelle in reihe else len(reihe)


def eintrag(db: Session, tenant_id: str, eintrag_id: str) -> dict[str, Any]:
    z = db.execute(text(_SQL_EINTRAG), {"t": tenant_id, "id": eintrag_id}).mappings().first()
    if z is None:
        raise EntityNotFoundError("Katalogeintrag", eintrag_id)
    return dict(z)


def _codes(e: dict[str, Any]) -> list[tuple[str, str]]:
    """Kennungen des Eintrags als (Typ, Code). Bei der BVL ist die externe Nummer die Kennnummer."""
    daten = e["daten"] or {}
    codes = [(typ, str(daten[feld]).strip()) for feld, typ in KENNUNGEN.items() if daten.get(feld)]
    if e["quelle"] == "bvl_psm" and not daten.get("zulassungsnummer"):
        codes.append(("bvl_kennnummer", e["externe_id"]))
    return codes


def kandidaten(db: Session, tenant_id: str, eintrag_id: str) -> list[dict[str, Any]]:
    """Dublettenpruefung: vorhandene Artikel zum Katalogeintrag, sicherste zuerst."""
    e = eintrag(db, tenant_id, eintrag_id)
    gefunden: dict[str, dict[str, Any]] = {}

    def treffer(z: Any, grund: str, sicherheit: str) -> None:
        k = gefunden.setdefault(z["artikel_id"], {"artikel_id": z["artikel_id"], "artikelnummer": z["article_number"],
                                                  "bezeichnung": z["name"], "treffer": [], "sicherheit": sicherheit})
        k["treffer"].append(grund)
        if _SICHER.index(sicherheit) < _SICHER.index(k["sicherheit"]):
            k["sicherheit"] = sicherheit

    for z in db.execute(text(_SQL_ZUGEORDNET), {"t": tenant_id, "e": eintrag_id}).mappings():
        treffer(z, "schon aus diesem Eintrag uebernommen", "zugeordnet")
    for typ, code in _codes(e):
        for z in db.execute(text(_SQL_KENNUNG_TREFFER), {"t": tenant_id, "typ": typ, "c": code}).mappings():
            treffer(z, f"{artikel_kennungen.TYP_ANZEIGE[typ]} {code}", "eindeutig")
    norm = normalisiert(e["bezeichnung"])
    if norm:
        for z in db.execute(text(_SQL_NAME_TREFFER), {"t": tenant_id, "n": norm}).mappings():
            treffer(z, "gleiche Bezeichnung", "moeglich")
    return sorted(gefunden.values(), key=lambda k: (_SICHER.index(k["sicherheit"]), k["artikelnummer"] or ""))


_SICHER = ("zugeordnet", "eindeutig", "moeglich")


def _ziel(db: Session, tenant_id: str, artikel_id: str) -> dict[str, Any]:
    art = db.execute(text(_SQL_ARTIKEL), {"t": tenant_id, "a": artikel_id}).mappings().first()
    if art is None:
        raise EntityNotFoundError("Artikel", artikel_id)
    return dict(art)


def _soll_werte(e: dict[str, Any]) -> dict[str, Any]:
    """Zielfeld -> Sollwert aus dem Eintrag."""
    daten = dict(e["daten"] or {})
    soll: dict[str, Any] = {}
    for feld, (ziel, _spalte) in KAUFMAENNISCH.items():
        wert = e["bezeichnung"] if feld == "bezeichnung" else daten.get(feld)
        if wert not in (None, ""):
            soll[ziel] = wert
    for typ, code in _codes(e):
        soll[f"kennung.{typ}"] = code
    if e["quelle"] == "bvl_psm":
        if e["gueltig_bis"] is not None:
            soll["merkmal.zulassungsende"] = e["gueltig_bis"].isoformat()
        return soll  # BVL-Rohdaten tragen keine weiteren Zielfelder
    for feld, wert in daten.items():
        if feld in OHNE_ZIEL or feld in KENNUNGEN or feld in KAUFMAENNISCH or wert in (None, "", []):
            continue
        soll[f"merkmal.{feld}"] = wert
    for feld, wert in (daten.get("merkmale") or {}).items():
        if wert not in (None, ""):
            soll[f"merkmal.{feld}"] = wert
    return soll


def _merkmal_aktion(db: Session, tenant_id: str, art: dict[str, Any], profil: dict[str, Any], schluessel: str,
                    soll: Any) -> tuple[Any, Optional[str], Optional[str]]:
    """(normalisierter Sollwert, Hinweis, Vorschlagsgrund) fuer ein Merkmal."""
    try:
        m = artikel_vorlagen.merkmal(db, tenant_id, schluessel)
    except EntityNotFoundError:
        return soll, f"Merkmal {schluessel} ist im Mandanten nicht angelegt", None
    if isinstance(soll, list) and m["datentyp"] == "text":
        soll = "; ".join(map(str, soll))
    try:
        soll = artikel_vorlagen.referenz_pruefen(db, tenant_id, m, artikel_vorlagen.wert_pruefen(m, soll))
    except ValidationFailedError as exc:
        return soll, str(exc), None
    if art["vorlage_id"]:
        regel = profil.get(schluessel)
        if regel is None:
            return soll, f"Merkmal {schluessel} gehoert nicht zur Vorlage des Artikels", None
        if regel["regel"] == "fest":
            return soll, f"{m['bezeichnung']} ist in der Vorlage fest", None
        if m["merkmalsart"] == "identitaet":
            return soll, None, "Identitaetsmerkmal einer Variante"
    return soll, None, None


def vorschau(db: Session, tenant_id: str, eintrag_id: str, artikel_id: str) -> list[dict[str, Any]]:
    """Aenderungsvorschau: was ``uebernehmen`` am Artikel aendern wuerde (schreibt nichts)."""
    e = eintrag(db, tenant_id, eintrag_id)
    if e["eintragstyp"] == "preis":
        raise ValidationFailedError("Preiseintraege uebernimmt die Mandantenpreisliste, nicht der Artikelabgleich.")
    if e["status"] == "entfallen":
        raise ValidationFailedError("Der Katalogeintrag ist entfallen und wird nicht mehr uebernommen.")
    art = _ziel(db, tenant_id, artikel_id)
    werte = artikel_vorlagen.variante(db, tenant_id, artikel_id)["merkmale"]
    profil = ({p["schluessel"]: p for p in artikel_vorlagen.vorlage(db, tenant_id, art["vorlage_id"])["merkmale"]}
              if art["vorlage_id"] else {})
    herkunft = {z["feld"]: z for z in db.execute(text(_SQL_HERKUNFT), {"t": tenant_id, "a": artikel_id}).mappings()}
    kennungen: dict[str, list[str]] = {}
    for z in db.execute(text(_SQL_KENNUNGEN_ARTIKEL), {"t": tenant_id, "a": artikel_id}).mappings():
        kennungen.setdefault(z["typ"], []).append(z["code"])

    zeilen = []
    for feld, soll in sorted(_soll_werte(e).items()):
        art_feld, name = feld.split(".", 1)
        hinweis = vorschlag = None
        if art_feld == "feld":
            ist = art[KAUFMAENNISCH["bezeichnung" if name == "name" else "beschreibung"][1]]
            vorschlag = "kaufmaennisches Feld"
        elif art_feld == "kennung":
            vorhanden = kennungen.get(name, [])
            ist = vorhanden[0] if len(vorhanden) == 1 else (vorhanden or None)
            if soll in vorhanden:
                ist = soll
            elif name == "gtin" and db.execute(text(_SQL_GTIN_FREMD),
                                                {"t": tenant_id, "c": soll, "a": artikel_id}).first():
                hinweis = "GTIN gehoert einem anderen Artikel (Dublette pruefen)"
            elif name in EINMALIG and vorhanden:
                vorschlag = "Kennung wechselt (neue Generation oder anderer Code)"
        else:
            ist = werte.get(name)
            soll, hinweis, vorschlag = _merkmal_aktion(db, tenant_id, art, profil, name, soll)
        h = herkunft.get(feld)
        if ist == soll:
            aktion, grund = "gleich", None
        elif hinweis:
            aktion, grund = "hinweis", hinweis
        elif h is not None and _rang(feld, h["quelle"]) < _rang(feld, e["quelle"]):
            aktion, grund = "vorrang", f"Quelle {h['quelle']} hat fuer dieses Feld Vorrang"
        elif vorschlag:
            aktion, grund = "vorschlag", vorschlag
        elif ist in (None, []) or art_feld == "kennung" or (h is not None and h["wert"] == ist):
            aktion, grund = "setzen", None
        else:
            aktion, grund = "vorschlag", "von Hand gepflegt"
        if aktion == "vorschlag" and db.execute(text(_SQL_ABGELEHNT), {"t": tenant_id, "a": artikel_id, "f": feld,
                                                                       "q": e["quelle"], "soll": _j(soll)}).first():
            aktion, grund = "hinweis", "Vorschlag wurde schon abgelehnt"
        zeilen.append({"id": feld, "feld": feld, "ist": ist, "soll": soll, "aktion": aktion, "grund": grund})
    return zeilen


def zielartikel(db: Session, tenant_id: str, eintrag_id: str, artikel_id: Optional[str],
                artikelnummer: Optional[str]) -> str:
    if artikel_id:
        return artikel_id
    if artikelnummer and artikelnummer.strip():
        gefunden = db.execute(text(_SQL_ARTIKEL_NR), {"t": tenant_id, "n": artikelnummer.strip()}).scalar()
        if gefunden is None:
            raise EntityNotFoundError("Artikel", artikelnummer)
        return gefunden
    sicher = [k for k in kandidaten(db, tenant_id, eintrag_id) if k["sicherheit"] in ("zugeordnet", "eindeutig")]
    if len({k["artikel_id"] for k in sicher}) != 1:
        raise ValidationFailedError("Kein eindeutiger Artikel zu diesem Katalogeintrag; bitte die Artikelnummer angeben.")
    return sicher[0]["artikel_id"]


def _kennung_setzen(db: Session, tenant_id: str, artikel_id: str, typ: str, code: str, akteur: str,
                    bemerkung: str) -> None:
    if typ in EINMALIG:
        for z in db.execute(text(_SQL_KENNUNGEN_ARTIKEL), {"t": tenant_id, "a": artikel_id}).mappings():
            if z["typ"] == typ and z["code"] != code:
                artikel_kennungen.beenden(db, tenant_id, z["id"])
    artikel_kennungen.anlegen(db, tenant_id, artikel_id, typ, code, akteur, bemerkung=bemerkung)
    protokollieren(db, tenant_id, "artikel", artikel_id, f"kennung.{typ}", None, code, akteur, quelle="katalog",
                   grund=bemerkung)


def _feld_setzen(db: Session, tenant_id: str, artikel_id: str, feld: str, ist: Any, soll: Any, akteur: str,
                 grund: str) -> None:
    art_feld, name = feld.split(".", 1)
    if art_feld == "merkmal":
        artikel_vorlagen.merkmalwert_setzen(db, tenant_id, artikel_id, name, soll, akteur, quelle="katalog",
                                            grund=grund)
    elif art_feld == "kennung":
        _kennung_setzen(db, tenant_id, artikel_id, name, str(soll), akteur, grund)
    else:
        db.execute(text(_SQL_FELD_SETZEN[name]), {"w": soll, "t": tenant_id, "a": artikel_id})
        protokollieren(db, tenant_id, "artikel", artikel_id, feld, ist, soll, akteur, quelle="katalog", grund=grund)


def _herkunft_setzen(db: Session, tenant_id: str, artikel_id: str, feld: str, wert: Any, e: dict[str, Any],
                     akteur: str) -> None:
    db.execute(text(_SQL_HERKUNFT_SETZEN), {
        "t": tenant_id, "a": artikel_id, "f": feld, "q": e["quelle"], "dq": e["dateiquelle_id"], "e": e["id"],
        "x": e["externe_id"], "st": e["quelle_stand"], "w": _j(wert), "syn": e["synthetisch"], "von": akteur})


def uebernehmen(db: Session, tenant_id: str, eintrag_id: str, akteur: str, *, erwartet: int,
                artikel_id: Optional[str] = None, artikelnummer: Optional[str] = None) -> dict[str, Any]:
    """Uebernimmt den Eintrag in einen Artikel: ``setzen`` schreibt mit Feldherkunft, ``vorschlag`` geht in den
    Pruefkorb, ``gleich`` haelt die Herkunft fest. ``erwartet`` ist die Zahl der Aenderungen der bestaetigten
    Vorschau."""
    e = eintrag(db, tenant_id, eintrag_id)
    if not e["synthetisch"] and not register.ist_freigeschaltet(db, tenant_id, e["quelle"]):
        raise ValidationFailedError(f"Die Quelle {e['quelle']} ist fuer diesen Mandanten nicht (mehr) freigeschaltet.")
    ziel = zielartikel(db, tenant_id, eintrag_id, artikel_id, artikelnummer)
    zeilen = vorschau(db, tenant_id, eintrag_id, ziel)
    aendernd = [z for z in zeilen if z["aktion"] in AENDERND]
    if len(aendernd) != erwartet:
        raise ValidationFailedError(f"Die Vorschau hat sich geaendert ({len(aendernd)} statt {erwartet} Aenderungen); "
                                    "bitte erneut pruefen.")
    grund = f"Katalog {e['quelle']} {e['externe_id']}" + (f", Stand {e['quelle_stand']}" if e["quelle_stand"] else "")
    for z in zeilen:
        if z["aktion"] == "setzen":
            _feld_setzen(db, tenant_id, ziel, z["feld"], z["ist"], z["soll"], akteur, grund)
            _herkunft_setzen(db, tenant_id, ziel, z["feld"], z["soll"], e, akteur)
        elif z["aktion"] == "gleich" and not z["feld"].startswith("feld."):
            _herkunft_setzen(db, tenant_id, ziel, z["feld"], z["soll"], e, akteur)
        elif z["aktion"] == "vorschlag":
            db.execute(text(_SQL_VORSCHLAG_SETZEN), {
                "t": tenant_id, "a": ziel, "f": z["feld"], "ist": _j(z["ist"]), "soll": _j(z["soll"]),
                "g": z["grund"], "q": e["quelle"], "e": e["id"], "x": e["externe_id"], "st": e["quelle_stand"]})
    zaehler = {a: sum(1 for z in zeilen if z["aktion"] == a) for a in ("setzen", "vorschlag", "gleich", "vorrang",
                                                                         "hinweis")}
    return {"artikel_id": ziel, "eintrag_id": eintrag_id, **{f"anzahl_{a}": n for a, n in zaehler.items()},
            "aenderungen": zeilen}


# ------------------------------------------------------------------------------------------------ Arbeitsliste

def arbeitsliste(db: Session, tenant_id: str, quelle: Optional[str] = None, dateiquelle_id: Optional[str] = None,
                 limit: int = 50) -> list[dict[str, Any]]:
    """Je Katalogeintrag der beste Kandidat und, wenn er sicher ist, die Zahl der Aenderungen laut Vorschau."""
    zeilen = []
    for eid in db.execute(text(_SQL_ABGLEICH_EINTRAEGE),
                          {"t": tenant_id, "q": quelle, "dq": dateiquelle_id, "l": limit}).scalars():
        e = eintrag(db, tenant_id, eid)
        kand = kandidaten(db, tenant_id, eid)
        bester = kand[0] if kand else None
        aenderungen = None
        if bester and bester["sicherheit"] != "moeglich":
            aenderungen = sum(1 for z in vorschau(db, tenant_id, eid, bester["artikel_id"]) if z["aktion"] in AENDERND)
        zeilen.append({
            "id": eid, "quelle": e["quelle"], "eintragstyp": e["eintragstyp"], "externe_id": e["externe_id"],
            "bezeichnung": e["bezeichnung"], "status": e["status"], "synthetisch": e["synthetisch"],
            "artikelnummer": bester["artikelnummer"] if bester else None,
            "artikel": bester["bezeichnung"] if bester else None,
            "sicherheit": bester["sicherheit"] if bester else "neu",
            "treffer": "; ".join(bester["treffer"]) if bester else None,
            "anzahl_kandidaten": len(kand), "anzahl_aenderungen": aenderungen,
            "offene_vorschlaege": db.execute(text(_SQL_OFFENE_JE_EINTRAG), {"t": tenant_id, "e": eid}).scalar_one(),
        })
    return zeilen


# ------------------------------------------------------------------------------------------------ Pruefkorb

def vorschlaege(db: Session, tenant_id: str, status: Optional[str] = "offen", artikel_id: Optional[str] = None,
                limit: int = 100) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(_SQL_VORSCHLAEGE),
                                        {"t": tenant_id, "st": status, "a": artikel_id, "l": limit}).mappings()]


def _vorschlag(db: Session, tenant_id: str, vorschlag_id: str) -> dict[str, Any]:
    z = db.execute(text(_SQL_VORSCHLAG), {"t": tenant_id, "id": vorschlag_id}).mappings().first()
    if z is None:
        raise EntityNotFoundError("Aenderungsvorschlag", vorschlag_id)
    if z["status"] != "offen":
        raise ValidationFailedError("Der Vorschlag ist schon entschieden.")
    return dict(z)


def vorschlag_uebernehmen(db: Session, tenant_id: str, vorschlag_id: str, akteur: str,
                          bemerkung: Optional[str] = None) -> dict[str, Any]:
    """Ein Mensch uebernimmt den Vorschlag: das Feld wird gesetzt und traegt danach die Katalogherkunft."""
    v = _vorschlag(db, tenant_id, vorschlag_id)
    grund = f"Vorschlag aus Katalog {v['quelle']} {v['externe_id']} uebernommen"
    _feld_setzen(db, tenant_id, v["artikel_id"], v["feld"], v["ist"], v["soll"], akteur, grund)
    if not v["feld"].startswith("feld."):
        e = {"quelle": v["quelle"], "dateiquelle_id": None, "id": v["katalog_eintrag_id"],
             "externe_id": v["externe_id"], "quelle_stand": v["quelle_stand"], "synthetisch": False}
        if v["katalog_eintrag_id"]:
            try:
                quelle_eintrag = eintrag(db, tenant_id, v["katalog_eintrag_id"])
                e.update(dateiquelle_id=quelle_eintrag["dateiquelle_id"], synthetisch=quelle_eintrag["synthetisch"])
            except EntityNotFoundError:
                pass  # Eintrag inzwischen geloescht: Herkunft traegt dann nur Quelle, Nummer und Stand
        _herkunft_setzen(db, tenant_id, v["artikel_id"], v["feld"], v["soll"], e, akteur)
    db.execute(text(_SQL_VORSCHLAG_ENTSCHEIDEN), {"st": "uebernommen", "von": akteur, "b": bemerkung,
                                                  "t": tenant_id, "id": vorschlag_id})
    return db.execute(text(_SQL_VORSCHLAG), {"t": tenant_id, "id": vorschlag_id}).mappings().one()


def vorschlag_ablehnen(db: Session, tenant_id: str, vorschlag_id: str, akteur: str,
                       bemerkung: Optional[str] = None) -> dict[str, Any]:
    """Abgelehnt bleibt abgelehnt: derselbe Wert aus derselben Quelle wird nicht erneut vorgeschlagen."""
    _vorschlag(db, tenant_id, vorschlag_id)
    db.execute(text(_SQL_VORSCHLAG_ENTSCHEIDEN), {"st": "abgelehnt", "von": akteur, "b": bemerkung,
                                                  "t": tenant_id, "id": vorschlag_id})
    return db.execute(text(_SQL_VORSCHLAG), {"t": tenant_id, "id": vorschlag_id}).mappings().one()


__all__ = ["AENDERND", "VORRANG", "arbeitsliste", "zielartikel", "eintrag", "kandidaten", "normalisiert", "uebernehmen", "vorschau",
           "vorschlaege", "vorschlag_ablehnen", "vorschlag_uebernehmen"]
