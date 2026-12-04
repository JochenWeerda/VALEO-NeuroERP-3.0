"""Zuordnung Steuerkategorie -> Konten, UStVA-Kennzahlen, DATEV-BU (Steuer-Wave D1, Vorgabe 03.12.2026 Abschn. 9/10).

Eigenes, versioniertes Objekt je Mandant, Kontenrahmen, Kategorie, Richtung und Zeitraum, mit Freigabestatus:

- Die SKR03-Vorlage (``VORLAGE_SKR03``) enthaelt, was die Vorgabe bestaetigt: Konten des SKR03-Kontenrahmens 2026 und
  die UStVA-Kennzahlen des amtlichen Vordrucks 2026. DATEV-BU-Schluessel und nicht bestaetigte Konten bleiben leer -
  sie traegt die Kanzlei ein. Alles beginnt als **Entwurf**.
- ``freigeben`` verlangt eine vollstaendige Zeile (je Art und Richtung festgelegte Pflichtfelder) und haelt fest, wer
  wann warum freigegeben hat. Nur freigegebene Zuordnungen wirken (``aktuell``); unvollstaendige werden nie durch
  Standardkonten ersetzt.
- Freigegebene Zeilen sind unveraenderlich; eine Aenderung ist eine neue Zeile mit spaeterem ``gueltig_von``.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.finance.steuerfindung.kategorien import Art, kategorie

FELDER = ("erloes_konto", "aufwand_konto", "steuer_konto", "vorsteuer_konto", "kz_bemessung", "kz_steuer",
          "kz_vorsteuer", "datev_bu", "steuerschluessel")

_HINWEIS_1572 = "1572/1772 sind im SKR03 2026 nicht ausdruecklich nur 7-%-Konten - von der Kanzlei bestaetigen lassen."

#: (Kategorie, Richtung, Felder, Hinweis) - Quelle: Vorgabe 03.12.2026 (SKR03 2026, Vordruck USt 1 A 2026).
VORLAGE_SKR03: tuple[tuple[str, str, dict[str, str], Optional[str]], ...] = (
    ("DE_DOMESTIC_STANDARD", "verkauf", {"erloes_konto": "8400", "steuer_konto": "1776", "kz_bemessung": "81"}, None),
    ("DE_DOMESTIC_REDUCED", "verkauf", {"erloes_konto": "8300", "steuer_konto": "1771", "kz_bemessung": "86"}, None),
    ("DE_DOMESTIC_ZERO_RATE", "verkauf", {"kz_bemessung": "87"}, None),
    ("EU_INTRA_COMMUNITY_SUPPLY", "verkauf", {"erloes_konto": "8125", "kz_bemessung": "41"}, None),
    ("THIRD_COUNTRY_EXPORT", "verkauf", {"erloes_konto": "8120", "kz_bemessung": "43"}, None),
    ("DE_REVERSE_CHARGE", "verkauf", {"kz_bemessung": "60"}, None),
    ("NON_TAXABLE_IN_GERMANY", "verkauf", {"kz_bemessung": "45"},
     "EU-Dienstleistungen nach § 18b Satz 1 Nr. 2 UStG gehoeren in Kz 21."),
    ("DE_DOMESTIC_STANDARD", "einkauf", {"aufwand_konto": "3400", "vorsteuer_konto": "1576", "kz_vorsteuer": "66"},
     None),
    ("DE_DOMESTIC_REDUCED", "einkauf", {"aufwand_konto": "3300", "vorsteuer_konto": "1571", "kz_vorsteuer": "66"},
     None),
    ("DE_AGRICULTURE_FLAT_RATE", "einkauf", {"kz_vorsteuer": "66"},
     "Vorsteuer aus Rechnungen pauschalierender Landwirte: Kz 66 (77/76/80 betreffen eigene § 24-Umsaetze)."),
    ("DE_FORESTRY_FLAT_RATE", "einkauf", {"kz_vorsteuer": "66"}, None),
    ("EU_INTRA_COMMUNITY_ACQUISITION_STANDARD", "einkauf",
     {"aufwand_konto": "3425", "steuer_konto": "1774", "vorsteuer_konto": "1574", "kz_bemessung": "89",
      "kz_vorsteuer": "61"}, None),
    ("EU_INTRA_COMMUNITY_ACQUISITION_REDUCED", "einkauf",
     {"aufwand_konto": "3420", "steuer_konto": "1772", "vorsteuer_konto": "1572", "kz_bemessung": "93",
      "kz_vorsteuer": "61"}, _HINWEIS_1572),
    ("EU_REVERSE_CHARGE_SERVICES", "einkauf", {"kz_bemessung": "46", "kz_steuer": "47", "kz_vorsteuer": "67"}, None),
    ("DE_REVERSE_CHARGE", "einkauf", {"kz_bemessung": "84", "kz_steuer": "85", "kz_vorsteuer": "67"},
     "Kz 84/85 fuer § 13b Abs. 2 Nr. 1, 2 und 4-12; Grunderwerb (Nr. 3) Kz 73/74."),
    ("THIRD_COUNTRY_IMPORT", "einkauf", {"kz_vorsteuer": "62"}, "Abziehbare Einfuhrumsatzsteuer."),
    ("DE_SMALL_BUSINESS", "einkauf", {}, "Ohne Vorsteuer."),
)


def pflichtfelder(kat: str, richtung: str) -> tuple[str, ...]:
    """Was vor der Freigabe gefuellt sein muss - je Art der Kategorie und Richtung."""
    art = kategorie(kat).art
    if richtung == "verkauf":
        if art == Art.STEUERPFLICHTIG:
            return ("erloes_konto", "steuer_konto", "kz_bemessung", "datev_bu")
        return ("erloes_konto", "kz_bemessung", "datev_bu")
    if art in (Art.ERWERB, Art.REVERSE_CHARGE):
        return ("aufwand_konto", "steuer_konto", "vorsteuer_konto", "kz_bemessung", "kz_vorsteuer", "datev_bu")
    if art == Art.EINFUHR:
        return ("vorsteuer_konto", "kz_vorsteuer")
    if art == Art.KLEINUNTERNEHMER:
        return ("aufwand_konto",)
    return ("aufwand_konto", "vorsteuer_konto", "kz_vorsteuer", "datev_bu")


def fehlende_felder(zeile: dict[str, Any]) -> list[str]:
    return [f for f in pflichtfelder(zeile["kategorie"], zeile["richtung"]) if not (zeile.get(f) or "").strip()]


def richte_vorlage_ein(db: Session, tenant_id: str, kontenrahmen: str = "SKR03",
                       gueltig_von: date = date(2026, 1, 1)) -> int:
    """SKR03-Vorlage als Entwurf anlegen (Bestehendes bleibt); liefert die Anzahl neuer Zeilen."""
    if kontenrahmen != "SKR03":
        return 0  # SKR04 und individuelle Rahmen: Zuordnung pflegt die Kanzlei, keine geratene Vorlage
    anzahl = 0
    for kat, richtung, felder, hinweis in VORLAGE_SKR03:
        anzahl += db.execute(text(
            "INSERT INTO domain_erp.steuerzuordnungen (tenant_id, kontenrahmen, kategorie, richtung, gueltig_von, "
            "erloes_konto, aufwand_konto, steuer_konto, vorsteuer_konto, kz_bemessung, kz_steuer, kz_vorsteuer, "
            "quelle, hinweis) VALUES (:t, :rahmen, :kat, :richtung, :von, :erloes_konto, :aufwand_konto, "
            ":steuer_konto, :vorsteuer_konto, :kz_bemessung, :kz_steuer, :kz_vorsteuer, :quelle, :hinweis) "
            "ON CONFLICT DO NOTHING"),
            {"t": tenant_id, "rahmen": kontenrahmen, "kat": kat, "richtung": richtung, "von": gueltig_von,
             **{f: felder.get(f) for f in ("erloes_konto", "aufwand_konto", "steuer_konto", "vorsteuer_konto",
                                           "kz_bemessung", "kz_steuer", "kz_vorsteuer")},
             "quelle": "Vorgabe Steuerfindung 03.12.2026 (SKR03 2026, Vordruck USt 1 A 2026)",
             "hinweis": hinweis}).rowcount
    return anzahl


def liste(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    zeilen = db.execute(text(
        "SELECT * FROM domain_erp.steuerzuordnungen WHERE tenant_id = :t "
        "ORDER BY richtung, kategorie, gueltig_von"), {"t": tenant_id}).mappings().fetchmany(500)
    return [{**{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in z.items()},
             "fehlend": fehlende_felder(dict(z))} for z in zeilen]


def _zeile(db: Session, tenant_id: str, kennung: str) -> dict[str, Any]:
    zeile = db.execute(text("SELECT * FROM domain_erp.steuerzuordnungen WHERE tenant_id = :t AND id = :id FOR UPDATE"),
                       {"t": tenant_id, "id": kennung}).mappings().first()
    if not zeile:
        raise EntityNotFoundError("Steuerzuordnung", kennung)
    return dict(zeile)


def aendern(db: Session, tenant_id: str, kennung: str, werte: dict[str, Optional[str]]) -> dict[str, Any]:
    """Felder eines Entwurfs setzen; freigegebene Zeilen sind unveraenderlich."""
    zeile = _zeile(db, tenant_id, kennung)
    if zeile["freigabe"] != "entwurf":
        raise ValidationFailedError("Freigegebene Zuordnungen werden nicht geaendert - neue Zeile mit spaeterem "
                                    "Gueltigkeitsbeginn anlegen.")
    neu = {k: (v.strip() or None if isinstance(v, str) else v) for k, v in werte.items() if k in FELDER}
    if neu:
        satz = ", ".join(f"{k} = :{k}" for k in neu)
        db.execute(text(f"UPDATE domain_erp.steuerzuordnungen SET {satz} WHERE tenant_id = :t AND id = :id"),  # nosec B608 - Spalten aus FELDER
                   {**neu, "t": tenant_id, "id": kennung})
    return {**zeile, **neu, "fehlend": fehlende_felder({**zeile, **neu})}


def freigeben(db: Session, tenant_id: str, kennung: str, wer: str, grund: str) -> dict[str, Any]:
    """Fachliche Freigabe: nur vollstaendig, mit Begruendung, festgehalten wer und wann."""
    if len((grund or "").strip()) < 5:
        raise ValidationFailedError("Die Freigabe braucht eine Begruendung (mindestens 5 Zeichen).")
    zeile = _zeile(db, tenant_id, kennung)
    if zeile["freigabe"] != "entwurf":
        raise ValidationFailedError(f"Zuordnung ist bereits {zeile['freigabe']}.")
    fehlend = fehlende_felder(zeile)
    if fehlend:
        raise ValidationFailedError(f"Zuordnung unvollstaendig - es fehlen: {', '.join(fehlend)}.")
    db.execute(text(
        "UPDATE domain_erp.steuerzuordnungen SET freigabe = 'freigegeben', freigegeben_von = :wer, "
        "freigegeben_am = now(), freigabe_grund = :grund WHERE tenant_id = :t AND id = :id"),
        {"t": tenant_id, "id": kennung, "wer": wer, "grund": grund.strip()})
    return {**zeile, "freigabe": "freigegeben", "freigegeben_von": wer}


def aktuell(db: Session, tenant_id: str, kat: str, richtung: str, am: date,
            kontenrahmen: str = "SKR03") -> Optional[dict[str, Any]]:
    """Freigegebene Zuordnung zum Datum oder ``None`` (dann bleibt es beim Hinweis, kein Standardkonto)."""
    zeile = db.execute(text(
        "SELECT * FROM domain_erp.steuerzuordnungen WHERE tenant_id = :t AND kontenrahmen = :r AND kategorie = :k "
        "AND richtung = :ri AND freigabe = 'freigegeben' AND gueltig_von <= :am "
        "AND (gueltig_bis IS NULL OR gueltig_bis >= :am) ORDER BY gueltig_von DESC LIMIT 1"),
        {"t": tenant_id, "r": kontenrahmen, "k": kat, "ri": richtung, "am": am}).mappings().first()
    return dict(zeile) if zeile else None
