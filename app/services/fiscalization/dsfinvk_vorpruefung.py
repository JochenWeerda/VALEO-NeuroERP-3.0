"""Technische Vorpruefung eines DSFinV-K-Exports (TSE-04, 23.12.2026).

Die Finanzverwaltung veroeffentlicht kein Pruefwerkzeug fuer DSFinV-K-Exporte. Geprueft wird deshalb gegen die
amtliche Strukturbeschreibung (``index.xml`` der BMF-Dateisammlung, abgeleitet in ``config/dsfinvk/v2_4/referenz.json``)
und gegen die Regeln der Beschreibung DSFinV-K 2.4, die sich aus den amtlichen Feldern ergeben:

* **Struktur:** alle 20 Dateien, Kopfzeile mit den amtlichen Spalten in amtlicher Reihenfolge, UTF-8, ``;``, CRLF.
* **Werte:** Zahlen mit Dezimalkomma und genau den amtlichen Nachkommastellen, Textlaengen, Pflichtfelder.
* **Referenzen:** jede Zeile haengt an einem Kassenabschluss (Z_KASSE_ID, Z_ERSTELLUNG, Z_NR), Bon-Dateien an einem
  Bon, Positionsdateien an einer Position, Steuerschluessel an ``vat.csv``, TSE an ``tse.csv``.
* **Summen:** Bon-Brutto = Summe der Bon-Steuerzeilen = Summe der Positions-Steuerzeilen, Brutto = Netto + USt,
  Zahlungen eines Bons = Bon-Brutto, Abschlusssummen (Anhang Kassenabschluss: Z_SE_ZAHLUNGEN, Z_SE_BARZAHLUNGEN).
* **Abschluss und Zeit:** Z_START_ID/Z_ENDE_ID sind Bons des Abschlusses, Bon-Start nicht nach Bon-Ende,
  Zeitstempel nach ISO 8601/RFC 3339, zulaessige Werte fuer BON_TYP, GV_TYP und ZAHLART_TYP (Anhaenge B, C, D).

Die Vorpruefung ersetzt keine steuerliche Abnahme. Jede Meldung traegt Klasse, Datei, Zeile und Spalte.
"""
from __future__ import annotations

import csv
import io
import json
import re
import tarfile
import zipfile
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

REFERENZ = Path(__file__).resolve().parents[3] / "config/dsfinvk/v2_4/referenz.json"

KLASSEN = ("schema", "pflichtfeld", "wertebereich", "zeitbezug", "zahlungsart", "umsatzsteuer", "summe",
           "kassenabschluss", "referenz")

#: Anhang B, abschliessende Aufzaehlung.
BON_TYPEN = {"Beleg", "AVTransfer", "AVBestellung", "AVTraining", "AVBelegstorno", "AVBelegabbruch", "AVSachbezug",
             "AVRechnung", "AVSonstige"}
#: Anhang C.
GV_TYPEN = {"Umsatz", "Pfand", "PfandRueckzahlung", "Rabatt", "Aufschlag", "ZuschussEcht", "ZuschussUnecht",
            "TrinkgeldAG", "TrinkgeldAN", "EinzweckgutscheinKauf", "EinzweckgutscheinEinloesung",
            "MehrzweckgutscheinKauf", "MehrzweckgutscheinEinloesung", "Forderungsentstehung", "Forderungsaufloesung",
            "Anzahlungseinstellung", "Anzahlungsaufloesung", "Anfangsbestand", "Privatentnahme", "Privateinlage",
            "Geldtransit", "Lohnzahlung", "Einzahlung", "Auszahlung", "DifferenzSollIst"}
#: Anhang D.
ZAHLART_TYPEN = {"Bar", "Unbar", "Keine", "ECKarte", "Kreditkarte", "ElZahlungsdienstleister", "Guthabenkarte"}

ABSCHLUSS = ("Z_KASSE_ID", "Z_ERSTELLUNG", "Z_NR")
#: Pflichtfelder je Datei ueber die Abschlussverknuepfung hinaus (Beschreibung DSFinV-K 2.4, Kapitel 3).
PFLICHT = {"transactions.csv": ("BON_ID", "BON_TYP", "BON_START", "BON_ENDE", "UMS_BRUTTO"),
           "lines.csv": ("BON_ID", "POS_ZEILE", "GV_TYP"), "vat.csv": ("UST_SCHLUESSEL", "UST_SATZ"),
           "payment.csv": ("ZAHLART_TYP", "Z_ZAHLART_BETRAG"), "datapayment.csv": ("BON_ID", "ZAHLART_TYP"),
           "businesscases.csv": ("GV_TYP", "UST_SCHLUESSEL")}
_ZEIT = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})?)?$")
_TOLERANZ = Decimal("0.01")


@dataclass(frozen=True)
class Meldung:
    klasse: str
    datei: str
    text: str
    zeile: int | None = None
    spalte: str | None = None
    schwere: str = "fehler"


@dataclass
class Ergebnis:
    version: str
    meldungen: list[Meldung] = field(default_factory=list)
    zeilen: dict[str, int] = field(default_factory=dict)

    @property
    def bestanden(self) -> bool:
        return not any(meldung.schwere == "fehler" for meldung in self.meldungen)

    def als_dict(self) -> dict:
        """Normalisierte Ergebnisdatei (TSE-04): gleicher Export -> gleiche Ausgabe."""
        meldungen = sorted((asdict(m) for m in self.meldungen),
                           key=lambda m: (m["datei"], m["zeile"] or 0, m["spalte"] or "", m["klasse"], m["text"]))
        je_klasse = {klasse: sum(1 for m in meldungen if m["klasse"] == klasse) for klasse in KLASSEN}
        return {"version": self.version, "bestanden": self.bestanden, "zeilen": dict(sorted(self.zeilen.items())),
                "je_klasse": je_klasse, "meldungen": meldungen}


def lade_referenz(pfad: Path = REFERENZ) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8"))


def lies_export(quelle: str | Path | bytes) -> dict[str, bytes]:
    """Dateien eines Exports aus Verzeichnis, ZIP oder TAR (Name ohne Pfad -> Inhalt)."""
    if isinstance(quelle, (str, Path)) and Path(quelle).is_dir():
        return {p.name: p.read_bytes() for p in Path(quelle).iterdir() if p.is_file()}
    daten = quelle if isinstance(quelle, bytes) else Path(quelle).read_bytes()
    if zipfile.is_zipfile(io.BytesIO(daten)):
        with zipfile.ZipFile(io.BytesIO(daten)) as archiv:
            return {Path(n).name: archiv.read(n) for n in archiv.namelist() if not n.endswith("/")}
    with tarfile.open(fileobj=io.BytesIO(daten)) as archiv:
        return {Path(m.name).name: archiv.extractfile(m).read() for m in archiv.getmembers() if m.isfile()}


def _zahl(text: str, stellen: int) -> Decimal | None:
    if not re.fullmatch(r"-?\d+" + (r",\d{%d}" % stellen if stellen else ""), text):
        return None
    try:
        return Decimal(text.replace(",", "."))
    except InvalidOperation:
        return None


def _zeit(text: str) -> datetime | None:
    if not _ZEIT.match(text):
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def pruefe(dateien: dict[str, bytes], referenz: dict | None = None) -> Ergebnis:
    ref = referenz or lade_referenz()
    ergebnis = Ergebnis(version=ref["version"])
    melde = ergebnis.meldungen.append
    zeilen: dict[str, list[dict]] = {}

    for tabelle in ref["tabellen"]:
        datei = tabelle["datei"]
        if datei not in dateien:
            melde(Meldung("schema", datei, "Pflichtdatei fehlt"))
            continue
        roh = dateien[datei]
        try:
            text = roh.decode("utf-8-sig" if tabelle["utf8"] else "latin-1")
        except UnicodeDecodeError:
            melde(Meldung("schema", datei, "Datei ist nicht UTF-8 kodiert"))
            continue
        if text and "\r\n" not in text and "\n" in text:
            melde(Meldung("schema", datei, "Satztrenner ist nicht CRLF"))
        leser = csv.reader(io.StringIO(text, newline=""), delimiter=tabelle["spaltentrenner"],
                           quotechar=tabelle["textbegrenzer"])
        saetze = list(leser)
        namen = [s["name"] for s in tabelle["spalten"]]
        if not saetze or saetze[0] != namen:
            gefunden = saetze[0] if saetze else []
            fehlend = [n for n in namen if n not in gefunden]
            fremd = [n for n in gefunden if n not in namen]
            grund = (f"fehlende Spalten {fehlend}" if fehlend else "") + (f" fremde Spalten {fremd}" if fremd else "")
            melde(Meldung("schema", datei, f"Kopfzeile weicht von der amtlichen ab: {grund.strip() or 'Reihenfolge'}",
                          zeile=1))
            continue
        spalten = {s["name"]: s for s in tabelle["spalten"]}
        datensaetze = []
        for nummer, satz in enumerate(saetze[tabelle["erste_datenzeile"] - 1:], start=tabelle["erste_datenzeile"]):
            if satz == []:
                continue
            if len(satz) != len(namen):
                melde(Meldung("schema", datei, f"{len(satz)} statt {len(namen)} Felder", zeile=nummer))
                continue
            werte = dict(zip(namen, satz))
            for name, wert in werte.items():
                spalte = spalten[name]
                if wert == "":
                    continue
                if spalte["typ"] == "numerisch":
                    zahl = _zahl(wert, spalte["nachkommastellen"])
                    if zahl is None:
                        melde(Meldung("wertebereich", datei, f"'{wert}' ist keine Zahl mit "
                                      f"{spalte['nachkommastellen']} Nachkommastellen und Dezimalkomma",
                                      zeile=nummer, spalte=name))
                elif spalte.get("max_laenge") and len(wert) > spalte["max_laenge"]:
                    melde(Meldung("wertebereich", datei, f"laenger als {spalte['max_laenge']} Zeichen",
                                  zeile=nummer, spalte=name))
            for name in ABSCHLUSS + PFLICHT.get(datei, ()):
                if name in werte and werte[name] == "":
                    melde(Meldung("pflichtfeld", datei, "Pflichtfeld leer", zeile=nummer, spalte=name))
            werte["_zeile"] = nummer
            datensaetze.append(werte)
        zeilen[datei] = datensaetze
        ergebnis.zeilen[datei] = len(datensaetze)

    # Erst die Struktur, dann der Inhalt: auf einer kaputten Datei waere jede Bezugs- und Summenmeldung ein Folgefehler.
    if any(m.klasse == "schema" for m in ergebnis.meldungen) or not zeilen:
        return ergebnis
    _pruefe_inhalt(zeilen, melde)
    return ergebnis


def _z(satz: dict) -> tuple:
    return tuple(satz.get(name, "") for name in ABSCHLUSS)


def _d(satz: dict, name: str) -> Decimal:
    wert = satz.get(name, "")
    return Decimal(wert.replace(",", ".")) if wert and re.fullmatch(r"-?\d+(,\d+)?", wert) else Decimal("0")


def _pruefe_inhalt(t: dict[str, list[dict]], melde) -> None:
    abschluesse = {_z(s): s for s in t.get("cashpointclosing.csv", [])}
    bons = {(_z(s), s["BON_ID"]): s for s in t.get("transactions.csv", [])}
    positionen = {(_z(s), s["BON_ID"], s["POS_ZEILE"]) for s in t.get("lines.csv", [])}
    ust = {(_z(s), s["UST_SCHLUESSEL"]) for s in t.get("vat.csv", [])}
    tse = {(_z(s), s["TSE_ID"]) for s in t.get("tse.csv", [])}

    # Referenzen
    for datei, saetze in t.items():
        for s in saetze:
            if datei != "cashpointclosing.csv" and _z(s) not in abschluesse:
                melde(Meldung("referenz", datei, f"Kassenabschluss {'/'.join(_z(s))} fehlt in cashpointclosing.csv",
                              zeile=s["_zeile"], spalte="Z_NR"))
                continue
            if datei != "transactions.csv" and s.get("BON_ID") and (_z(s), s["BON_ID"]) not in bons:
                melde(Meldung("referenz", datei, f"Bon {s['BON_ID']} fehlt in transactions.csv",
                              zeile=s["_zeile"], spalte="BON_ID"))
            if (datei != "lines.csv" and s.get("POS_ZEILE")
                    and (_z(s), s.get("BON_ID", ""), s["POS_ZEILE"]) not in positionen):
                melde(Meldung("referenz", datei, f"Position {s['BON_ID']}/{s['POS_ZEILE']} fehlt in lines.csv",
                              zeile=s["_zeile"], spalte="POS_ZEILE"))
            if datei != "vat.csv":
                for name in ("UST_SCHLUESSEL", "ZI_UST_SCHLUESSEL"):
                    if s.get(name) and (_z(s), s[name]) not in ust:
                        melde(Meldung("umsatzsteuer", datei, f"Steuerschluessel {s[name]} fehlt in vat.csv",
                                      zeile=s["_zeile"], spalte=name))
            if datei == "transactions_tse.csv" and s.get("TSE_ID") and (_z(s), s["TSE_ID"]) not in tse:
                melde(Meldung("referenz", datei, f"TSE {s['TSE_ID']} fehlt in tse.csv", zeile=s["_zeile"],
                              spalte="TSE_ID"))

    # Wertelisten
    for datei, name, erlaubt, klasse in (("transactions.csv", "BON_TYP", BON_TYPEN, "wertebereich"),
                                         ("lines.csv", "GV_TYP", GV_TYPEN, "wertebereich"),
                                         ("businesscases.csv", "GV_TYP", GV_TYPEN, "wertebereich"),
                                         ("payment.csv", "ZAHLART_TYP", ZAHLART_TYPEN, "zahlungsart"),
                                         ("datapayment.csv", "ZAHLART_TYP", ZAHLART_TYPEN, "zahlungsart")):
        for s in t.get(datei, []):
            if s.get(name) and s[name] not in erlaubt:
                melde(Meldung(klasse, datei, f"'{s[name]}' ist kein zulaessiger {name}", zeile=s["_zeile"],
                              spalte=name))

    # Zeitbezug
    for s in t.get("cashpointclosing.csv", []):
        if s["Z_ERSTELLUNG"] and _zeit(s["Z_ERSTELLUNG"]) is None:
            melde(Meldung("zeitbezug", "cashpointclosing.csv", "Z_ERSTELLUNG nicht nach ISO 8601/RFC 3339",
                          zeile=s["_zeile"], spalte="Z_ERSTELLUNG"))
        if not s.get("STNR") and not s.get("USTID"):
            melde(Meldung("pflichtfeld", "cashpointclosing.csv", "Steuernummer oder USt-IdNr. fehlt",
                          zeile=s["_zeile"], spalte="STNR"))
    for s in t.get("transactions.csv", []):
        start, ende = _zeit(s.get("BON_START", "")), _zeit(s.get("BON_ENDE", ""))
        for name, wert in (("BON_START", start), ("BON_ENDE", ende)):
            if s.get(name) and wert is None:
                melde(Meldung("zeitbezug", "transactions.csv", f"{name} nicht nach ISO 8601/RFC 3339",
                              zeile=s["_zeile"], spalte=name))
        if start and ende and start.tzinfo == ende.tzinfo and start > ende:
            melde(Meldung("zeitbezug", "transactions.csv", "BON_START liegt nach BON_ENDE", zeile=s["_zeile"],
                          spalte="BON_START"))

    # Summen: Brutto = Netto + USt
    for datei, b, n, u in (("transactions_vat.csv", "BON_BRUTTO", "BON_NETTO", "BON_UST"),
                           ("lines_vat.csv", "POS_BRUTTO", "POS_NETTO", "POS_UST"),
                           ("businesscases.csv", "Z_UMS_BRUTTO", "Z_UMS_NETTO", "Z_UST"),
                           ("itemamounts.csv", "PF_BRUTTO", "PF_NETTO", "PF_UST")):
        for s in t.get(datei, []):
            if abs(_d(s, b) - _d(s, n) - _d(s, u)) > _TOLERANZ:
                melde(Meldung("summe", datei, f"{b} ist nicht {n} + {u}", zeile=s["_zeile"], spalte=b))

    bon_ust: dict[tuple, Decimal] = defaultdict(Decimal)
    bon_ust_schluessel: dict[tuple, Decimal] = {}
    for s in t.get("transactions_vat.csv", []):
        bon_ust[(_z(s), s["BON_ID"])] += _d(s, "BON_BRUTTO")
        bon_ust_schluessel[(_z(s), s["BON_ID"], s["UST_SCHLUESSEL"])] = _d(s, "BON_BRUTTO")
    pos_ust: dict[tuple, Decimal] = defaultdict(Decimal)
    for s in t.get("lines_vat.csv", []):
        pos_ust[(_z(s), s["BON_ID"], s["UST_SCHLUESSEL"])] += _d(s, "POS_BRUTTO")
    zahlung: dict[tuple, Decimal] = defaultdict(Decimal)
    for s in t.get("datapayment.csv", []):
        zahlung[(_z(s), s["BON_ID"])] += _d(s, "BASISWAEH_BETRAG") if s.get("BASISWAEH_BETRAG") else _d(s, "ZAHLWAEH_BETRAG")

    for schluessel, bon in bons.items():
        brutto = _d(bon, "UMS_BRUTTO")
        if schluessel in bon_ust and abs(bon_ust[schluessel] - brutto) > _TOLERANZ:
            melde(Meldung("summe", "transactions.csv", f"UMS_BRUTTO {brutto} ist nicht die Summe der Bon-Steuerzeilen "
                          f"{bon_ust[schluessel]}", zeile=bon["_zeile"], spalte="UMS_BRUTTO"))
        if schluessel in zahlung and abs(zahlung[schluessel] - brutto) > _TOLERANZ:
            melde(Meldung("summe", "datapayment.csv", f"Zahlungen {zahlung[schluessel]} des Bons {bon['BON_ID']} "
                          f"ergeben nicht UMS_BRUTTO {brutto}", zeile=bon["_zeile"], spalte="BASISWAEH_BETRAG"))
    # Je Bon mit Positions-Steuerzeilen ueber alle Schluessel beider Seiten: ein ganz fehlender Schluessel zaehlt 0.
    bons_mit_positionen = {(z, bon) for (z, bon, _) in pos_ust}
    for z, bon in sorted(bons_mit_positionen):
        schluessel_beider = {k for (zz, b, k) in bon_ust_schluessel if (zz, b) == (z, bon)} | {
            k for (zz, b, k) in pos_ust if (zz, b) == (z, bon)}
        for k in sorted(schluessel_beider):
            soll, ist = bon_ust_schluessel.get((z, bon, k), Decimal("0")), pos_ust.get((z, bon, k), Decimal("0"))
            if abs(ist - soll) > _TOLERANZ:
                melde(Meldung("summe", "lines_vat.csv", f"Positionen des Bons {bon} mit Schluessel {k} ergeben "
                              f"{ist} statt {soll}", spalte="POS_BRUTTO"))

    # Kassenabschluss
    zahlarten: dict[tuple, Decimal] = defaultdict(Decimal)
    bar: dict[tuple, Decimal] = defaultdict(Decimal)
    for s in t.get("payment.csv", []):
        zahlarten[_z(s)] += _d(s, "Z_ZAHLART_BETRAG")
        if s.get("ZAHLART_TYP") == "Bar":
            bar[_z(s)] += _d(s, "Z_ZAHLART_BETRAG")
    for z, s in abschluesse.items():
        if abs(zahlarten[z] - _d(s, "Z_SE_ZAHLUNGEN")) > _TOLERANZ:
            melde(Meldung("kassenabschluss", "cashpointclosing.csv", f"Z_SE_ZAHLUNGEN {_d(s, 'Z_SE_ZAHLUNGEN')} ist "
                          f"nicht die Summe der Zahlarten {zahlarten[z]}", zeile=s["_zeile"], spalte="Z_SE_ZAHLUNGEN"))
        if abs(bar[z] - _d(s, "Z_SE_BARZAHLUNGEN")) > _TOLERANZ:
            melde(Meldung("kassenabschluss", "cashpointclosing.csv", f"Z_SE_BARZAHLUNGEN {_d(s, 'Z_SE_BARZAHLUNGEN')} "
                          f"ist nicht die Summe der Zahlart Bar {bar[z]}", zeile=s["_zeile"],
                          spalte="Z_SE_BARZAHLUNGEN"))
        eigene = {bon_id for (zz, bon_id) in bons if zz == z}
        for name in ("Z_START_ID", "Z_ENDE_ID"):
            if s.get(name) and s[name] not in eigene:
                melde(Meldung("kassenabschluss", "cashpointclosing.csv", f"{name} {s[name]} ist kein Bon dieses "
                              f"Abschlusses", zeile=s["_zeile"], spalte=name))
    gesehen: set[tuple] = set()
    for s in t.get("transactions.csv", []):
        if (_z(s), s["BON_ID"]) in gesehen:
            melde(Meldung("kassenabschluss", "transactions.csv", f"BON_ID {s['BON_ID']} doppelt im Abschluss",
                          zeile=s["_zeile"], spalte="BON_ID"))
        gesehen.add((_z(s), s["BON_ID"]))
