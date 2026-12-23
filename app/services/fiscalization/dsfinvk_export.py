"""DSFinV-K-Export 2.4 aus eigenen Kassendaten - anbieterneutral (Entscheidung des Nutzers 23.12.2026).

Der DSFinV-K-Export ist Pflicht des Kassensystems, nicht der TSE (§ 146a AO, AEAO zu § 146b): Er muss mit jeder TSE
entstehen, nicht nur mit einem Anbieter, der ihn als Zusatzprodukt verkauft. Dieses Modul erzeugt ihn aus einem
fachlichen Modell (``Abschluss`` mit ``Bon``-Liste); das Laden aus der Datenbank steht in ``dsfinvk_quelle.py``.

Grundsaetze:

* Bonwerte (``UMS_BRUTTO``, Steuer je Satz) kommen aus den beim Bonabschluss gespeicherten Werten, nicht aus einer
  Neuberechnung; nur die Summen des Kassenabschlusses (``businesscases``, ``payment``, ``Z_SE_*``) werden gebildet.
* Spaltenfolge, Nachkommastellen und Format stammen aus der amtlichen ``index.xml`` (``config/dsfinvk/v2_4``); die
  ``index.xml`` und die DTD liegen dem Export byte-genau bei.
* Jeder Export wird vor der Ausgabe mit der Vorpruefung geprueft; ein Export mit Fehlern wird nicht ausgeliefert.
"""
from __future__ import annotations

import csv
import io
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional

from app.services.fiscalization.dsfinvk_vorpruefung import Ergebnis, lade_referenz, pruefe

VERZEICHNIS = Path(__file__).resolve().parents[3] / "config" / "dsfinvk" / "v2_4"
AMTLICHE_DATEIEN = ("index.xml", "gdpdu-01-09-2004.dtd")
TAXONOMIE = "2.4"

#: USt-Schluessel nach DSFinV-K Anhang I (Steuersatz in Prozent -> Schluessel, Beschreibung)
UST_SCHLUESSEL = {
    Decimal("19"): (1, "Regelsteuersatz"),
    Decimal("7"): (2, "Ermäßigter Steuersatz"),
    Decimal("10.7"): (3, "Durchschnittsatz (§ 24 Abs. 1 Nr. 3 UStG)"),
    Decimal("5.5"): (4, "Durchschnittsatz (§ 24 Abs. 1 Nr. 1 UStG)"),
}
NICHT_STEUERBAR = (5, "Nicht Steuerbar")
#: Zahlarten der Kasse -> ZAHLART_TYP (Anhang D)
ZAHLART_TYP = {"bar": "Bar", "karte": "ECKarte", "kreditkarte": "Kreditkarte", "gutschein": "Guthabenkarte",
               "unbar": "Unbar"}


class ExportFehler(Exception):
    """Der Export besteht die Vorpruefung nicht; ``ergebnis`` nennt die Meldungen."""

    def __init__(self, ergebnis: Ergebnis) -> None:
        erste = "; ".join(f"{m.datei} Z.{m.zeile} {m.spalte or ''}: {m.text}" for m in ergebnis.meldungen[:5])
        super().__init__(f"DSFinV-K-Export fehlerhaft: {len(ergebnis.meldungen)} Meldungen - {erste}")
        self.ergebnis = ergebnis


@dataclass(frozen=True)
class Unternehmen:
    name: str
    strasse: str
    plz: str
    ort: str
    land: str = "DEU"
    stnr: str = ""
    ustid: str = ""


@dataclass(frozen=True)
class Tse:
    tse_id: int
    seriennummer: str
    signaturalgorithmus: str
    zeitformat: str
    oeffentlicher_schluessel: str
    zertifikat: str = ""
    kodierung: str = "UTF-8"


@dataclass(frozen=True)
class Position:
    zeile: int
    text: str
    menge: Decimal
    einheit: str
    steuersatz: Optional[Decimal]  # ``None`` = nicht steuerbar (Einlage, Entnahme, Geldtransit)
    brutto: Decimal
    netto: Decimal
    ust: Decimal
    gv_typ: str = "Umsatz"
    artikelnummer: str = ""
    storniert: bool = False


@dataclass(frozen=True)
class Zahlung:
    art: str  # bar, karte, ...
    betrag: Decimal
    name: str = ""


@dataclass(frozen=True)
class Signatur:
    tse_id: int
    transaktionsnummer: int
    start: datetime
    ende: datetime
    signaturzaehler: int
    signatur: str
    vorgangsart: str = "Kassenbeleg-V1"
    fehler: str = ""
    vorgangsdaten: str = ""


@dataclass(frozen=True)
class Bezug:
    """Verweis eines Bons auf einen frueheren Bon (Storno, Retoure)."""

    bon_id: str
    z_nr: int
    datum: datetime
    art: str = "Storno"


@dataclass(frozen=True)
class Bon:
    bon_id: str
    bon_nr: int
    start: datetime
    ende: datetime
    positionen: tuple[Position, ...]
    zahlungen: tuple[Zahlung, ...]
    brutto: Decimal  # gespeicherter Bonbetrag (UMS_BRUTTO)
    bon_typ: str = "Beleg"
    storno: bool = False
    terminal_id: str = ""
    bediener_id: str = ""
    bediener_name: str = ""
    kunde_name: str = ""
    kunde_id: str = ""
    signatur: Optional[Signatur] = None
    bezug: Optional[Bezug] = None
    notiz: str = ""


@dataclass(frozen=True)
class Abschluss:
    kasse_id: str
    z_nr: int
    erstellung: datetime
    buchungstag: date
    unternehmen: Unternehmen
    standort: str
    kasse_seriennummer: str
    software_version: str
    bons: tuple[Bon, ...]
    tses: tuple[Tse, ...] = ()
    terminals: tuple[str, ...] = field(default_factory=tuple)


# --- Formatierung --------------------------------------------------------------------------------------------------

def _zeit(wert: datetime) -> str:
    """ISO 8601 mit Zeitzone (RFC 3339); naive Zeiten gelten als UTC."""
    if wert.tzinfo is None:
        wert = wert.replace(tzinfo=timezone.utc)
    return wert.isoformat(timespec="seconds")


def _tse_zeit(wert: datetime) -> str:
    wert = wert.astimezone(timezone.utc) if wert.tzinfo else wert
    return wert.strftime("%Y-%m-%dT%H:%M:%S.") + f"{wert.microsecond // 1000:03d}Z"


def _schluessel(satz: Optional[Decimal]) -> tuple[int, str]:
    if satz is None:
        return NICHT_STEUERBAR
    try:
        return UST_SCHLUESSEL[Decimal(satz).normalize()]
    except KeyError:
        raise ValueError(f"Steuersatz {satz} % hat keinen DSFinV-K-Schluessel") from None


# --- Erzeugung -----------------------------------------------------------------------------------------------------

def zeilen(abschluss: Abschluss) -> dict[str, list[dict]]:
    """Fachliche Zeilen je Datei; Zahlen als ``Decimal``, formatiert wird beim Schreiben."""
    z = {"Z_KASSE_ID": abschluss.kasse_id, "Z_ERSTELLUNG": _zeit(abschluss.erstellung), "Z_NR": abschluss.z_nr}
    u = abschluss.unternehmen
    d: dict[str, list[dict]] = defaultdict(list)
    steuern: dict[int, tuple[Decimal, str]] = {}
    geschaeft: dict[tuple[str, int], list[Decimal]] = defaultdict(lambda: [Decimal(0)] * 3)
    zahlarten: dict[str, Decimal] = defaultdict(Decimal)

    for bon in abschluss.bons:
        b = {**z, "BON_ID": bon.bon_id}
        d["transactions.csv"].append({
            **b, "BON_NR": bon.bon_nr, "BON_TYP": bon.bon_typ, "TERMINAL_ID": bon.terminal_id,
            "BON_STORNO": "1" if bon.storno else "0", "BON_START": _zeit(bon.start), "BON_ENDE": _zeit(bon.ende),
            "BEDIENER_ID": bon.bediener_id, "BEDIENER_NAME": bon.bediener_name, "UMS_BRUTTO": bon.brutto,
            "KUNDE_NAME": bon.kunde_name, "KUNDE_ID": bon.kunde_id, "BON_NOTIZ": bon.notiz})
        je_schluessel: dict[int, list[Decimal]] = defaultdict(lambda: [Decimal(0)] * 3)
        for p in bon.positionen:
            schluessel, beschreibung = _schluessel(p.steuersatz)
            steuern[schluessel] = (p.steuersatz or Decimal(0), beschreibung)
            stueck = p.brutto / p.menge if p.menge else p.brutto
            d["lines.csv"].append({
                **b, "POS_ZEILE": p.zeile, "ARTIKELTEXT": p.text, "POS_TERMINAL_ID": bon.terminal_id,
                "GV_TYP": p.gv_typ, "GV_NAME": p.gv_typ, "INHAUS": "0", "P_STORNO": "1" if p.storniert else "0",
                "ART_NR": p.artikelnummer, "MENGE": p.menge, "FAKTOR": Decimal(1), "EINHEIT": p.einheit,
                "STK_BR": stueck})
            d["lines_vat.csv"].append({**b, "POS_ZEILE": p.zeile, "UST_SCHLUESSEL": schluessel,
                                       "POS_BRUTTO": p.brutto, "POS_NETTO": p.netto, "POS_UST": p.ust})
            for summe in (je_schluessel[schluessel], geschaeft[(p.gv_typ, schluessel)]):
                summe[0] += p.brutto
                summe[1] += p.netto
                summe[2] += p.ust
        for schluessel, (brutto, netto, ust) in sorted(je_schluessel.items()):
            d["transactions_vat.csv"].append({**b, "UST_SCHLUESSEL": schluessel, "BON_BRUTTO": brutto,
                                              "BON_NETTO": netto, "BON_UST": ust})
        for zahlung in bon.zahlungen:
            typ = ZAHLART_TYP.get(zahlung.art.lower(), zahlung.art)
            zahlarten[typ] += zahlung.betrag
            d["datapayment.csv"].append({**b, "ZAHLART_TYP": typ, "ZAHLART_NAME": zahlung.name or typ,
                                         "ZAHLWAEH_CODE": "EUR", "ZAHLWAEH_BETRAG": zahlung.betrag,
                                         "BASISWAEH_BETRAG": zahlung.betrag})
        if bon.signatur:
            s = bon.signatur
            d["transactions_tse.csv"].append({
                **b, "TSE_ID": s.tse_id, "TSE_TANR": s.transaktionsnummer, "TSE_TA_START": _tse_zeit(s.start),
                "TSE_TA_ENDE": _tse_zeit(s.ende), "TSE_TA_VORGANGSART": s.vorgangsart,
                "TSE_TA_SIGZ": s.signaturzaehler, "TSE_TA_SIG": s.signatur, "TSE_TA_FEHLER": s.fehler,
                "TSE_VORGANGSDATEN": s.vorgangsdaten})
        if bon.bezug:
            d["references.csv"].append({
                **b, "POS_ZEILE": "", "REF_TYP": "Transaktion", "REF_NAME": bon.bezug.art,
                "REF_DATUM": _zeit(bon.bezug.datum), "REF_Z_KASSE_ID": abschluss.kasse_id,
                "REF_Z_NR": bon.bezug.z_nr, "REF_BON_ID": bon.bezug.bon_id})

    bar = zahlarten.get("Bar", Decimal(0))
    bon_ids = [b.bon_id for b in abschluss.bons]  # erster und letzter Bon des Abschlusses (BON_ID, nicht BON_NR)
    d["cashpointclosing.csv"] = [{
        **z, "Z_BUCHUNGSTAG": abschluss.buchungstag.isoformat(), "TAXONOMIE_VERSION": TAXONOMIE,
        "Z_START_ID": bon_ids[0] if bon_ids else "", "Z_ENDE_ID": bon_ids[-1] if bon_ids else "", "NAME": u.name,
        "STRASSE": u.strasse, "PLZ": u.plz, "ORT": u.ort, "LAND": u.land, "STNR": u.stnr, "USTID": u.ustid,
        "Z_SE_ZAHLUNGEN": sum(zahlarten.values(), Decimal(0)), "Z_SE_BARZAHLUNGEN": bar}]
    d["location.csv"] = [{**z, "LOC_NAME": abschluss.standort, "LOC_STRASSE": u.strasse, "LOC_PLZ": u.plz,
                          "LOC_ORT": u.ort, "LOC_LAND": u.land, "LOC_USTID": u.ustid}]
    d["cashregister.csv"] = [{**z, "KASSE_BRAND": "VALEO", "KASSE_MODELL": "NeuroERP Kasse",
                              "KASSE_SERIENNR": abschluss.kasse_seriennummer, "KASSE_SW_BRAND": "VALEO NeuroERP",
                              "KASSE_SW_VERSION": abschluss.software_version, "KASSE_BASISWAEH_CODE": "EUR",
                              "KEINE_UST_ZUORDNUNG": "0"}]
    d["slaves.csv"] = [{**z, "TERMINAL_ID": t, "TERMINAL_BRAND": "VALEO", "TERMINAL_MODELL": "NeuroERP Kasse",
                        "TERMINAL_SERIENNR": t, "TERMINAL_SW_BRAND": "VALEO NeuroERP",
                        "TERMINAL_SW_VERSION": abschluss.software_version} for t in abschluss.terminals]
    d["tse.csv"] = [{**z, "TSE_ID": t.tse_id, "TSE_SERIAL": t.seriennummer, "TSE_SIG_ALGO": t.signaturalgorithmus,
                     "TSE_ZEITFORMAT": t.zeitformat, "TSE_PD_ENCODING": t.kodierung,
                     "TSE_PUBLIC_KEY": t.oeffentlicher_schluessel, "TSE_ZERTIFIKAT_I": t.zertifikat[:1000],
                     "TSE_ZERTIFIKAT_II": t.zertifikat[1000:2000]} for t in abschluss.tses]
    d["vat.csv"] = [{**z, "UST_SCHLUESSEL": k, "UST_SATZ": satz, "UST_BESCHR": text}
                    for k, (satz, text) in sorted(steuern.items())]
    d["businesscases.csv"] = [{**z, "GV_TYP": gv, "GV_NAME": gv, "UST_SCHLUESSEL": k, "Z_UMS_BRUTTO": s[0],
                               "Z_UMS_NETTO": s[1], "Z_UST": s[2]} for (gv, k), s in sorted(geschaeft.items())]
    d["payment.csv"] = [{**z, "ZAHLART_TYP": typ, "ZAHLART_NAME": typ, "Z_ZAHLART_BETRAG": betrag}
                        for typ, betrag in sorted(zahlarten.items())]
    d["cash_per_currency.csv"] = [{**z, "ZAHLART_WAEH": "EUR", "ZAHLART_BETRAG_WAEH": bar}]
    for leer in ("pa.csv", "subitems.csv", "itemamounts.csv", "allocation_groups.csv"):
        d.setdefault(leer, [])
    return dict(d)


def _wert(wert: object, stellen: Optional[int]) -> str:
    if wert is None or wert == "":
        return ""
    if stellen is None:
        return str(wert)
    zahl = Decimal(str(wert)).quantize(Decimal(1).scaleb(-stellen))
    return f"{zahl:f}".replace(".", ",")


def schreiben(daten: dict[str, list[dict]], referenz: Optional[dict] = None) -> dict[str, bytes]:
    """Amtliches Format: UTF-8, ``;``, ``"``, CRLF, amtliche Spaltenfolge und Nachkommastellen; dazu index.xml/DTD."""
    ref = referenz or lade_referenz()
    dateien: dict[str, bytes] = {}
    for tabelle in ref["tabellen"]:
        spalten = [(s["name"], s.get("nachkommastellen") if s["typ"] == "numerisch" else None)
                   for s in tabelle["spalten"]]
        puffer = io.StringIO(newline="")
        schreiber = csv.writer(puffer, delimiter=";", quotechar='"', lineterminator="\r\n")
        schreiber.writerow([name for name, _ in spalten])
        for zeile in daten.get(tabelle["datei"], []):
            schreiber.writerow([_wert(zeile.get(name), stellen) for name, stellen in spalten])
        dateien[tabelle["datei"]] = puffer.getvalue().encode("utf-8")
    for name in AMTLICHE_DATEIEN:
        dateien[name] = (VERZEICHNIS / name).read_bytes()
    return dateien


def erzeugen(abschluesse: list[Abschluss]) -> dict[str, bytes]:
    """Export eines oder mehrerer Kassenabschluesse; besteht er die Vorpruefung nicht, gibt es keinen Export."""
    gesamt: dict[str, list[dict]] = defaultdict(list)
    for abschluss in abschluesse:
        for datei, liste in zeilen(abschluss).items():
            gesamt[datei].extend(liste)
    dateien = schreiben(dict(gesamt))
    ergebnis = pruefe(dateien)
    if not ergebnis.bestanden:
        raise ExportFehler(ergebnis)
    return dateien


def als_zip(dateien: dict[str, bytes]) -> bytes:
    """Reproduzierbares ZIP (feste Zeitstempel, feste Reihenfolge)."""
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as archiv:
        for name in sorted(dateien):
            eintrag = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            eintrag.compress_type = zipfile.ZIP_DEFLATED
            archiv.writestr(eintrag, dateien[name])
    return puffer.getvalue()
