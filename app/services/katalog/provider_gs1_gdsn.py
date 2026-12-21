"""Provider GS1/GDSN: Produktstammdaten aus dem Datenpool (ADR artikelvarianten-katalogquellen-20261215, Punkt 20; K6).

Gelesen wird die Catalogue Item Notification (GS1 XML 3.1). Ausgewertet werden die Elementnamen ohne Namensraum,
weil Datenpools die Module in eigenen Namensraeumen liefern. Jedes ``tradeItem`` ist ein Rohsatz; seine GTIN gilt je
Datenverantwortlichem (GLN) und Zielmarkt, daraus entsteht die externe ID.

**Rechte:** Das GDSN ist ein Mitgliedszugang (``contract_required``). Ein echter Lauf braucht die Freischaltung im
Register; entwickelt und getestet wird mit synthetischen Daten. Adresse und Zugang kommen allein aus der Umgebung
(``GS1_GDSN_URL``, ``GS1_GDSN_TOKEN``); ohne sie meldet der Abruf das, statt leer zu gelingen.

**Datenminimierung:** Es gelangen nur die unten benannten Felder in den Rohsatz. Ansprechpartner
(``tradeItemContactInformation``) und Anschriften werden nicht gelesen.
"""
from __future__ import annotations

import os
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Iterator, Optional

import httpx

from app.services.artikel_kennungen import gtin_gueltig
from app.services.katalog.provider import KatalogSatz, Rohstand

Holen = Callable[[], tuple[bytes, Optional[str]]]

MAX_BYTES = 64 * 1024 * 1024
#: UN/ECE-Empfehlung 20 -> Einheit im Haus; Unbekanntes bleibt als Code stehen.
EINHEITEN = {"KGM": "kg", "GRM": "g", "TNE": "t", "DTN": "dt", "LTR": "l", "MLT": "ml", "H87": "Stueck",
             "EA": "Stueck", "MTR": "m", "MTK": "m2"}
VERPACKUNG = {"BASE_UNIT_OR_EACH": "Einzeleinheit", "PACK_OR_INNER_PACK": "Innenpackung", "CASE": "Karton",
              "DISPLAY_SHIPPER": "Display", "PALLET": "Palette", "MIXED_MODULE": "Mischpalette",
              "TRANSPORT_LOAD": "Ladung"}
_NACHRICHT = "catalogueItemNotification"


def _http_holen() -> tuple[bytes, Optional[str]]:
    url, token = os.getenv("GS1_GDSN_URL", "").strip(), os.getenv("GS1_GDSN_TOKEN", "").strip()
    if not url or not token:
        raise ValueError("GS1/GDSN ist nicht eingerichtet (GS1_GDSN_URL und GS1_GDSN_TOKEN).")
    if not url.lower().startswith("https://"):
        raise ValueError("GS1_GDSN_URL muss mit https:// beginnen.")  # der Zugang geht nie unverschluesselt hinaus
    # Ohne Weiterleitung: der Zugang gilt nur fuer die eingerichtete Adresse.
    with httpx.stream("GET", url, headers={"Authorization": f"Bearer {token}", "Accept": "application/xml"},
                      timeout=60.0, follow_redirects=False) as antwort:
        if antwort.status_code != 200:
            raise ValueError(f"Der GDSN-Datenpool antwortet mit Status {antwort.status_code}.")
        teile, groesse = [], 0
        for teil in antwort.iter_bytes():
            groesse += len(teil)
            if groesse > MAX_BYTES:
                raise ValueError(f"GDSN-Nachricht ist groesser als {MAX_BYTES // (1024 * 1024)} MB")
            teile.append(teil)
        return b"".join(teile), antwort.headers.get("last-modified")


def _name(element: Any) -> str:
    return str(element.tag).rsplit("}", 1)[-1]


def _kinder(element: Any, name: str) -> list[Any]:
    return [] if element is None else [k for k in element if _name(k) == name]


def _kind(element: Any, *pfad: str) -> Any:
    for name in pfad:
        treffer = _kinder(element, name)
        if not treffer:
            return None
        element = treffer[0]
    return element


def _nachfahren(element: Any, name: str) -> Iterator[Any]:
    return (e for e in element.iter() if _name(e) == name)


def _text(element: Any) -> Optional[str]:
    return None if element is None else (" ".join((element.text or "").split()) or None)


def _sprachtext(element: Any, name: str) -> Optional[str]:
    """Deutscher Text, sonst der erste vorhandene."""
    texte = [(str(k.get("languageCode") or "").lower(), _text(k)) for k in _kinder(element, name)]
    texte = [(sprache, wert) for sprache, wert in texte if wert]
    return next((w for sprache, w in texte if sprache.startswith("de")), texte[0][1] if texte else None)


def _messwert(element: Any) -> Optional[dict[str, str]]:
    wert = _text(element)
    return {"wert": wert, "einheit": str(element.get("measurementUnitCode") or "")} if wert else None


def _modul(tradeitem: Any, modul: str, inhalt: str) -> Any:
    traeger = _kind(tradeitem, "tradeItemInformation")
    return next((_kind(m, inhalt) for m in _nachfahren(traeger, modul)), None) if traeger is not None else None


def _rohsatz(tradeitem: Any) -> dict[str, Any]:
    text = _modul(tradeitem, "tradeItemDescriptionModule", "tradeItemDescriptionInformation")
    masse = _modul(tradeitem, "tradeItemMeasurementsModule", "tradeItemMeasurements")
    anbieter = _kind(tradeitem, "informationProviderOfTradeItem")
    nummern = {str(k.get("additionalTradeItemIdentificationTypeCode") or ""): _text(k)
               for k in _kinder(tradeitem, "additionalTradeItemIdentification")}
    unterste = _kind(tradeitem, "nextLowerLevelTradeItemInformation")
    satz = {
        "gtin": _text(_kind(tradeitem, "gtin")),
        "gln": _text(_kind(anbieter, "gln")),
        "hersteller": _text(_kind(anbieter, "partyName")),
        "hersteller_nr": nummern.get("SUPPLIER_ASSIGNED") or nummern.get("MANUFACTURER_PART_NUMBER"),
        "zielmarkt": _text(_kind(tradeitem, "targetMarket", "targetMarketCountryCode")),
        "warengruppe": _text(_kind(tradeitem, "gdsnTradeItemClassification", "gpcCategoryCode")),
        "stufe": _text(_kind(tradeitem, "tradeItemUnitDescriptorCode")),
        "kurztext": _sprachtext(text, "descriptionShort"),
        "beschreibung": _sprachtext(text, "tradeItemDescription"),
        "marke": _text(_kind(text, "brandNameInformation", "brandName")),
        "inhalt": _messwert(_kind(masse, "netContent")),
        "bruttogewicht": _messwert(_kind(masse, "tradeItemWeight", "grossWeight")),
        "enthaelt": [{"gtin": _text(_kind(k, "gtin")), "menge": _text(_kind(k, "quantityOfNextLowerLevelTradeItem"))}
                     for k in _kinder(unterste, "childTradeItem")],
        "ausgelistet_am": _text(_kind(tradeitem, "tradeItemSynchronisationDates", "discontinuedDateTime")),
    }
    return {k: v for k, v in satz.items() if v}


def lesen(inhalt: bytes) -> list[dict[str, Any]]:
    """Catalogue Item Notification -> Rohsaetze, auch fuer verschachtelte Verpackungsstufen."""
    from defusedxml import ElementTree  # keine Entitaeten, keine externen DTDs

    wurzel = ElementTree.fromstring(inhalt)
    if not any(_name(e) == _NACHRICHT for e in wurzel.iter()):
        raise ValueError("Die Datei ist keine GDSN Catalogue Item Notification.")
    return [_rohsatz(t) for t in _nachfahren(wurzel, "tradeItem")]


def _gtin(wert: Optional[str]) -> Optional[str]:
    """Gueltige GTIN wie im Artikelstamm: eine GTIN-13 kommt im GDSN mit fuehrender Null auf 14 Stellen."""
    if not wert or not gtin_gueltig(wert):
        return None
    return wert[1:] if len(wert) == 14 and wert.startswith("0") else wert


def _tag(wert: Optional[str]) -> Optional[date]:
    treffer = re.match(r"\d{4}-\d{2}-\d{2}", wert or "")
    try:
        return date.fromisoformat(treffer.group(0)) if treffer else None
    except ValueError:
        return None


def _menge(messwert: Optional[dict[str, str]]) -> tuple[Optional[str], Optional[str]]:
    if not messwert:
        return None, None
    try:
        zahl = Decimal(messwert["wert"])
    except InvalidOperation:
        return None, None
    if not zahl.is_finite() or zahl <= 0:
        return None, None
    einheit = messwert["einheit"]
    return f"{zahl.normalize():f}", EINHEITEN.get(einheit, einheit) or None


class Gs1GdsnProvider:
    quelle = "gs1_gdsn"

    def __init__(self, holen: Holen | None = None) -> None:
        self._holen = holen or _http_holen
        self.fehlerhaft: list[str] = []
        self.anzahl_fehlerhaft = 0

    def abrufen(self) -> Rohstand:
        inhalt, stand = self._holen()
        if len(inhalt) > MAX_BYTES:
            raise ValueError(f"GDSN-Nachricht ist groesser als {MAX_BYTES // (1024 * 1024)} MB")
        saetze = lesen(inhalt)
        if not saetze:
            raise ValueError("Die GDSN-Nachricht enthaelt keine Artikel.")  # sonst gaelte der Bestand als entfallen
        self.fehlerhaft, self.anzahl_fehlerhaft = [], 0
        return Rohstand(stand=(stand or "")[:80] or None, saetze=saetze)

    def _fehler(self, meldung: str) -> None:
        self.anzahl_fehlerhaft += 1
        if len(self.fehlerhaft) < 50:
            self.fehlerhaft.append(meldung)

    def normalisieren(self, roh: dict[str, Any], heute: date) -> Optional[KatalogSatz]:
        gtin = _gtin(roh.get("gtin"))
        if gtin is None:
            self._fehler(f"GTIN {roh.get('gtin') or 'fehlt'}: ungueltig")
            return None
        bezeichnung = roh.get("kurztext") or roh.get("beschreibung")
        if not bezeichnung:
            self._fehler(f"GTIN {gtin}: ohne Bezeichnung")
            return None
        menge, einheit = _menge(roh.get("inhalt"))
        brutto, brutto_einheit = _menge(roh.get("bruttogewicht"))
        stufe = roh.get("stufe")
        gdsn = {"gln": roh.get("gln"), "zielmarkt": roh.get("zielmarkt"), "marke": roh.get("marke"),
                "enthaelt": [{"gtin": _gtin(k.get("gtin")) or k.get("gtin"), "menge": k.get("menge")}
                             for k in roh.get("enthaelt", [])],
                "bruttogewicht": f"{brutto} {brutto_einheit}".strip() if brutto and brutto_einheit else None}
        daten = {"gtin": gtin, "hersteller": roh.get("hersteller"), "hersteller_nr": roh.get("hersteller_nr"),
                 "beschreibung": roh.get("beschreibung"), "warengruppe": roh.get("warengruppe"),
                 "gebinde_menge": menge, "gebinde_einheit": einheit,
                 "verpackungseinheit": VERPACKUNG.get(stufe, stufe) if stufe else None,
                 "gdsn": {k: v for k, v in gdsn.items() if v}}
        ende = _tag(roh.get("ausgelistet_am"))
        return KatalogSatz(
            eintragstyp="produkt",
            externe_id="-".join((roh.get("gln") or "ohne-gln", gtin, roh.get("zielmarkt") or "ohne-markt"))[:120],
            bezeichnung=bezeichnung[:255], daten={k: v for k, v in daten.items() if v}, gueltig_bis=ende,
            status="abgelaufen" if ende is not None and ende < heute else "aktiv")


__all__ = ["Gs1GdsnProvider", "lesen"]
