"""Regulatorischer PSM-Stamm aus der BVL PSM-API, historisiert je Datenstand (ADR artikelvarianten-katalogquellen-
20261215, Punkt 33; Schritt A4a).

Das BVL liefert je Tabelle (MITTEL, AWG, AWG_KULTUR ...) den aktuellen Stand; fuer abgelaufene Mittel gibt es keine
Anwendungsdaten mehr. Jeder Import legt einen Datenstand an und vergleicht je Tabelle und amtlichem Schluessel:

* neu: Satz ab diesem Datenstand;
* geaendert: alte Fassung endet mit diesem Datenstand, neue beginnt (der Inhalt wird nie ueberschrieben);
* entfallen: alte Fassung endet; sie bleibt fuer fruehere Datenstaende lesbar.

Lesen geht immer zu einem Datenstand (Standard: der neueste); so beantwortet der Stamm auch spaeter, was am Tag einer
Beratung, Anwendung oder eines Belegs galt. Schluessel sind die amtlichen (``kennr``, ``awg_id``, ``wirknr``), nie der
Handelsname. Die Pruefungen sind deterministisch; eine KI ist hoechstens Bedienoberflaeche.

Nicht uebernommen werden Tabellen mit Personenbezug (``adresse``: Ansprechpartner, Telefon, E-Mail; ``antrag``,
``staerkung``, ``zusatzstoff``: Antragsteller) - Datenminimierung wie bei Punkt 32.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services.katalog import register
from app.services.katalog.provider import kanonisch, pruefsumme
from app.services.katalog.provider_bvl_psm import _http_holen, bvl_datum

Holen = Callable[[str, dict[str, Any]], dict[str, Any]]

QUELLE = "bvl_psm"
SEITE = 1000
HOECHSTENS_SEITEN = 400
#: Quellenangabe nach den Nutzungsbedingungen der PSM-API v1.0 (Pflicht bei Weitergabe an Dritte).
QUELLENANGABE = "BVL {jahr}: https://psm-api.bvl.bund.de/, Stand {stand}"


@dataclass(frozen=True)
class Tabelle:
    name: str
    schluessel: tuple[str, ...]  # leer: der ganze Satz ist der Schluessel (Tabellen ohne amtlichen Schluessel)


#: BVL-Tabellen des Stamms mit ihren amtlichen Schluesseln (OpenAPI der PSM-API v1, am 17.12.2026 abgeglichen).
TABELLEN: tuple[Tabelle, ...] = (
    Tabelle("mittel", ("kennr",)),
    Tabelle("mittel_abgelaufen", ("kennr",)),
    Tabelle("mittel_abpackung", ()),
    Tabelle("mittel_vertrieb", ("kennr", "vertriebsfirma_nr")),
    Tabelle("mittel_wirkbereich", ("kennr", "wirkungsbereich")),
    Tabelle("mittel_gefahren_symbol", ("kennr", "gefahren_symbol")),
    Tabelle("wirkstoff", ("wirknr",)),
    Tabelle("wirkstoff_gehalt", ("kennr", "wirknr", "wirkvar")),
    Tabelle("awg", ("awg_id",)),
    Tabelle("awg_zulassung", ("awg_id",)),
    Tabelle("awg_kultur", ("awg_id", "kultur", "ausgenommen")),
    Tabelle("awg_schadorg", ("awg_id", "schadorg", "ausgenommen")),
    Tabelle("awg_aufwand", ("awg_id", "sortier_nr")),
    Tabelle("awg_wartezeit", ("awg_id", "awg_wartezeit_nr")),
    Tabelle("awg_wartezeit_ausg_kultur", ("awg_wartezeit_nr", "kultur")),
    Tabelle("awg_zeitpunkt", ("awg_id", "sortier_nr")),
    Tabelle("awg_verwendungszweck", ("awg_id", "verwendungszweck")),
    Tabelle("awg_partner", ("awg_id", "partner_kennr", "mischung_art")),
    Tabelle("awg_partner_aufwand", ()),
    Tabelle("awg_bem", ()),
    Tabelle("auflagen", ("ebene", "auflagenr")),
    Tabelle("auflage_redu", ("auflagenr", "kategorie")),
    Tabelle("hinweis", ("ebene", "hinweis")),
    Tabelle("ghs_gefahrenhinweise", ("kennr", "gefahrenhinweis")),
    Tabelle("ghs_gefahrensymbole", ("kennr", "gefahrensymbol")),
    Tabelle("ghs_sicherheitshinweise", ("kennr", "sicherheitshinweis")),
    Tabelle("ghs_signalwoerter", ("kennr", "signalwort")),
    Tabelle("parallelimport_gueltig", ("pi_kennziffer",)),
    Tabelle("parallelimport_abgelaufen", ("pi_kennziffer",)),
    Tabelle("kode", ("kodeliste", "kode", "sprache")),
    Tabelle("kodeliste", ("kodeliste",)),
    Tabelle("kultur_gruppe", ("kultur_gruppe", "kultur")),
    Tabelle("schadorg_gruppe", ("schadorg_gruppe", "schadorg")),
)
NAMEN = {t.name: t for t in TABELLEN}
#: Felder, die das BVL je Abruf vergibt oder die nur Navigation sind - kein Inhalt.
_TECHNISCH = {"m_row$$", "links"}


def _inhalt(roh: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in roh.items() if k not in _TECHNISCH}


def schluessel(tabelle: Tabelle, daten: dict[str, Any]) -> str:
    if not tabelle.schluessel:
        return pruefsumme(daten)
    return "|".join("" if daten.get(f) is None else str(daten.get(f)).strip() for f in tabelle.schluessel)


def _feld(daten: dict[str, Any], name: str, laenge: int) -> Optional[str]:
    wert = daten.get(name)
    return None if wert in (None, "") else str(wert).strip()[:laenge]


def _alle(holen: Holen, pfad: str) -> list[dict[str, Any]]:
    saetze: list[dict[str, Any]] = []
    for seite in range(HOECHSTENS_SEITEN):
        antwort = holen(pfad, {"limit": SEITE, "offset": seite * SEITE})
        saetze.extend(s for s in antwort.get("items") or [] if isinstance(s, dict))
        if not antwort.get("hasMore"):
            return saetze
    raise ValidationFailedError(f"BVL-Tabelle {pfad} endet nicht nach {HOECHSTENS_SEITEN} Seiten zu {SEITE}.")


def bvl_stand(holen: Holen) -> date:
    zeilen = holen("/stand/", {}).get("items") or []
    stand = bvl_datum(zeilen[0].get("datum")) if zeilen and isinstance(zeilen[0], dict) else None
    if stand is None:
        raise ValidationFailedError("Das BVL meldet keinen Datenstand.")
    return stand


_DS_SPALTEN = ("id, quelle, stand, synthetisch, anzahl_neu, anzahl_geaendert, anzahl_entfallen, tabellen, "
               "angelegt_von, angelegt_am")
_SQL_DATENSTAENDE = ("SELECT " + _DS_SPALTEN + " FROM domain_agrar.psm_datenstaende WHERE tenant_id = :t "
                     "AND synthetisch = :s ORDER BY stand DESC")
_SQL_LETZTER = _SQL_DATENSTAENDE + " LIMIT 1"
_SQL_DATENSTAND = ("SELECT " + _DS_SPALTEN + " FROM domain_agrar.psm_datenstaende WHERE tenant_id = :t "
                   "AND synthetisch = :s AND stand <= :stand ORDER BY stand DESC LIMIT 1")
_SQL_NEUER_DS = ("INSERT INTO domain_agrar.psm_datenstaende (tenant_id, quelle, stand, synthetisch, tabellen, "
                 "angelegt_von) VALUES (:t, :q, :stand, :s, :tabellen, :akteur) RETURNING " + _DS_SPALTEN)
_SQL_LAUFEND = ("SELECT id, tabelle, schluessel, pruefsumme FROM domain_agrar.psm_saetze WHERE tenant_id = :t "
                "AND synthetisch = :s AND bis_stand_id IS NULL AND tabelle = ANY(:tabellen)")
_SQL_EINFUEGEN = ("INSERT INTO domain_agrar.psm_saetze (tenant_id, tabelle, schluessel, kennr, awg_id, wirknr, "
                  "synthetisch, daten, pruefsumme, ab_stand_id) VALUES (:t, :tabelle, :schluessel, :kennr, :awg, "
                  ":wirknr, :s, CAST(:daten AS jsonb), :summe, :ds)")
_SQL_SCHLIESSEN = ("UPDATE domain_agrar.psm_saetze SET bis_stand_id = :ds WHERE tenant_id = :t AND id = :id "
                   "AND bis_stand_id IS NULL")
_SQL_ZAEHLER = ("UPDATE domain_agrar.psm_datenstaende SET anzahl_neu = :neu, anzahl_geaendert = :geaendert, "
                "anzahl_entfallen = :entfallen WHERE tenant_id = :t AND id = :id RETURNING " + _DS_SPALTEN)
#: Saetze, die an einem Datenstand galten (Beginn bis dahin, Ende danach oder offen).
_GILT = ("FROM domain_agrar.psm_saetze s JOIN domain_agrar.psm_datenstaende a ON a.id = s.ab_stand_id "
         "LEFT JOIN domain_agrar.psm_datenstaende b ON b.id = s.bis_stand_id "
         "WHERE s.tenant_id = :t AND s.synthetisch = :s AND a.stand <= :stand AND (b.id IS NULL OR b.stand > :stand) ")
_SQL_MITTEL = "SELECT s.tabelle, s.daten " + _GILT + "AND s.kennr = :kennr"
_SQL_AWG = "SELECT s.tabelle, s.daten " + _GILT + "AND s.awg_id = ANY(:awgs)"
_SQL_AUFLAGEN = "SELECT s.tabelle, s.daten " + _GILT + "AND s.tabelle IN ('auflagen', 'hinweis') " \
                "AND s.daten->>'ebene' = ANY(:ebenen)"
_SQL_WIRKSTOFFE = "SELECT s.daten " + _GILT + "AND s.tabelle = 'wirkstoff' AND s.wirknr = ANY(:wirknr)"
_SQL_KODES = ("SELECT s.daten->>'kode' AS kode, s.daten->>'kodetext' AS text " + _GILT
              + "AND s.tabelle = 'kode' AND upper(coalesce(s.daten->>'sprache', 'DE')) = 'DE' "
              "AND s.daten->>'kode' = ANY(:kodes)")
_SQL_GLEICHE = ("SELECT s.kennr, array_agg(DISTINCT s.wirknr ORDER BY s.wirknr) AS wirknr " + _GILT
                + "AND s.tabelle = 'wirkstoff_gehalt' AND s.kennr IS NOT NULL AND s.kennr <> :kennr GROUP BY s.kennr "
                "HAVING array_agg(DISTINCT s.wirknr::text ORDER BY s.wirknr::text) = CAST(:menge AS text[])")
_SQL_NAMEN = ("SELECT s.kennr, s.tabelle, s.daten->>'mittelname' AS name, s.daten->>'zul_ende' AS zul_ende " + _GILT
              + "AND s.tabelle IN ('mittel', 'mittel_abgelaufen') AND s.kennr = ANY(:kennr)")


def importieren(db: Session, tenant_id: str, akteur: str, *, holen: Optional[Holen] = None,
                synthetisch: bool = False, tabellen: Optional[Iterable[str]] = None) -> dict[str, Any]:
    """Einen BVL-Datenstand uebernehmen; der Aufrufer committet.

    Echte Abrufe nur mit freigeschalteter Quelle ``bvl_psm`` (Rechteklaerung, Punkt 27); synthetische Laeufe gehen
    immer und bleiben von echten getrennt. Derselbe Stand wird nicht zweimal uebernommen, ein aelterer nie.
    """
    if not synthetisch and not register.ist_freigeschaltet(db, tenant_id, QUELLE):
        raise ValidationFailedError(
            f"Katalogquelle {QUELLE} ist fuer diesen Mandanten nicht freigeschaltet; nur synthetische Laeufe.")
    namen = list(tabellen or NAMEN)
    unbekannt = [n for n in namen if n not in NAMEN]
    if unbekannt:
        raise ValidationFailedError(f"Unbekannte BVL-Tabelle {', '.join(unbekannt)}; bekannt sind {', '.join(NAMEN)}.")
    gewaehlt = [NAMEN[n] for n in namen]
    holen = holen or _http_holen
    stand = bvl_stand(holen)
    letzter = db.execute(text(_SQL_LETZTER), {"t": tenant_id, "s": synthetisch}).mappings().first()
    if letzter is not None and letzter["stand"] >= stand:
        if letzter["stand"] == stand:
            return {**dict(letzter), "unveraendert": True}
        raise ValidationFailedError(f"BVL-Stand {stand:%d.%m.%Y} ist aelter als der vorhandene "
                                    f"({letzter['stand']:%d.%m.%Y}).")
    # Erst alles holen, dann schreiben: ein Abruffehler hinterlaesst keinen halben Datenstand.
    roh = {t.name: [_inhalt(z) for z in _alle(holen, f"/{t.name}/")] for t in gewaehlt}

    ds = db.execute(text(_SQL_NEUER_DS), {"t": tenant_id, "q": QUELLE, "stand": stand, "s": synthetisch,
                                          "tabellen": [t.name for t in gewaehlt], "akteur": akteur}).mappings().one()
    laufend = {(z.tabelle, z.schluessel): (z.id, z.pruefsumme) for z in db.execute(
        text(_SQL_LAUFEND), {"t": tenant_id, "s": synthetisch, "tabellen": [t.name for t in gewaehlt]})}
    zaehler = {"neu": 0, "geaendert": 0, "entfallen": 0}
    gesehen: set[tuple[str, str]] = set()
    einfuegen: list[dict[str, Any]] = []
    schliessen: list[dict[str, Any]] = []
    for tabelle in gewaehlt:
        for daten in roh[tabelle.name]:
            kennung = (tabelle.name, schluessel(tabelle, daten))
            if kennung in gesehen:
                continue
            gesehen.add(kennung)
            summe = pruefsumme(daten)
            alt = laufend.get(kennung)
            if alt is not None and alt[1] == summe:
                continue
            if alt is not None:
                schliessen.append({"t": tenant_id, "id": alt[0], "ds": ds["id"]})
            zaehler["neu" if alt is None else "geaendert"] += 1
            einfuegen.append({"t": tenant_id, "tabelle": tabelle.name, "schluessel": kennung[1],
                              "kennr": _feld(daten, "kennr", 20), "awg": _feld(daten, "awg_id", 40),
                              "wirknr": _feld(daten, "wirknr", 20), "s": synthetisch, "daten": kanonisch(daten),
                              "summe": summe, "ds": ds["id"]})
    for kennung, (satz_id, _) in laufend.items():
        if kennung not in gesehen:
            zaehler["entfallen"] += 1
            schliessen.append({"t": tenant_id, "id": satz_id, "ds": ds["id"]})
    # Erst schliessen, dann anlegen: der Teilindex erlaubt je Schluessel nur einen laufenden Satz.
    if schliessen:
        db.execute(text(_SQL_SCHLIESSEN), schliessen)
    if einfuegen:
        db.execute(text(_SQL_EINFUEGEN), einfuegen)
    fertig = db.execute(text(_SQL_ZAEHLER), {"t": tenant_id, "id": ds["id"], **zaehler}).mappings().one()
    return {**dict(fertig), "unveraendert": False}


def datenstaende(db: Session, tenant_id: str, synthetisch: bool = False) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(_SQL_DATENSTAENDE), {"t": tenant_id, "s": synthetisch}).mappings()]


def datenstand(db: Session, tenant_id: str, stichtag: Optional[date] = None,
               synthetisch: bool = False) -> dict[str, Any]:
    """Der Datenstand, der am Stichtag galt (der juengste bis dahin); ohne Stichtag der neueste."""
    zeile = db.execute(text(_SQL_DATENSTAND), {"t": tenant_id, "s": synthetisch,
                                               "stand": stichtag or date.max}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("PSM-Datenstand", str(stichtag or "neuester"))
    return dict(zeile)


def quellenangabe(ds: dict[str, Any]) -> str:
    return QUELLENANGABE.format(jahr=ds["stand"].year, stand=f"{ds['stand']:%d.%m.%Y}")


def _nach_tabelle(zeilen: Iterable[Any]) -> dict[str, list[dict[str, Any]]]:
    gruppen: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for z in zeilen:
        gruppen[z.tabelle].append(dict(z.daten))
    for liste in gruppen.values():
        liste.sort(key=lambda d: (str(d.get("sortier_nr") or ""), kanonisch(d)))
    return gruppen


def mittel(db: Session, tenant_id: str, kennr: str, *, stichtag: Optional[date] = None,
           synthetisch: bool = False) -> dict[str, Any]:
    """Zulassung mit Wirkstoffen, Abpackungen, Vertrieb, Kennzeichnung und Anwendungen zum Datenstand."""
    ds = datenstand(db, tenant_id, stichtag, synthetisch)
    p = {"t": tenant_id, "s": synthetisch, "stand": ds["stand"], "kennr": kennr.strip()}
    teile = _nach_tabelle(db.execute(text(_SQL_MITTEL), p))
    kopf = (teile.get("mittel") or teile.get("mittel_abgelaufen") or [None])[0]
    if kopf is None:
        raise EntityNotFoundError("Pflanzenschutzmittel", kennr)
    abgelaufen = (teile.get("mittel_abgelaufen") or [None])[0]
    awg_ids = sorted({str(a["awg_id"]) for a in teile.get("awg", []) if a.get("awg_id")})
    zu_awg = _nach_tabelle(db.execute(text(_SQL_AWG), {**p, "awgs": awg_ids})) if awg_ids else {}
    auflagen = _nach_tabelle(db.execute(text(_SQL_AUFLAGEN), {**p, "ebenen": [kennr.strip(), *awg_ids]}))
    wirknr = sorted({str(g["wirknr"]) for g in teile.get("wirkstoff_gehalt", []) if g.get("wirknr")})
    namen = {str(w["wirknr"]): w for w in (dict(z.daten) for z in db.execute(
        text(_SQL_WIRKSTOFFE), {**p, "wirknr": wirknr}))} if wirknr else {}
    kodes = sorted({str(d[f]) for tab in ("awg_kultur", "awg_schadorg") for d in zu_awg.get(tab, [])
                    for f in ("kultur", "schadorg") if d.get(f)})
    texte = {z.kode: z.text for z in db.execute(text(_SQL_KODES), {**p, "kodes": kodes})} if kodes else {}

    def je_awg(tabelle: str, awg_id: str) -> list[dict[str, Any]]:
        return [d for d in zu_awg.get(tabelle, []) if str(d.get("awg_id")) == awg_id]

    def mit_text(liste: list[dict[str, Any]], feld: str) -> list[dict[str, Any]]:
        return [{**d, f"{feld}_text": texte.get(str(d.get(feld)))} for d in liste]

    anwendungen = []
    for awg in sorted(teile.get("awg", []), key=lambda a: str(a.get("awg_id"))):
        awg_id = str(awg.get("awg_id"))
        anwendungen.append({
            **awg,
            "zulassung": (je_awg("awg_zulassung", awg_id) or [None])[0],
            "kulturen": mit_text(je_awg("awg_kultur", awg_id), "kultur"),
            "schadorganismen": mit_text(je_awg("awg_schadorg", awg_id), "schadorg"),
            "aufwand": je_awg("awg_aufwand", awg_id),
            "wartezeiten": je_awg("awg_wartezeit", awg_id),
            "zeitpunkte": je_awg("awg_zeitpunkt", awg_id),
            "verwendungszwecke": je_awg("awg_verwendungszweck", awg_id),
            "partner": je_awg("awg_partner", awg_id),
            "auflagen": [d for d in auflagen.get("auflagen", []) if str(d.get("ebene")) == awg_id],
        })
    return {
        "kennr": kennr.strip(),
        "datenstand": ds,
        "quellenangabe": quellenangabe(ds),
        "mittel": kopf,
        "abgelaufen": abgelaufen is not None and not teile.get("mittel"),
        "aufbrauchfrist": (abgelaufen or {}).get("aufbrauchfrist"),
        "wirkstoffe": [{**g, "wirkstoff": namen.get(str(g.get("wirknr")))}
                       for g in teile.get("wirkstoff_gehalt", [])],
        "abpackungen": teile.get("mittel_abpackung", []),
        "vertrieb": teile.get("mittel_vertrieb", []),
        "wirkungsbereiche": [d.get("wirkungsbereich") for d in teile.get("mittel_wirkbereich", [])],
        "kennzeichnung": {
            "gefahrenhinweise": [d.get("gefahrenhinweis") for d in teile.get("ghs_gefahrenhinweise", [])],
            "sicherheitshinweise": [d.get("sicherheitshinweis") for d in teile.get("ghs_sicherheitshinweise", [])],
            "signalwoerter": [d.get("signalwort") for d in teile.get("ghs_signalwoerter", [])],
            "gefahrensymbole": [d.get("gefahrensymbol") for d in teile.get("ghs_gefahrensymbole", [])],
        },
        "auflagen": [d for d in auflagen.get("auflagen", []) if str(d.get("ebene")) == kennr.strip()],
        "hinweise": [d.get("hinweis") for d in auflagen.get("hinweis", []) if str(d.get("ebene")) == kennr.strip()],
        "anwendungen": anwendungen,
    }


def wirkstoffgleich(db: Session, tenant_id: str, kennr: str, *, stichtag: Optional[date] = None,
                    synthetisch: bool = False) -> dict[str, Any]:
    """Mittel mit genau denselben Wirkstoffen zum Datenstand - ohne Austauschbarkeit zu unterstellen."""
    ds = datenstand(db, tenant_id, stichtag, synthetisch)
    p = {"t": tenant_id, "s": synthetisch, "stand": ds["stand"], "kennr": kennr.strip()}
    menge = sorted({str(g.get("wirknr")) for g in _nach_tabelle(db.execute(text(_SQL_MITTEL), p))
                    .get("wirkstoff_gehalt", []) if g.get("wirknr")})
    if not menge:
        raise EntityNotFoundError("Wirkstoffe des Mittels", kennr)
    gleiche = [z.kennr for z in db.execute(text(_SQL_GLEICHE), {**p, "menge": menge})]
    namen = {z.kennr: z for z in db.execute(text(_SQL_NAMEN), {**p, "kennr": gleiche})} if gleiche else {}
    return {
        "kennr": kennr.strip(), "wirknr": menge, "datenstand": ds, "quellenangabe": quellenangabe(ds),
        "hinweis": "Gleiche Wirkstoffe heissen nicht gleiche Anwendungen, Aufwandmengen oder Auflagen; "
                   "die Zulassung des jeweiligen Mittels ist massgeblich.",
        "mittel": [{"kennr": k, "mittelname": getattr(namen.get(k), "name", None),
                    "zul_ende": getattr(namen.get(k), "zul_ende", None),
                    "abgelaufen": getattr(namen.get(k), "tabelle", None) == "mittel_abgelaufen"}
                   for k in sorted(gleiche)],
    }


# ── Masken: Liste und Register (A4b) ──────────────────────────────────────────

_SQL_LISTE = (
    "WITH g AS (SELECT s.tabelle, s.kennr, s.wirknr, s.daten " + _GILT
    + "AND s.tabelle IN ('mittel', 'mittel_abgelaufen', 'wirkstoff_gehalt', 'wirkstoff')), "
    "w AS (SELECT gh.kennr, string_agg(DISTINCT coalesce(ws.daten->>'wirkstoffname', gh.wirknr), ', ') AS namen "
    "FROM g gh LEFT JOIN g ws ON ws.tabelle = 'wirkstoff' AND ws.wirknr = gh.wirknr "
    "WHERE gh.tabelle = 'wirkstoff_gehalt' GROUP BY gh.kennr) "
    "SELECT m.kennr, m.daten->>'mittelname' AS mittelname, m.daten->>'zul_ende' AS zul_ende, "
    "m.daten->>'aufbrauchfrist' AS aufbrauchfrist, m.daten->>'formulierung_art' AS formulierung_art, "
    "m.tabelle = 'mittel_abgelaufen' AS abgelaufen, w.namen AS wirkstoffe "
    "FROM (SELECT DISTINCT ON (kennr) * FROM g WHERE tabelle IN ('mittel', 'mittel_abgelaufen') "
    "ORDER BY kennr, (tabelle = 'mittel') DESC) m LEFT JOIN w ON w.kennr = m.kennr "
    "WHERE (CAST(:suche AS text) IS NULL OR m.kennr ILIKE :muster OR m.daten->>'mittelname' ILIKE :muster "
    "OR w.namen ILIKE :muster) AND (NOT :nur_zugelassen OR m.tabelle = 'mittel') "
    "ORDER BY m.daten->>'mittelname', m.kennr LIMIT :limit OFFSET :offset")


def _tag(wert: Any) -> Optional[date]:
    return bvl_datum(wert) if isinstance(wert, str) else None


def mittel_liste(db: Session, tenant_id: str, *, suche: Optional[str] = None, nur_zugelassen: bool = False,
                 stichtag: Optional[date] = None, synthetisch: bool = False, limit: int = 200,
                 offset: int = 0) -> dict[str, Any]:
    """Mittel des Datenstands fuer die Liste; ohne Datenstand eine leere Liste mit Hinweis."""
    try:
        ds = datenstand(db, tenant_id, stichtag, synthetisch)
    except EntityNotFoundError:
        return {"items": [], "datenstand": None, "quellenangabe": None,
                "hinweis": "Noch kein BVL-Datenstand uebernommen (Aktion 'Daten vom BVL uebernehmen')."}
    text_ = (suche or "").strip() or None
    zeilen = db.execute(text(_SQL_LISTE), {"t": tenant_id, "s": synthetisch, "stand": ds["stand"],
                                           "suche": text_, "muster": f"%{text_}%" if text_ else None,
                                           "nur_zugelassen": nur_zugelassen, "limit": limit,
                                           "offset": offset}).mappings()
    heute = ds["stand"]
    items = []
    for z in zeilen:
        ende = _tag(z["zul_ende"])
        status = "abgelaufen" if z["abgelaufen"] or (ende is not None and ende < heute) else "zugelassen"
        items.append({"id": z["kennr"], "kennr": z["kennr"], "mittelname": z["mittelname"],
                      "wirkstoffe": z["wirkstoffe"], "formulierung_art": z["formulierung_art"],
                      "zul_ende": ende, "aufbrauchfrist": _tag(z["aufbrauchfrist"]), "status": status})
    return {"items": items, "datenstand": ds, "quellenangabe": quellenangabe(ds), "hinweis": None}


def _text(liste: list[dict[str, Any]], feld: str) -> str:
    teile = []
    for d in liste:
        wert = d.get(f"{feld}_text") or d.get(feld)
        if wert:
            teile.append(("ausgenommen " if str(d.get("ausgenommen") or "").upper() == "J" else "") + str(wert))
    return ", ".join(teile)


def kopf(daten: dict[str, Any]) -> dict[str, Any]:
    """Flache Kopfzeile der Maske aus ``mittel()``."""
    m = daten["mittel"]
    ende = _tag(m.get("zul_ende"))
    stand = daten["datenstand"]["stand"]
    return {
        "id": daten["kennr"], "kennr": daten["kennr"], "mittelname": m.get("mittelname"),
        "formulierung_art": m.get("formulierung_art"), "zul_erstmalig_am": _tag(m.get("zul_erstmalig_am")),
        "zul_ende": ende, "aufbrauchfrist": _tag(daten.get("aufbrauchfrist")),
        "status": "abgelaufen" if daten["abgelaufen"] or (ende is not None and ende < stand) else "zugelassen",
        "wirkstoffe": ", ".join(str((w.get("wirkstoff") or {}).get("wirkstoffname") or w.get("wirknr"))
                                for w in daten["wirkstoffe"]),
        "signalwort": ", ".join(s for s in daten["kennzeichnung"]["signalwoerter"] if s),
        "anzahl_anwendungen": len(daten["anwendungen"]),
        "datenstand": stand, "quellenangabe": daten["quellenangabe"],
    }


def register_zeilen(daten: dict[str, Any], register: str) -> list[dict[str, Any]]:
    """Zeilen der Register Anwendungen, Wirkstoffe, Kennzeichnung (je Satz eine Zeile, fuer Tabellen)."""
    if register == "anwendungen":
        zeilen = []
        for a in daten["anwendungen"]:
            aufwand = "; ".join(f"{x.get('m_aufwand')} {x.get('m_aufwand_einheit') or ''}".strip()
                                for x in a["aufwand"] if x.get("m_aufwand") is not None)
            wartezeit = "; ".join(f"{x.get('gesetzt_wartezeit') or x.get('gesetzt_wartezeit_bem') or ''}"
                                  + (f" ({x.get('kultur')})" if x.get("kultur") else "") for x in a["wartezeiten"])
            zeilen.append({"id": a.get("awg_id"), "awg_id": a.get("awg_id"),
                           "anwendungsbereich": a.get("anwendungsbereich"),
                           "kulturen": _text(a["kulturen"], "kultur"),
                           "schadorganismen": _text(a["schadorganismen"], "schadorg"),
                           "aufwand": aufwand or a.get("mittelaufwand"), "wartezeit": wartezeit,
                           "anwendungen_max": a.get("anwendungen_max_je_vegetation"),
                           "auflagen": ", ".join(str(x.get("auflage")) for x in a["auflagen"] if x.get("auflage")),
                           "zul_ende": _tag((a.get("zulassung") or {}).get("zul_ende"))})
        return zeilen
    if register == "wirkstoffe":
        return [{"id": f"{w.get('wirknr')}|{w.get('wirkvar')}", "wirknr": w.get("wirknr"),
                 "wirkstoffname": (w.get("wirkstoff") or {}).get("wirkstoffname"),
                 "gehalt": w.get("gehalt_rein"), "einheit": w.get("gehalt_einheit"),
                 "genehmigt": (w.get("wirkstoff") or {}).get("genehmigt")} for w in daten["wirkstoffe"]]
    if register == "kennzeichnung":
        k = daten["kennzeichnung"]
        zeilen = [{"art": art, "code": c} for art, liste in (
            ("Signalwort", k["signalwoerter"]), ("Gefahrensymbol", k["gefahrensymbole"]),
            ("Gefahrenhinweis", k["gefahrenhinweise"]), ("Sicherheitshinweis", k["sicherheitshinweise"])) for c in liste]
        zeilen += [{"art": "Auflage", "code": a.get("auflage")} for a in daten["auflagen"]]
        zeilen += [{"art": "Hinweis", "code": h} for h in daten["hinweise"]]
        return [{"id": f"{i}", **z} for i, z in enumerate(zeilen) if z["code"]]
    raise ValidationFailedError(f"Unbekanntes Register {register!r}.")
