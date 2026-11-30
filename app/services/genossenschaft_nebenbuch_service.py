"""Mitglieder-Nebenbuch einer eG: Geschaeftsguthaben je Mitglied aus Einzelbewegungen (M3, ADR-087).

Das Nebenbuch steht neben Debitoren und Kreditoren und stimmt centgenau mit dem Hauptbuch ab: Die Summe aller
Guthaben ist der Saldo des Kontos der Rolle ``geschaeftsguthaben``. Gezeichnete Anteile kommen aus dem
Mitgliederregister (``genossenschaft_service``), eingezahlte Euro aus ``geno_guthabenbewegungen``.

* **Soll-Guthaben** = gezeichnete Anteile x Nennwert.
* **Offene Einzahlung** = was auf die gezeichneten Anteile noch nie eingezahlt (oder zugeschrieben) wurde.
* **Verlustminderung** = was eine Verlustabschreibung genommen hat und noch nicht wieder aufgefuellt ist.

Beides zusammen ist die Luecke, bis zu der Dividende und Rückvergütung zugeschrieben werden (Satzung § 42a, § 43).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.core.uuid7 import uuid7
from app.finance.ergebnisverwendung import NULL, Einzahlung, dividendenbasis
from app.finance.geschaeftsjahr import Geschaeftsjahr, geschaeftsjahr_am
from app.finance.satzungsprofil import Satzungsprofil
from app.services.genossenschaft_service import BESTANDSAUSDRUCK, BEWEGUNGEN, MITGLIEDER

GUTHABEN = "domain_shared.geno_guthabenbewegungen"

#: Anteilsbewegung -> Guthabenbewegung (Vorzeichen folgt der Art).
AUS_ANTEILSBEWEGUNG = {"ZEICHNUNG": "EINZAHLUNG", "ERHOEHUNG": "EINZAHLUNG", "TEILRUECKZAHLUNG": "RUECKZAHLUNG",
                       "VOLLRUECKZAHLUNG": "RUECKZAHLUNG", "UEBERTRAGUNG_AN": "UEBERTRAG_AN",
                       "UEBERTRAGUNG_AB": "UEBERTRAG_AB"}
ZUGANG = ("EINZAHLUNG", "UEBERTRAG_AN", "DIVIDENDE_ZUSCHREIBUNG", "RUECKVERGUETUNG_ZUSCHREIBUNG")
#: Was die Einzahlungspflicht erfuellt (alles ausser Verlustabschreibung und ihrer Wiederauffuellung).
ERFUELLT = ("EINZAHLUNG", "RUECKZAHLUNG", "UEBERTRAG_AN", "UEBERTRAG_AB", "DIVIDENDE_ZUSCHREIBUNG",
            "RUECKVERGUETUNG_ZUSCHREIBUNG")


@dataclass(frozen=True)
class Mitgliedskonto:
    mitglieds_id: str
    mitglieds_nr: str
    name: str
    anteile: int
    soll: Decimal
    guthaben: Decimal
    eingezahlt: Decimal
    verlust: Decimal

    @property
    def offene_einzahlung(self) -> Decimal:
        return max(self.soll - self.eingezahlt, NULL)

    @property
    def verlustminderung(self) -> Decimal:
        """Durch Verlust gemindert und noch nicht aufgefuellt (hoechstens bis zum Soll)."""
        return max(self.soll - self.guthaben - self.offene_einzahlung, NULL)


def schreibe_bewegung(db: Session, tenant_id: str, mitglieds_id: str, *, art: str, betrag: Decimal, datum: date,
                      quelle_id: str, journal_entry_id: str | None = None, bemerkung: str | None = None,
                      akteur: str | None = None) -> str:
    """Eine Guthabenbewegung festschreiben. ``betrag`` positiv; das Vorzeichen folgt der Art."""
    betrag = Decimal(str(betrag)).quantize(NULL)
    if betrag <= NULL:
        raise ConflictError("Eine Guthabenbewegung braucht einen Betrag groesser 0.")
    vorzeichen = 1 if art in ZUGANG else -1
    bewegung_id = str(uuid7())
    db.execute(text(
        f"INSERT INTO {GUTHABEN} (id, tenant_id, mitglieds_id, datum, art, betrag, journal_entry_id, quelle_id, "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "bemerkung, erfasst_von) VALUES (:id, :t, :m, :d, :a, :b, :j, :q, :bem, :von)"),
        {"id": bewegung_id, "t": tenant_id, "m": mitglieds_id, "d": datum, "a": art, "b": vorzeichen * betrag,
         "j": journal_entry_id, "q": quelle_id, "bem": bemerkung, "von": akteur})
    return bewegung_id


def aus_anteilsbewegung(db: Session, tenant_id: str, mitglieds_id: str, typ: str, wert: Decimal, datum: date,
                        bewegung_id: str, journal_entry_id: str | None, akteur: str | None) -> None:
    """Die Euro-Seite einer Anteilsbewegung - in derselben Transaktion wie die Bewegung selbst."""
    if Decimal(str(wert)) == 0:
        return
    schreibe_bewegung(db, tenant_id, mitglieds_id, art=AUS_ANTEILSBEWEGUNG[typ], betrag=Decimal(str(wert)),
                      datum=datum, quelle_id=bewegung_id, journal_entry_id=journal_entry_id, akteur=akteur)


def konten(db: Session, tenant_id: str, stichtag: date) -> list[Mitgliedskonto]:
    """Jedes Mitglied mit Anteilen und Guthaben zum Ende des ``stichtag``."""
    zeilen = db.execute(text(f"""
        SELECT m.id, m.mitglieds_nr, m.name, m.anteilswert_eur,
               COALESCE((SELECT {BESTANDSAUSDRUCK} FROM {BEWEGUNGEN} b
                         WHERE b.mitglieds_id = m.id AND b.tenant_id = m.tenant_id AND b.datum <= :am), 0),
               COALESCE((SELECT SUM(g.betrag) FROM {GUTHABEN} g
                         WHERE g.mitglieds_id = m.id AND g.tenant_id = m.tenant_id AND g.datum <= :am), 0),
               COALESCE((SELECT SUM(g.betrag) FROM {GUTHABEN} g
                         WHERE g.mitglieds_id = m.id AND g.tenant_id = m.tenant_id AND g.datum <= :am
                         AND g.art = ANY(CAST(:erfuellt AS text[]))), 0),
               COALESCE((SELECT -SUM(g.betrag) FROM {GUTHABEN} g
                         WHERE g.mitglieds_id = m.id AND g.tenant_id = m.tenant_id AND g.datum <= :am
                         AND g.art = 'VERLUSTABSCHREIBUNG'), 0)
        FROM {MITGLIEDER} m WHERE m.tenant_id = :t AND m.eintrittsdatum <= :am
        ORDER BY m.mitglieds_nr"""),  # nosec B608  # reviewed-safe: Tabellennamen und Ausdruck sind Code-Literale, Werte gebunden
        {"t": tenant_id, "am": stichtag, "erfuellt": list(ERFUELLT)}).fetchall()
    return [Mitgliedskonto(mitglieds_id=str(i), mitglieds_nr=str(nr), name=str(name), anteile=int(anteile),
                           soll=(Decimal(str(wert)) * int(anteile)).quantize(NULL),
                           guthaben=Decimal(str(guthaben)).quantize(NULL),
                           eingezahlt=Decimal(str(eingezahlt)).quantize(NULL),
                           verlust=Decimal(str(verlust)).quantize(NULL))
            for i, nr, name, wert, anteile, guthaben, eingezahlt, verlust in zeilen]


def einzahlungen(db: Session, tenant_id: str, gj: Geschaeftsjahr) -> dict[str, list[Einzahlung]]:
    """Einzahlungen je Mitglied im Geschaeftsjahr - fuer die Quartalsregel der Dividende (Satzung § 43)."""
    je: dict[str, list[Einzahlung]] = {}
    for mitglied, datum, betrag in db.execute(text(
            f"SELECT mitglieds_id, datum, betrag FROM {GUTHABEN} WHERE tenant_id = :t AND art = 'EINZAHLUNG' "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
            "AND datum BETWEEN :von AND :bis ORDER BY datum"), {"t": tenant_id, "von": gj.beginn, "bis": gj.ende}):
        je.setdefault(str(mitglied), []).append(Einzahlung(datum=datum, betrag=Decimal(str(betrag))))
    return je


def dividendenbasen(db: Session, tenant_id: str, gj: Geschaeftsjahr, profil: Satzungsprofil) -> dict[str, Decimal]:
    """Dividendenberechtigtes Guthaben je Mitglied: Guthaben am Schluss des Vorjahres plus Einzahlungen des Jahres
    ab dem Folgequartal. Mitglieder ohne Basis fehlen."""
    vorjahresende = gj.beginn - timedelta(days=1)
    am_vorjahresende = {k.mitglieds_id: k.guthaben for k in konten(db, tenant_id, vorjahresende)}
    zahlungen = einzahlungen(db, tenant_id, gj)
    basen = {}
    for mitglied in sorted(set(am_vorjahresende) | set(zahlungen)):
        basis = dividendenbasis(profil, gj.beginn, gj.ende, max(am_vorjahresende.get(mitglied, NULL), NULL),
                                zahlungen.get(mitglied, []))
        if basis > NULL:
            basen[mitglied] = basis
    return basen


@dataclass(frozen=True)
class Abstimmung:
    stichtag: date
    nebenbuch: Decimal
    hauptbuch: Decimal

    @property
    def differenz(self) -> Decimal:
        return self.nebenbuch - self.hauptbuch

    @property
    def abgestimmt(self) -> bool:
        return self.differenz == NULL


def stimme_ab(db: Session, tenant_id: str, stichtag: date) -> Abstimmung:
    """Summe der Guthaben gegen den Habensaldo des Kontos der Rolle ``geschaeftsguthaben`` zum ``stichtag``.

    Das Hauptbuch wird ueber die Perioden des Geschaeftsjahres bis zum Stichtag gelesen (die Eroeffnungsbuchung traegt
    das Vorjahr); gebucht ist, was ``posted`` oder ``reversed`` ist.
    """
    from app.services.genossenschaft_satzung_service import konto_der_rolle

    nummer = konto_der_rolle(db, tenant_id, "geschaeftsguthaben")
    gj = geschaeftsjahr_am(db, tenant_id, stichtag)
    haupt = db.execute(text(
        "SELECT COALESCE(SUM(jel.credit_amount - jel.debit_amount), 0) FROM domain_erp.journal_entry_lines jel "
        "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id AND je.tenant_id = :t "
        "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t "
        "WHERE coa.account_number = :nr AND je.status IN ('posted', 'reversed') "
        "AND je.period BETWEEN :von AND :bis AND je.posting_date::date <= :am"),
        {"t": tenant_id, "nr": nummer, "von": gj.erste_periode, "bis": f"{stichtag:%Y-%m}", "am": stichtag}).scalar()
    neben = sum((k.guthaben for k in konten(db, tenant_id, stichtag)), NULL)
    return Abstimmung(stichtag=stichtag, nebenbuch=neben, hauptbuch=Decimal(str(haupt)).quantize(NULL))
