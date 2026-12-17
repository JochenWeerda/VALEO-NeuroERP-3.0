"""Generischer Datei-Provider des Herstellerkatalog-Frameworks (ADR artikelvarianten-katalogquellen-20261215, Punkt 30).

Liest CSV, Excel (xlsx), JSON, XML und PDF ueber eine je Dateiquelle konfigurierte Feldzuordnung (Zielfeld -> Spalte,
Pfad oder XML-Element). Uebernommen werden nur zugeordnete Felder (Datenminimierung); jedes Zielfeld ist typisiert
(Text, Zahl, Datum, GTIN, Liste). Fehlerhafte Zeilen werden mit Zeilennummer gemeldet und uebersprungen - der Lauf
bricht deshalb nicht ab. Kein Import je Hersteller: Saatgut, Pflanzenschutz, Produkt und Preis unterscheiden sich nur
in ihren Zielfeldern; Merkmale weiterer Warenarten (Duenger, Futter, Siliermittel ...) laufen ueber ``merkmal:<name>``.

PDF (K5): ``lesart`` ``tabelle`` liest die Tabellen der Datei ohne KI (Kopfzeile wie bei Excel, Folgeseiten mit
wiederholtem Kopf); ``ki`` gibt den Text an das LLM-Gateway des Mandanten, das je Datensatz nur die Spalten der
Feldzuordnung als JSON zurueckgibt. Solche Saetze tragen ``ki_vorschlag`` - sie sind Vorschlaege, die Uebernahme in
Artikel bleibt eine Entscheidung im Abgleich. Der Dateiinhalt ist fremder Text und nie Anweisung.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Optional

from app.services.katalog.provider import KatalogSatz, Rohstand

MAX_ZEILEN = 200_000
MAX_FEHLERMELDUNGEN = 50
FORMATE = ("csv", "xlsx", "json", "xml", "pdf")
PDF_LESARTEN = ("tabelle", "ki")
PDF_MAX_SEITEN = 60
KI_MAX_ZEICHEN = 60_000
EINTRAGSTYPEN = ("psm_mittel", "sorte", "produkt", "preis")

# Zielfeld: (Typ, Bezeichnung, Eintragstypen; None = alle)
_ALLE = None
ZIELFELDER: dict[str, tuple[str, str, Optional[tuple[str, ...]]]] = {
    "externe_id": ("text", "Artikelnummer der Quelle", _ALLE),
    "bezeichnung": ("text", "Bezeichnung", _ALLE),
    "hersteller": ("text", "Hersteller", _ALLE),
    "hersteller_nr": ("text", "Herstellernummer", _ALLE),
    "gtin": ("gtin", "GTIN/EAN", _ALLE),
    "gebinde": ("text", "Gebinde (Text)", _ALLE),
    "gebinde_menge": ("zahl", "Gebindemenge", _ALLE),
    "gebinde_einheit": ("text", "Gebindeeinheit", _ALLE),
    "verpackungseinheit": ("text", "Verpackungseinheit", _ALLE),
    "sdb_url": ("text", "Sicherheitsdatenblatt (Fundstelle)", _ALLE),
    "gueltig_bis": ("datum", "Gueltig bis", _ALLE),
    "warengruppe": ("text", "Warengruppe der Quelle", _ALLE),
    "beschreibung": ("text", "Beschreibung", _ALLE),
    # Saatgut
    "sorte": ("text", "Sorte", ("sorte",)),
    "fruchtart": ("text", "Fruchtart", ("sorte",)),
    "zuechter": ("text", "Zuechter (Unternehmen)", ("sorte",)),
    "reifezahl": ("text", "Reifezahl S/K", ("sorte",)),
    "beizung": ("text", "Beizung", ("sorte",)),
    "koerner_je_eh": ("zahl", "Koerner je Einheit", ("sorte",)),
    "z_lizenzgebuehr": ("zahl", "Z-Lizenzgebuehr", ("sorte",)),
    "wirtschaftsjahr": ("text", "Wirtschaftsjahr", ("sorte", "produkt", "preis")),
    "stv_code": ("text", "STV-Zahlencode", ("sorte",)),
    "bsa_nr": ("text", "BSA-Sortennummer", ("sorte",)),
    # Pflanzenschutz
    "handelsbezeichnung": ("text", "Handelsbezeichnung", ("psm_mittel",)),
    "zulassungsnummer": ("text", "BVL-Zulassungsnummer", ("psm_mittel",)),
    "wirkstoffe": ("liste", "Wirkstoffe", ("psm_mittel",)),
    "wirkstoffgehalte": ("liste", "Wirkstoffgehalte", ("psm_mittel",)),
    "formulierung": ("text", "Formulierung", ("psm_mittel",)),
    "zulassungsende": ("datum", "Zulassungsende", ("psm_mittel",)),
    # Preis
    "preis": ("zahl", "Preis", ("preis",)),
    "waehrung": ("text", "Waehrung", ("preis",)),
    "preiseinheit": ("text", "Preiseinheit", ("preis",)),
    "gueltig_ab": ("datum", "Gueltig ab", ("preis",)),
    "staffel_ab": ("zahl", "Staffel ab Menge", ("preis",)),
}
_MERKMAL = re.compile(r"^merkmal:[a-z0-9_]{1,40}$")
_GEMEINSAM_PFLICHT = ("externe_id", "bezeichnung")


class ZuordnungUngueltig(ValueError):
    """Feldzuordnung oder Leseeinstellungen passen nicht zum Eintragstyp oder Format."""


def zielfelder(eintragstyp: str) -> list[dict[str, str]]:
    if eintragstyp not in EINTRAGSTYPEN:
        raise ZuordnungUngueltig(f"Eintragstyp {eintragstyp!r} unbekannt")
    return [{"feld": f, "typ": typ, "bezeichnung": bez} for f, (typ, bez, nur) in ZIELFELDER.items()
            if nur is None or eintragstyp in nur]


def zuordnung_pruefen(eintragstyp: str, zuordnung: dict[str, Any], format_: str,
                      einstellungen: dict[str, Any]) -> dict[str, str]:
    """Gibt die bereinigte Zuordnung zurueck oder wirft ``ZuordnungUngueltig``."""
    if format_ not in FORMATE:
        raise ZuordnungUngueltig(f"Format {format_!r} unbekannt. Erlaubt: {', '.join(FORMATE)}")
    erlaubt = {z["feld"] for z in zielfelder(eintragstyp)}
    if not isinstance(zuordnung, dict):
        raise ZuordnungUngueltig("Die Feldzuordnung ist ein Objekt Zielfeld -> Spalte.")
    bereinigt: dict[str, str] = {}
    for ziel, spalte in zuordnung.items():
        if ziel not in erlaubt and not _MERKMAL.match(str(ziel)):
            raise ZuordnungUngueltig(f"Zielfeld {ziel!r} gibt es fuer {eintragstyp} nicht (merkmal:<name> fuer Merkmale).")
        if not isinstance(spalte, str) or not spalte.strip() or len(spalte) > 200:
            raise ZuordnungUngueltig(f"Zielfeld {ziel}: Spalte oder Pfad fehlt.")
        bereinigt[ziel] = spalte.strip()
    fehlend = [f for f in _GEMEINSAM_PFLICHT if f not in bereinigt]
    if fehlend:
        raise ZuordnungUngueltig(f"Pflichtzuordnung fehlt: {', '.join(fehlend)}")
    if format_ == "pdf" and einstellungen.get("lesart", "tabelle") not in PDF_LESARTEN:
        raise ZuordnungUngueltig("PDF-Lesart ist 'tabelle' oder 'ki'.")
    if format_ == "xml" and not str(einstellungen.get("datensatz") or "").strip():
        raise ZuordnungUngueltig("XML braucht in den Einstellungen das Datensatz-Element ('datensatz').")
    if einstellungen.get("dezimal", ",") not in (",", "."):
        raise ZuordnungUngueltig("Dezimalzeichen ist ',' oder '.'.")
    return bereinigt


# ------------------------------------------------------------------------------------------------ Werte

def _text(wert: Any) -> Optional[str]:
    if wert is None:
        return None
    if isinstance(wert, float) and wert.is_integer():
        wert = int(wert)
    text = str(wert).strip()
    return text or None


def _zahl(wert: Any, dezimal: str) -> Optional[str]:
    if isinstance(wert, (int, float, Decimal)) and not isinstance(wert, bool):
        return format(Decimal(str(wert)).normalize(), "f")
    text = _text(wert)
    if text is None:
        return None
    text = text.replace(" ", "").replace(" ", "")
    text = text.replace(".", "").replace(",", ".") if dezimal == "," else text.replace(",", "")
    try:
        return format(Decimal(text).normalize(), "f")
    except InvalidOperation as exc:
        raise ValueError(f"keine Zahl: {wert!r}") from exc


def _datum(wert: Any) -> Optional[str]:
    if isinstance(wert, datetime):
        return wert.date().isoformat()
    if isinstance(wert, date):
        return wert.isoformat()
    text = _text(wert)
    if text is None:
        return None
    for muster in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(text[:10], muster).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"kein Datum: {wert!r}")


def _gtin(wert: Any) -> Optional[str]:
    from app.services.artikel_kennungen import gtin_gueltig

    text = _text(wert)
    if text is None:
        return None
    if not gtin_gueltig(text):
        raise ValueError(f"GTIN {text} mit falscher Pruefziffer")
    return text


def _liste(wert: Any) -> Optional[list[str]]:
    text = _text(wert)
    if text is None:
        return None
    return [t.strip() for t in re.split(r"[;|]", text) if t.strip()]


def _wandler(typ: str, dezimal: str) -> Callable[[Any], Any]:
    return {"text": _text, "zahl": lambda w: _zahl(w, dezimal), "datum": _datum, "gtin": _gtin,
            "liste": _liste}[typ]


# ------------------------------------------------------------------------------------------------ Lesen

def _csv_zeilen(inhalt: bytes, einstellungen: dict[str, Any]) -> list[dict[str, Any]]:
    kodierung = einstellungen.get("kodierung") or "utf-8-sig"
    if kodierung not in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        raise ZuordnungUngueltig(f"Kodierung {kodierung!r} nicht unterstuetzt")
    text = inhalt.decode(kodierung)
    trenner = einstellungen.get("trennzeichen")
    if not trenner:
        try:
            trenner = csv.Sniffer().sniff(text[:4096], delimiters=";,\t|").delimiter
        except csv.Error:
            trenner = ";"
    return list(csv.DictReader(io.StringIO(text), delimiter=trenner))


def _xlsx_zeilen(inhalt: bytes, einstellungen: dict[str, Any]) -> list[dict[str, Any]]:
    from openpyxl import load_workbook

    mappe = load_workbook(io.BytesIO(inhalt), read_only=True, data_only=True)
    try:
        blatt = mappe[einstellungen["blatt"]] if einstellungen.get("blatt") else mappe.worksheets[0]
        kopf_nr = int(einstellungen.get("kopfzeile") or 1)
        zeilen = blatt.iter_rows(min_row=kopf_nr, values_only=True)
        kopf = [_text(k) or f"spalte_{i + 1}" for i, k in enumerate(next(zeilen, ()))]
        ergebnis = []
        for zeile in zeilen:
            if all(w is None or str(w).strip() == "" for w in zeile):
                continue
            ergebnis.append(dict(zip(kopf, zeile)))
            if len(ergebnis) > MAX_ZEILEN:
                break
        return ergebnis
    finally:
        mappe.close()


def _pdf_tabellen(inhalt: bytes, einstellungen: dict[str, Any]) -> list[dict[str, Any]]:
    """Tabellen aller Seiten; der Kopf kommt aus der ersten Tabelle, wiederholte Koepfe der Folgeseiten entfallen."""
    import pdfplumber

    kopf_nr = int(einstellungen.get("kopfzeile") or 1)
    kopf: Optional[list[str]] = None
    ergebnis: list[dict[str, Any]] = []
    with pdfplumber.open(io.BytesIO(inhalt)) as pdf:
        for seite in pdf.pages[:PDF_MAX_SEITEN]:
            for tabelle in seite.extract_tables():
                zeilen = [[_text(w) for w in z] for z in tabelle if z]
                if kopf is None:
                    if len(zeilen) < kopf_nr:
                        continue
                    kopf = [k or f"spalte_{i + 1}" for i, k in enumerate(zeilen[kopf_nr - 1])]
                    zeilen = zeilen[kopf_nr:]
                for zeile in zeilen:
                    if [w or f"spalte_{i + 1}" for i, w in enumerate(zeile)] == kopf or not any(zeile):
                        continue
                    ergebnis.append(dict(zip(kopf, zeile)))
                    if len(ergebnis) > MAX_ZEILEN:
                        return ergebnis
    if kopf is None:
        raise ZuordnungUngueltig("Die PDF-Datei enthaelt keine lesbare Tabelle; Lesart 'ki' waehlen.")
    return ergebnis


def pdf_text(inhalt: bytes) -> str:
    """Seitentext fuer die KI-Lesart, begrenzt auf ``KI_MAX_ZEICHEN``."""
    import pdfplumber

    teile: list[str] = []
    laenge = 0
    with pdfplumber.open(io.BytesIO(inhalt)) as pdf:
        for nr, seite in enumerate(pdf.pages[:PDF_MAX_SEITEN], start=1):
            text = (seite.extract_text() or "").strip()
            if not text:
                continue
            teile.append(f"--- Seite {nr} ---\n{text}")
            laenge += len(text)
            if laenge >= KI_MAX_ZEICHEN:
                break
    return "\n".join(teile)[:KI_MAX_ZEICHEN]


#: KI-Leser: (Seitentext, Spaltennamen) -> Datensaetze mit genau diesen Schluesseln
KiLeser = Callable[[str, list[str]], list[dict[str, Any]]]


def _pfad(daten: Any, pfad: str) -> Any:
    for teil in [p for p in pfad.split(".") if p]:
        if isinstance(daten, dict):
            daten = daten.get(teil)
        elif isinstance(daten, list) and teil.isdigit() and int(teil) < len(daten):
            daten = daten[int(teil)]
        else:
            return None
    return daten


def _json_zeilen(inhalt: bytes, einstellungen: dict[str, Any]) -> list[dict[str, Any]]:
    daten = json.loads(inhalt.decode("utf-8-sig"))
    liste = _pfad(daten, einstellungen.get("datensatzpfad") or "")
    if not isinstance(liste, list):
        raise ZuordnungUngueltig("Der Datensatzpfad zeigt nicht auf eine Liste.")
    return [z for z in liste if isinstance(z, dict)]


class _XmlSatz(dict):
    """Ein XML-Datensatz; Spalten sind Kindpfade (``a/b``) oder Attribute (``@attr``)."""


def _xml_zeilen(inhalt: bytes, einstellungen: dict[str, Any]) -> list[dict[str, Any]]:
    from defusedxml import ElementTree  # keine Entitaeten, keine externen DTDs

    wurzel = ElementTree.fromstring(inhalt)
    satz = str(einstellungen["datensatz"]).strip()
    ergebnis = []
    for element in wurzel.iter(satz):
        eintrag = _XmlSatz()
        eintrag["__element__"] = element
        ergebnis.append(eintrag)
    return ergebnis


def _xml_wert(element: Any, spalte: str) -> Any:
    if spalte.startswith("@"):
        return element.get(spalte[1:])
    if "/@" in spalte:
        pfad, attr = spalte.split("/@", 1)
        kind = element.find(pfad)
        return kind.get(attr) if kind is not None else None
    kind = element.find(spalte)
    return kind.text if kind is not None else None


_LESER = {"csv": _csv_zeilen, "xlsx": _xlsx_zeilen, "json": _json_zeilen, "xml": _xml_zeilen, "pdf": _pdf_tabellen}


@dataclass
class DateiProvider:
    """Provider fuer eine hochgeladene Datei einer Dateiquelle (Protokoll ``Provider`` aus ``provider.py``)."""

    quelle: str
    format: str
    eintragstyp: str
    zuordnung: dict[str, str]
    einstellungen: dict[str, Any]
    inhalt: bytes
    stand: Optional[str] = None
    ki_leser: Optional[KiLeser] = None
    fehlerhaft: list[str] = field(default_factory=list)
    anzahl_fehlerhaft: int = 0

    def _wert(self, zeile: dict[str, Any], spalte: str) -> Any:
        if isinstance(zeile, _XmlSatz):
            return _xml_wert(zeile["__element__"], spalte)
        if self.format == "json":
            return _pfad(zeile, spalte)
        return zeile.get(spalte)

    def _fehler(self, nr: int, meldung: str) -> None:
        self.anzahl_fehlerhaft += 1
        if len(self.fehlerhaft) < MAX_FEHLERMELDUNGEN:
            self.fehlerhaft.append(f"Zeile {nr}: {meldung}")

    def zuordnen(self, zeile: dict[str, Any], nr: int) -> Optional[dict[str, Any]]:
        dezimal = self.einstellungen.get("dezimal", ",")
        satz: dict[str, Any] = {}
        merkmale: dict[str, Any] = {}
        for ziel, spalte in self.zuordnung.items():
            typ = ZIELFELDER[ziel][0] if ziel in ZIELFELDER else "text"
            try:
                wert = _wandler(typ, dezimal)(self._wert(zeile, spalte))
            except ValueError as exc:
                self._fehler(nr, f"{ziel}: {exc}")
                return None
            if wert is None:
                continue
            if ziel.startswith("merkmal:"):
                merkmale[ziel.split(":", 1)[1]] = wert
            else:
                satz[ziel] = wert
        if merkmale:
            satz["merkmale"] = merkmale
        fehlend = [f for f in _GEMEINSAM_PFLICHT if not satz.get(f)]
        if fehlend:
            self._fehler(nr, f"leer: {', '.join(fehlend)}")
            return None
        if len(satz["externe_id"]) > 80 or len(satz["bezeichnung"]) > 255:
            self._fehler(nr, "Artikelnummer (80) oder Bezeichnung (255) zu lang")
            return None
        return satz

    @property
    def ki(self) -> bool:
        return self.format == "pdf" and self.einstellungen.get("lesart") == "ki"

    def _zeilen(self) -> list[dict[str, Any]]:
        if not self.ki:
            return _LESER[self.format](self.inhalt, self.einstellungen)
        if self.ki_leser is None:
            raise ZuordnungUngueltig("Die KI-Lesart braucht das LLM-Gateway des Mandanten.")
        text = pdf_text(self.inhalt)
        if not text:
            raise ZuordnungUngueltig("Die PDF-Datei enthaelt keinen Text (Scan ohne Texterkennung?).")
        spalten = sorted(set(self.zuordnung.values()))
        zeilen = self.ki_leser(text, spalten)
        # Nur die erfragten Spalten - alles Weitere aus der Antwort wird verworfen (Datenminimierung)
        return [{k: z.get(k) for k in spalten} for z in zeilen if isinstance(z, dict)]

    def abrufen(self) -> Rohstand:
        zeilen = self._zeilen()
        if len(zeilen) > MAX_ZEILEN:
            raise ZuordnungUngueltig(f"Mehr als {MAX_ZEILEN} Zeilen; Datei teilen.")
        erste = {"csv": 2, "xlsx": int(self.einstellungen.get("kopfzeile") or 1) + 1}.get(self.format, 1)
        saetze = [s for s in (self.zuordnen(z, erste + i) for i, z in enumerate(zeilen)) if s is not None]
        if not saetze:
            # Eine leere oder unpassende Datei darf nicht den ganzen Bestand als entfallen melden.
            raise ZuordnungUngueltig("Keine gueltigen Datensaetze. " + "; ".join(self.fehlerhaft[:5]))
        return Rohstand(stand=self.stand, saetze=saetze)

    def normalisieren(self, roh: dict[str, Any], heute: date) -> Optional[KatalogSatz]:
        daten = {k: v for k, v in roh.items() if k not in ("externe_id", "bezeichnung")}
        if self.ki:
            daten["ki_vorschlag"] = True
        bis = roh.get("gueltig_bis") or roh.get("zulassungsende")
        gueltig_bis = date.fromisoformat(bis) if bis else None
        status = "abgelaufen" if gueltig_bis and gueltig_bis < heute else "aktiv"
        return KatalogSatz(self.eintragstyp, roh["externe_id"], roh["bezeichnung"], daten, gueltig_bis, status)


__all__ = ["DateiProvider", "EINTRAGSTYPEN", "FORMATE", "ZIELFELDER", "ZuordnungUngueltig", "zielfelder",
           "zuordnung_pruefen"]
