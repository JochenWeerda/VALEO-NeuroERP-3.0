"""Branchenprofil Agrarhandel: Warengruppen-Hierarchie als Vorschlag der Ersteinrichtung (Vorgabe 10.12.2026).

ADR ``docs/adr/adr-artikelmodell-20261210.md``: Die Ersteinrichtung liefert keinen Warenartikel, sondern einen Rahmen.
Dieses Profil schlaegt die dreistufige Warengruppenhierarchie (Haupt-, Ober-, Warengruppe wie AMIC A.eins) fuer
einen Landhandel vor. Es ist

- **versioniert** (``PROFIL``/``VERSION``; der Mandant merkt sich die installierte Fassung),
- **optional** (Hauptgruppen einzeln an- oder abwaehlbar),
- **idempotent** (fehlende Gruppen werden angelegt, vorhandene - auch gleich nummerierte eigene - bleiben, wie sie
  sind; eine abweichende Bezeichnung wird gemeldet, nicht ueberschrieben).

Die Gruppennummern sind ein Vorschlag, kein Branchenstandard, und nie Teil fester Programmlogik. Erweitert wird die
Hierarchie danach in der Warengruppenpflege (``/api/v1/stammdaten/warengruppen``).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError
from app.core.uuid7 import uuid7

PROFIL = "agrarhandel"
VERSION = "2026.2"  # 2026.2: Mengeneinheitengruppen als Vorschlag je Warengruppe
EIGENSCHAFT = "branchenprofil.warengruppen"


@dataclass(frozen=True)
class Gruppe:
    nr: str
    bezeichnung: str
    unter: tuple["Gruppe", ...] = ()


def _g(nr: str, bezeichnung: str, *unter: Gruppe) -> Gruppe:
    return Gruppe(nr, bezeichnung, tuple(unter))


HIERARCHIE: tuple[Gruppe, ...] = (
    _g("100", "Landwirtschaftliche Erzeugnisse",
       _g("110", "Getreide", _g("111", "Weizen"), _g("112", "Gerste"), _g("113", "Roggen und Triticale"),
          _g("114", "Hafer"), _g("115", "Koernermais")),
       _g("120", "Oelsaaten", _g("121", "Raps"), _g("122", "Sonnenblumen"), _g("123", "Sojabohnen"),
          _g("124", "Lein")),
       _g("130", "Koernerleguminosen", _g("131", "Ackerbohnen"), _g("132", "Futtererbsen"), _g("133", "Lupinen")),
       _g("140", "Kartoffeln und Sonderkulturen", _g("141", "Kartoffeln"), _g("142", "Zuckerrueben"),
          _g("143", "Gemuese und Sonderkulturen")),
       _g("150", "Raufutter und Biomasse", _g("151", "Heu und Stroh"), _g("152", "Silage"),
          _g("153", "Nachwachsende Rohstoffe"))),
    _g("200", "Futtermittel",
       _g("210", "Einzelfuttermittel", _g("211", "Eiweissfuttermittel"), _g("212", "Energiefuttermittel"),
          _g("213", "Faserfuttermittel"), _g("214", "Futterfette und -oele"), _g("215", "Fluessigfuttermittel")),
       _g("220", "Mischfuttermittel", _g("221", "Rinderfutter"), _g("222", "Schweinefutter"),
          _g("223", "Gefluegelfutter"), _g("224", "Pferdefutter"), _g("225", "Schaf- und Ziegenfutter"),
          _g("226", "Sondermischungen")),
       _g("230", "Mineralfuttermittel", _g("231", "Rindermineral"), _g("232", "Schweinemineral"),
          _g("233", "Leckmassen und Lecksteine")),
       _g("240", "Futterzusatzstoffe", _g("241", "Hefen und Mikroorganismen"), _g("242", "Toxinbinder"),
          _g("243", "Pansenstabilisatoren"), _g("244", "Futterkonservierung")),
       _g("250", "Milchaustauscher", _g("251", "Kaelbermilchaustauscher"), _g("252", "Sondermilchaustauscher"))),
    _g("300", "Duengemittel",
       _g("310", "Stickstoffduenger", _g("311", "Feste N-Duenger"), _g("312", "Fluessige N-Duenger")),
       _g("320", "Phosphat- und Kaliduenger", _g("321", "Phosphatduenger"), _g("322", "Kaliduenger")),
       _g("330", "Mehrnaehrstoffduenger", _g("331", "NPK-Duenger"), _g("332", "NP- und PK-Duenger")),
       _g("340", "Kalk und Bodenverbesserung", _g("341", "Duengekalke"), _g("342", "Bodenhilfsstoffe")),
       _g("350", "Spezial- und Blattduenger", _g("351", "Spurennaehrstoffe"), _g("352", "Blattduenger")),
       _g("360", "Organische Duenger", _g("361", "Organische Handelsduenger"))),
    _g("400", "Pflanzenschutz",
       _g("410", "Herbizide", _g("411", "Herbizide Ackerbau"), _g("412", "Herbizide Gruenland")),
       _g("420", "Fungizide", _g("421", "Fungizide")),
       _g("430", "Insektizide und Akarizide", _g("431", "Insektizide")),
       _g("440", "Wachstumsregler", _g("441", "Wachstumsregler")),
       _g("450", "Beizmittel", _g("451", "Beizmittel")),
       _g("460", "Molluskizide und Rodentizide", _g("461", "Molluskizide"), _g("462", "Rodentizide")),
       _g("470", "Zusatzstoffe Pflanzenschutz", _g("471", "Netz- und Haftmittel"))),
    _g("500", "Saatgut",
       _g("510", "Getreidesaatgut", _g("511", "Wintergetreide"), _g("512", "Sommergetreide")),
       _g("520", "Maissaatgut", _g("521", "Silomais"), _g("522", "Koernermais")),
       _g("530", "Raps- und Oelsaatensaatgut", _g("531", "Rapssaatgut"), _g("532", "Sonstige Oelsaaten")),
       _g("540", "Gruenland- und Futterpflanzen", _g("541", "Gruenlandmischungen"), _g("542", "Feldfutter")),
       _g("550", "Zwischenfruechte", _g("551", "Zwischenfruchtmischungen")),
       _g("560", "Leguminosensaatgut", _g("561", "Koernerleguminosen")),
       _g("570", "Kartoffelpflanzgut", _g("571", "Pflanzkartoffeln"))),
    _g("600", "Agrarbedarf",
       _g("610", "Siliermittel und Siloabdeckung", _g("611", "Siliermittel"), _g("612", "Silofolien und -netze")),
       _g("620", "Erntebedarf", _g("621", "Netze und Garne"), _g("622", "Stretchfolien")),
       _g("630", "Stallbedarf", _g("631", "Einstreu"), _g("632", "Stalleinrichtung und Zubehoer")),
       _g("640", "Weidebedarf", _g("641", "Weidezaun"))),
    _g("700", "Tiergesundheit und Hygiene",
       _g("710", "Klauenpflege", _g("711", "Klauenpflege")),
       _g("720", "Euterpflege und Melkhygiene", _g("721", "Euterpflege"), _g("722", "Melkanlagenreinigung")),
       _g("730", "Stallhygiene", _g("731", "Desinfektion"), _g("732", "Schadnagerbekaempfung"))),
    _g("800", "Energie und Brennstoffe",
       _g("810", "Kraftstoffe", _g("811", "Diesel"), _g("812", "AdBlue")),
       _g("820", "Heizstoffe", _g("821", "Heizoel"), _g("822", "Holzpellets und Festbrennstoffe")),
       _g("830", "Schmierstoffe", _g("831", "Motoren- und Hydraulikoele"), _g("832", "Fette"))),
    _g("900", "Dienstleistungen",
       _g("910", "Transport und Logistik", _g("911", "Fracht und Zustellung")),
       _g("920", "Lager und Aufbereitung", _g("921", "Trocknung und Reinigung"), _g("922", "Lagerung und Umschlag")),
       _g("930", "Produktion", _g("931", "Mahlen und Mischen")),
       _g("940", "Beratung und Analysen", _g("941", "Labor und Analysen"), _g("942", "Beratung"))),
    _g("950", "Verpackung und Leergut",
       _g("951", "Ladungstraeger", _g("9511", "Paletten"), _g("9512", "Gitterboxen")),
       _g("952", "Grossgebinde", _g("9521", "Big Bags"), _g("9522", "Mehrwegbehaelter")),
       _g("953", "Saecke und Kleingebinde", _g("9531", "Saecke"))),
    _g("960", "Haus und Garten",
       _g("961", "Gartenbedarf", _g("9611", "Rasen und Gartensaatgut"), _g("9612", "Gartenduenger und Erden")),
       _g("962", "Heimtierbedarf", _g("9621", "Heimtierfutter"), _g("9622", "Heimtierzubehoer")),
       _g("963", "Kleintier und Hobbyhaltung", _g("9631", "Kleintier- und Gefluegelfutter"))),
)
_NACH_NR = {g.nr: g for g in HIERARCHIE}

# Warengruppe des Profils je Standardrolle (app/services/standardartikel.py). Greift nur, wenn der Mandant die
# Gruppe angelegt hat und der Artikel noch keine Warengruppe traegt - nie ueberschreibend.
ROLLEN_WARENGRUPPE: dict[str, str] = {
    "fracht": "911", "maut": "911", "energiezuschlag": "911", "siloblasgebuehr": "911",
    "trocknung": "921", "reinigung": "921",
    "lagergeld": "922", "umschlag": "922", "verwiegung": "922",
    "mahlen": "931", "mischen": "931", "verpackung": "931",
    "labor": "941",
}




@dataclass(frozen=True)
class MeGruppe:
    """Mengeneinheitengruppe des Profils: Bestands-, EK-, VK- und Kalkulationspreiseinheit (Kuerzel)."""
    nr: str
    bezeichnung: str
    bestand: str
    ek: str
    vk: str
    preis: str


# Kalkulationspreisbezug nach Spec preisbezug-saatguteinheiten-20261210, Abschnitt 1.1: EK und VK im selben Bezug.
ME_GRUPPEN: tuple[MeGruppe, ...] = (
    MeGruppe("LOSE-DT", "Lose Ware, Preis je dt", "t", "t", "t", "dt"),
    MeGruppe("SACK-DT", "Sackware, Preis je dt", "sack", "sack", "sack", "dt"),
    MeGruppe("KG-DT", "Kilogramm, Preis je dt", "kg", "kg", "kg", "dt"),
    MeGruppe("T-T", "Tonne, Preis je t", "t", "t", "t", "t"),
    MeGruppe("L-L", "Liter, Preis je l", "l", "l", "l", "l"),
    MeGruppe("KG-KG", "Kilogramm, Preis je kg", "kg", "kg", "kg", "kg"),
    MeGruppe("EH-EH", "Saatgut nach EH", "eh", "eh", "eh", "eh"),
)
_ME_NACH_NR = {g.nr: g for g in ME_GRUPPEN}

# Vorschlag je Warengruppe des Profils. Nur wo die Spec einen Bezug nennt; am Artikel stets anpassbar
# (z. B. Sackware statt lose, Hybridgerste in EH statt kg). Ohne Eintrag: kein Vorschlag.
WARENGRUPPE_ME: dict[str, str] = {
    **{nr: "T-T" for nr in ("111", "112", "113", "114", "115", "121", "122", "123", "124", "131", "132", "133")},
    **{nr: "LOSE-DT" for nr in ("211", "212", "213", "221", "222", "223", "224", "225", "226")},
    **{nr: "KG-DT" for nr in ("231", "232", "233")},
    **{nr: "LOSE-DT" for nr in ("311", "312", "321", "322", "331", "332", "341")},
    **{nr: "L-L" for nr in ("411", "412", "421", "431", "441", "451", "471")},
    **{nr: "KG-KG" for nr in ("461", "462")},
    **{nr: "KG-DT" for nr in ("511", "512", "561")},
    **{nr: "EH-EH" for nr in ("521", "522", "531")},
}


_LESEN = {
    "hauptwarengruppen": "SELECT id, gruppe_nr, bezeichnung FROM domain_shared.hauptwarengruppen WHERE tenant_id = :t",
    "oberwarengruppen": "SELECT id, gruppe_nr, bezeichnung FROM domain_shared.oberwarengruppen WHERE tenant_id = :t",
    "warengruppen": "SELECT id, gruppe_nr, bezeichnung FROM domain_shared.warengruppen WHERE tenant_id = :t",
}
_ANLEGEN = {
    "hauptwarengruppen": "INSERT INTO domain_shared.hauptwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, aktiv, "
                         "created_at) VALUES (:id, :t, :nr, :bez, true, now())",
    "oberwarengruppen": "INSERT INTO domain_shared.oberwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, haupt_id, "
                        "aktiv, created_at) VALUES (:id, :t, :nr, :bez, :eltern, true, now())",
    "warengruppen": "INSERT INTO domain_shared.warengruppen (id, tenant_id, gruppe_nr, bezeichnung, ober_id, aktiv, "
                    "created_at) VALUES (:id, :t, :nr, :bez, :eltern, true, now())",
}


def _vorhanden(db: Session, tenant_id: str, tabelle: str) -> dict[str, tuple[str, str]]:
    return {str(nr): (str(gid), str(bez)) for gid, nr, bez in db.execute(text(_LESEN[tabelle]), {"t": tenant_id}).all()}


def warengruppe_fuer_rolle(db: Session, tenant_id: str, rolle: str) -> Optional[str]:
    """Die aktive Profil-Warengruppe der Standardrolle beim Mandanten - oder None (Profil nicht installiert)."""
    nr = ROLLEN_WARENGRUPPE.get(rolle)
    if nr is None:
        return None
    gid = db.execute(text("SELECT id FROM domain_shared.warengruppen WHERE tenant_id = :t AND gruppe_nr = :nr AND aktiv"),
                     {"t": tenant_id, "nr": nr}).scalar()
    return str(gid) if gid is not None else None


def ordne_standardartikel_zu(db: Session, tenant_id: str) -> list[str]:
    """Standardartikel ohne Warengruppe erhalten die Profilgruppe ihrer Rolle. Gepflegte Zuordnungen bleiben."""
    zugeordnet = []
    for rolle, nr in ROLLEN_WARENGRUPPE.items():
        treffer = db.execute(text(
            "UPDATE domain_inventory.articles a SET warengruppe_id = w.id, updated_at = now() "
            "FROM domain_shared.warengruppen w "
            "WHERE a.tenant_id = :t AND a.standardrolle = :r AND a.warengruppe_id IS NULL AND a.deleted_at IS NULL "
            "AND w.tenant_id = :t AND w.gruppe_nr = :nr AND w.aktiv RETURNING a.article_number"),
            {"t": tenant_id, "r": rolle, "nr": nr}).scalars().all()
        zugeordnet.extend(str(x) for x in treffer)
    return zugeordnet


def installierte_fassung(db: Session, tenant_id: str) -> Optional[str]:
    return db.execute(text(
        "SELECT property_value FROM domain_shared.system_properties WHERE tenant_id = :t AND property_key = :k"),
        {"t": tenant_id, "k": EIGENSCHAFT}).scalar()


def vorschau(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    """Je Hauptgruppe: Umfang und Stand beim Mandanten (fehlend / teilweise / vorhanden / abweichend)."""
    stand = {t: _vorhanden(db, tenant_id, t) for t in ("hauptwarengruppen", "oberwarengruppen", "warengruppen")}
    zeilen = []
    for haupt in HIERARCHIE:
        knoten = [("hauptwarengruppen", haupt)] + [("oberwarengruppen", o) for o in haupt.unter] + [
            ("warengruppen", w) for o in haupt.unter for w in o.unter]
        da = [(t, g) for t, g in knoten if g.nr in stand[t]]
        abweichend = [g.nr for t, g in da if stand[t][g.nr][1] != g.bezeichnung]
        zustand = ("vorhanden" if len(da) == len(knoten) else "teilweise" if da else "fehlend")
        zeilen.append({
            "id": haupt.nr, "gruppe_nr": haupt.nr, "bezeichnung": haupt.bezeichnung,
            "oberwarengruppen": ", ".join(o.bezeichnung for o in haupt.unter),
            "anzahl_gruppen": len(knoten), "anzahl_vorhanden": len(da),
            "stand": "abweichend" if abweichend else zustand,
            "abweichend": ", ".join(abweichend), "profil": f"{PROFIL} {VERSION}",
        })
    return zeilen


def installiere(db: Session, tenant_id: str, hauptgruppen: Optional[Iterable[str]] = None) -> dict[str, Any]:
    """Legt die fehlenden Gruppen der gewaehlten Hauptgruppen an (ohne Commit). Ohne Auswahl: das ganze Profil.

    Vorhandenes bleibt unberuehrt - auch eine gleich nummerierte Gruppe mit anderer Bezeichnung oder anderem
    Oberbegriff. Untergruppen haengen sich an die vorhandene Gruppe derselben Nummer.
    """
    auswahl = list(dict.fromkeys(hauptgruppen)) if hauptgruppen is not None else [g.nr for g in HIERARCHIE]
    unbekannt = [nr for nr in auswahl if nr not in _NACH_NR]
    if unbekannt:
        raise ValidationFailedError(f"Unbekannte Hauptwarengruppe im Profil {PROFIL}: {', '.join(unbekannt)}")
    stand = {t: _vorhanden(db, tenant_id, t) for t in ("hauptwarengruppen", "oberwarengruppen", "warengruppen")}
    bericht: dict[str, Any] = {"angelegt": 0, "vorhanden": 0, "abweichend": [], "hauptgruppen": auswahl}

    def anlegen(tabelle: str, gruppe: Gruppe, eltern: Optional[str]) -> str:
        if gruppe.nr in stand[tabelle]:
            gid, bez = stand[tabelle][gruppe.nr]
            bericht["vorhanden"] += 1
            if bez != gruppe.bezeichnung:
                bericht["abweichend"].append(f"{gruppe.nr} ({bez})")
            return gid
        gid = str(uuid7())
        db.execute(text(_ANLEGEN[tabelle]),
                   {"id": gid, "t": tenant_id, "nr": gruppe.nr, "bez": gruppe.bezeichnung, "eltern": eltern})
        stand[tabelle][gruppe.nr] = (gid, gruppe.bezeichnung)
        bericht["angelegt"] += 1
        return gid

    me_gruppen = _installiere_me_gruppen(db, tenant_id, bericht)
    for nr in auswahl:
        haupt = _NACH_NR[nr]
        haupt_id = anlegen("hauptwarengruppen", haupt, None)
        for ober in haupt.unter:
            ober_id = anlegen("oberwarengruppen", ober, haupt_id)
            for ware in ober.unter:
                anlegen("warengruppen", ware, ober_id)
    bericht["mengeneinheiten_vorgeschlagen"] = _schlage_me_gruppen_vor(db, tenant_id, auswahl, me_gruppen)
    db.execute(text(
        "INSERT INTO domain_shared.system_properties "
        "(id, tenant_id, property_key, property_value, property_type, category, description) "
        "VALUES (:id, :t, :k, :v, 'string', 'stammdaten', 'Installiertes Branchenprofil der Warengruppen') "
        "ON CONFLICT (tenant_id, property_key) DO UPDATE SET property_value = EXCLUDED.property_value"),
        {"id": str(uuid7()), "t": tenant_id, "k": EIGENSCHAFT, "v": f"{PROFIL} {VERSION}"})
    bericht["profil"] = f"{PROFIL} {VERSION}"
    bericht["standardartikel_zugeordnet"] = ordne_standardartikel_zu(db, tenant_id)
    return bericht


def _installiere_me_gruppen(db: Session, tenant_id: str, bericht: dict[str, Any]) -> dict[str, str]:
    """Grundeinheiten und Mengeneinheitengruppen des Profils; vorhandene (gleiche Nummer) bleiben unveraendert."""
    from app.services.mengeneinheiten_grund import richte_grundeinheiten_ein

    richte_grundeinheiten_ein(db, tenant_id)
    vorhanden = {str(nr): (str(gid), aktiv, (be, ek, vk, pr)) for gid, nr, aktiv, be, ek, vk, pr in db.execute(text(
        "SELECT id, gruppe_nr, coalesce(aktiv, true), bestand_einheit, ek_einheit, vk_einheit, preis_einheit "
        "FROM domain_shared.artikel_mengeneinheitengruppen WHERE tenant_id = :t"), {"t": tenant_id}).all()}
    ids: dict[str, str] = {}
    for g in ME_GRUPPEN:
        if g.nr in vorhanden:
            gid, aktiv, einheiten = vorhanden[g.nr]
            if aktiv:
                ids[g.nr] = gid
            if einheiten != (g.bestand, g.ek, g.vk, g.preis):
                bericht["abweichend"].append(f"ME-Gruppe {g.nr} ({'/'.join(str(e) for e in einheiten)})")
            continue
        gid = str(uuid7())
        db.execute(text(
            "INSERT INTO domain_shared.artikel_mengeneinheitengruppen (id, tenant_id, gruppe_nr, bezeichnung, "
            "bestand_einheit, ek_einheit, vk_einheit, preis_einheit, aktiv) "
            "VALUES (:id, :t, :nr, :bez, :be, :ek, :vk, :pr, true)"),
            {"id": gid, "t": tenant_id, "nr": g.nr, "bez": g.bezeichnung, "be": g.bestand, "ek": g.ek, "vk": g.vk,
             "pr": g.preis})
        ids[g.nr] = gid
    return ids


def _schlage_me_gruppen_vor(db: Session, tenant_id: str, hauptgruppen: list[str],
                            me_gruppen: dict[str, str]) -> list[str]:
    """Traegt den Vorschlag an Warengruppen der Auswahl ohne Vorschlag ein - ein gepflegter Vorschlag bleibt."""
    in_auswahl = {w.nr for h in hauptgruppen for o in _NACH_NR[h].unter for w in o.unter}
    eingetragen = []
    for wg_nr, me_nr in WARENGRUPPE_ME.items():
        if wg_nr not in in_auswahl or me_nr not in me_gruppen:
            continue
        treffer = db.execute(text(
            "UPDATE domain_shared.warengruppen SET mengeneinheitengruppe_id = :g "
            "WHERE tenant_id = :t AND gruppe_nr = :nr AND mengeneinheitengruppe_id IS NULL RETURNING gruppe_nr"),
            {"g": me_gruppen[me_nr], "t": tenant_id, "nr": wg_nr}).scalar()
        if treffer is not None:
            eingetragen.append(str(treffer))
    return eingetragen


def zusammenfassung(bericht: dict[str, Any]) -> str:
    teile = [f"{bericht['angelegt']} Gruppen angelegt", f"{bericht['vorhanden']} schon vorhanden"]
    if bericht["abweichend"]:
        teile.append("abweichend belassen: " + "; ".join(bericht["abweichend"]))
    if bericht.get("mengeneinheiten_vorgeschlagen"):
        teile.append(f"{len(bericht['mengeneinheiten_vorgeschlagen'])} Warengruppen mit Mengeneinheiten-Vorschlag")
    if bericht.get("standardartikel_zugeordnet"):
        teile.append(f"{len(bericht['standardartikel_zugeordnet'])} Standardartikel eingeordnet")
    return ", ".join(teile)
