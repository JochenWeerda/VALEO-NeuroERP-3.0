"""Amtliche Waehrungskurse fuer Belege in fremder Waehrung (Nutzervorgabe 03.12.2026).

Zwei Kursarten, beide aus amtlichen Quellen, gespeichert in ``domain_erp.exchange_rates`` (1 EUR = ``rate`` Fremdwaehrung):

- ``UST_MONAT`` - Umsatzsteuer-Umrechnungskurs des BMF fuer einen Monat (§ 16 Abs. 6 UStG). Mit ihm rechnet der Beleg
  Umsatzsteuer und Vorsteuer in Euro um; massgeblich ist der Monat der Leistung (bzw. der Vereinnahmung vor der
  Leistung). Quelle: BMF-Datenportal, Datenlizenz Deutschland - Namensnennung 2.0, monatlich am ersten Werktag.
- ``EZB_REFERENZ`` - Euro-Referenzkurs der EZB fuer einen Tag: Handelskurs (Preise in Belegwaehrung), nie
  endgueltiger Steuerkurs (Vorgabe 03.12.2026).

Was ein Beleg verwendet hat, haelt er selbst fest (Kurs, Kursart, Stichtag, Quelle) - ein spaeter geaenderter Kurs
aendert keinen ausgestellten Beleg.
"""
from __future__ import annotations

import csv
import io
import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Iterable, Optional
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

UST_MONAT = "UST_MONAT"
EZB_REFERENZ = "EZB_REFERENZ"

BMF_QUELLE = "BMF Umsatzsteuer-Umrechnungskurse (§ 16 Abs. 6 UStG)"
EZB_QUELLE = "EZB Euro-Referenzkurs"
BMF_URL = ("https://www.bundesfinanzministerium.de/Datenportal/Daten/offene-daten/steuern-zoelle/"
           "umsatzsteuer-umrechnungskurse/datensaetze/uu-kurse-{jahr}-csv.csv?__blob=publicationFile")
EZB_URL = "https://data-api.ecb.europa.eu/service/data/EXR/D..EUR.SP00.A"

_BMF_WERT = re.compile(r"^\s*([\d.]+,\d+)\s+([A-Z]{3})\s*$")


@dataclass(frozen=True)
class Kurs:
    waehrung: str
    stichtag: date  # UST_MONAT: erster Tag des Monats
    kurs: Decimal  # 1 EUR = kurs Fremdwaehrung
    art: str

    @property
    def quelle(self) -> str:
        return BMF_QUELLE if self.art == UST_MONAT else EZB_QUELLE

    @property
    def beschreibung(self) -> str:
        """Angabe fuer den Beleg, z. B. "1 EUR = 1,0856 USD, BMF ... Dezember 2026"."""
        wert = format(self.kurs.normalize(), "f").replace(".", ",")
        wann = f"{_MONATE[self.stichtag.month - 1]} {self.stichtag.year}" if self.art == UST_MONAT \
            else f"{self.stichtag:%d.%m.%Y}"
        return f"1 EUR = {wert} {self.waehrung}, {self.quelle}, {wann}"


_MONATE = ("Januar", "Februar", "Maerz", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
           "Dezember")


def bmf_kurse_lesen(inhalt: bytes, jahr: int) -> list[Kurs]:
    """Jahresdatei des BMF (CSV, ISO-8859-1, Semikolon): je Land eine Zeile, je Monat "1,0856 USD"."""
    zeilen = list(csv.reader(io.StringIO(inhalt.decode("latin-1")), delimiter=";"))
    kopf = next((i for i, z in enumerate(zeilen) if z and z[0].strip() == "Land"), None)
    if kopf is None:
        raise ValueError("BMF-Kursdatei ohne Kopfzeile 'Land' - Format geaendert?")
    kurse: list[Kurs] = []
    for zeile in zeilen[kopf + 1:]:
        for monat, zelle in enumerate(zeile[2:14], start=1):
            treffer = _BMF_WERT.match(zelle or "")
            if not treffer:
                continue
            wert = Decimal(treffer.group(1).replace(".", "").replace(",", "."))
            kurse.append(Kurs(treffer.group(2), date(jahr, monat, 1), wert, UST_MONAT))
    return kurse


def ezb_kurse_lesen(inhalt: str) -> list[Kurs]:
    """CSV der EZB-Daten-API (format=csvdata): Spalten CURRENCY, TIME_PERIOD, OBS_VALUE."""
    kurse = []
    for zeile in csv.DictReader(io.StringIO(inhalt)):
        try:
            wert = Decimal(zeile["OBS_VALUE"])
        except (InvalidOperation, KeyError, TypeError):
            continue
        if zeile.get("CURRENCY_DENOM") == "EUR" and wert.is_finite() and wert > 0:
            kurse.append(Kurs(zeile["CURRENCY"], date.fromisoformat(zeile["TIME_PERIOD"]), wert, EZB_REFERENZ))
    return kurse


def kurse_speichern(db: Session, tenant_id: str, kurse: Iterable[Kurs]) -> int:
    """Upsert je (Mandant, EUR, Waehrung, Stichtag, Kursart); liefert die Anzahl gespeicherter Kurse."""
    anzahl = 0
    for k in kurse:
        bis = date(k.stichtag.year, k.stichtag.month, monthrange(k.stichtag.year, k.stichtag.month)[1]) \
            if k.art == UST_MONAT else k.stichtag
        db.execute(text(
            """INSERT INTO domain_erp.exchange_rates (id, tenant_id, from_currency, to_currency, rate, valid_from,
                   valid_to, source, active, rate_date, rate_type, created_at, updated_at)
               VALUES (:id, :t, 'EUR', :w, :kurs, :von, :bis, :quelle, TRUE, :von, :art, now(), now())
               ON CONFLICT (tenant_id, from_currency, to_currency, rate_date, rate_type)
               DO UPDATE SET rate = EXCLUDED.rate, valid_to = EXCLUDED.valid_to, source = EXCLUDED.source,
                             active = TRUE, updated_at = now()"""),
            {"id": str(uuid4()), "t": tenant_id, "w": k.waehrung, "kurs": k.kurs, "von": k.stichtag, "bis": bis,
             "quelle": k.quelle, "art": k.art})
        anzahl += 1
    return anzahl


def kurs_fuer(db: Session, tenant_id: str, waehrung: str, stichtag: date,
              art: str = UST_MONAT) -> Optional[Kurs]:
    """``UST_MONAT``: BMF-Monatskurs des Stichtagsmonats oder ``None`` (steuerlich; kein Tageskurs-Ersatz).
    ``EZB_REFERENZ``: letzter EZB-Tageskurs bis zum Stichtag (Handelskurs, z. B. fuer Preise)."""
    if waehrung.upper() == "EUR":
        return Kurs("EUR", stichtag, Decimal("1"), art)
    if art == UST_MONAT:
        zeile = db.execute(text(
            "SELECT rate, rate_date FROM domain_erp.exchange_rates WHERE tenant_id = :t AND from_currency = 'EUR' "
            "AND to_currency = :w AND rate_type = :art AND rate_date = :monat AND active"),
            {"t": tenant_id, "w": waehrung.upper(), "art": UST_MONAT, "monat": stichtag.replace(day=1)}).first()
        if zeile:
            return Kurs(waehrung.upper(), zeile[1], Decimal(str(zeile[0])), UST_MONAT)
        # Kein Rueckfall auf den EZB-Tageskurs: der ist kein steuerlicher Kurs (Vorgabe 03.12.2026, Abschnitt 11).
        return None
    zeile = db.execute(text(
        "SELECT rate, rate_date FROM domain_erp.exchange_rates WHERE tenant_id = :t AND from_currency = 'EUR' "
        "AND to_currency = :w AND rate_type = :art AND rate_date <= :tag AND active ORDER BY rate_date DESC LIMIT 1"),
        {"t": tenant_id, "w": waehrung.upper(), "art": EZB_REFERENZ, "tag": stichtag}).first()
    return Kurs(waehrung.upper(), zeile[1], Decimal(str(zeile[0])), EZB_REFERENZ) if zeile else None


def kurse_abrufen(db: Session, tenant_id: str, jahr: int, ezb_tage: int = 10) -> dict[str, int]:
    """Laedt die BMF-Jahresdatei und die letzten EZB-Tageskurse aus den amtlichen Quellen und speichert sie."""
    import httpx

    kopf = {"User-Agent": "ERP-Kursimport"}
    bmf = httpx.get(BMF_URL.format(jahr=jahr), headers=kopf, timeout=30, follow_redirects=True)
    bmf.raise_for_status()
    ezb = httpx.get(EZB_URL, params={"lastNObservations": ezb_tage, "format": "csvdata"}, headers=kopf, timeout=30)
    ezb.raise_for_status()
    from app.services.beleg_umrechnung import abgleichen

    anzahl = {"ust_monat": kurse_speichern(db, tenant_id, bmf_kurse_lesen(bmf.content, jahr)),
              "ezb_referenz": kurse_speichern(db, tenant_id, ezb_kurse_lesen(ezb.text))}
    # Vorlaeufig freigegebene Fremdwaehrungsbelege mit dem jetzt vorhandenen Monatskurs abschliessen.
    return {**anzahl, "abgeglichen": abgleichen(db, tenant_id)}


def standardwaehrung(db: Session, tenant_id: str) -> str:
    """Standardwaehrung des Mandanten (Systemeinstellung ``standardwaehrung``), sonst EUR."""
    wert = db.execute(text("SELECT settings ->> 'standardwaehrung' FROM domain_shared.tenants WHERE id = :t"),
                      {"t": tenant_id}).scalar()
    return (wert or "EUR").upper()


def umrechnen(db: Session, tenant_id: str, betrag: Decimal, von: str, nach: str,
              stichtag: date) -> Optional[tuple[Decimal, str]]:
    """Betrag von einer Waehrung in eine andere ueber den EZB-Tageskurs (kaufmaennisch, nicht steuerlich);
    ``None``, wenn ein Kurs fehlt. Liefert (Betrag auf 4 Stellen, Angabe des Kurses)."""
    von, nach = von.upper(), nach.upper()
    if von == nach:
        return betrag, ""
    kurse = [kurs_fuer(db, tenant_id, w, stichtag, EZB_REFERENZ) for w in (von, nach)]
    if None in kurse:
        return None
    quelle, ziel = kurse
    wert = (Decimal(str(betrag)) / quelle.kurs * ziel.kurs).quantize(Decimal("0.0001"))
    angabe = " / ".join(k.beschreibung for k in kurse if k.waehrung != "EUR")
    return wert, angabe
