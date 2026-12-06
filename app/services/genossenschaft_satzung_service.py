"""Satzungsprofile und Kontenrollen einer eG - Ablage und Pruefung (M3, ADR-087).

* **Satzungsprofile** sind versioniert. Eine neue Version beginnt nach der letzten; eine bestehende wird nie
  geaendert. Welche Regeln fuer ein Geschaeftsjahr gelten, entscheidet die Version, die an dessen Ende gilt.
* **Kontenrollen** ordnen einer fachlichen Rolle ein Konto des Mandanten zu. Gebucht wird nur auf Rollen; die Rolle
  verlangt eine Kontoart, und ein Konto der falschen Art wird abgewiesen (Muster ``steuerschluessel.KONTENROLLEN``).
  Es gibt keine Vorgabekonten: Eine nicht zugeordnete Rolle ist ein Fehler, keine geratene SKR-Nummer.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError
from app.core.uuid7 import uuid7
from app.finance.satzungsprofil import ProfilFehler, Satzungsprofil, lade_profil

PROFILE = "domain_shared.geno_satzungsprofile"
ROLLEN = "domain_shared.geno_kontenrollen"

#: Rolle -> (Bezeichnung, verlangte Kontoart)
KONTENROLLEN: dict[str, tuple[str, str]] = {
    "gesetzliche_ruecklage": ("Gesetzliche Rücklage (§ 7 Nr. 2 GenG)", "equity"),
    "andere_ergebnisruecklagen": ("Andere Ergebnisrücklagen", "equity"),
    "kapitalruecklage": ("Kapitalrücklage", "equity"),
    "geschaeftsguthaben": ("Geschäftsguthaben der Mitglieder (§ 337 HGB)", "equity"),
    "ergebnisverwendung": ("Ergebnisverwendung / Vorwegzuweisung (§ 268 Abs. 1 HGB)", "equity"),
    "gewinnvortrag_vor_verwendung": ("Gewinnvortrag vor Verwendung", "equity"),
    "verlustvortrag_vor_verwendung": ("Verlustvortrag vor Verwendung", "equity"),
    "gewinnvortrag": ("Gewinnvortrag", "equity"),
    "verlustvortrag": ("Verlustvortrag", "equity"),
    "rueckverguetung_verbindlichkeit": ("Verbindlichkeit genossenschaftliche Rückvergütung", "liability"),
    "dividende_verbindlichkeit": ("Dividendenverbindlichkeit", "liability"),
    "auseinandersetzung_verbindlichkeit": ("Auseinandersetzungsguthaben (§ 73 GenG)", "liability"),
    "kapitalertragsteuer": ("Kapitalertragsteuer", "liability"),
    "solidaritaetszuschlag": ("Solidaritätszuschlag", "liability"),
    "kirchensteuer": ("Kirchensteuer auf Kapitalerträge", "liability"),
    "erloesschmaelerung_rueckverguetung": ("Erlösschmälerung Rückvergütung (Bezugsgeschäft)", "revenue"),
    "wareneinsatz_rueckverguetung": ("Wareneinsatzkorrektur Rückvergütung (Absatzgeschäft)", "expense"),
    "bank": ("Bank (Auszahlung)", "asset"),
}


@dataclass(frozen=True)
class Profilversion:
    version: int
    gueltig_ab: date
    profil: Satzungsprofil
    daten: dict
    beschluss_datum: date | None
    beschluss_organ: str | None
    quelle: str
    erfasst_von: str


def _version(zeile: Any) -> Profilversion:
    daten = zeile.profil if isinstance(zeile.profil, dict) else json.loads(zeile.profil)
    return Profilversion(version=int(zeile.version), gueltig_ab=zeile.gueltig_ab, profil=lade_profil(daten),
                         daten=daten, beschluss_datum=zeile.beschluss_datum, beschluss_organ=zeile.beschluss_organ,
                         quelle=str(zeile.quelle), erfasst_von=str(zeile.erfasst_von))


_SPALTEN = "version, gueltig_ab, profil, beschluss_datum, beschluss_organ, quelle, erfasst_von"


def profilversionen(db: Session, tenant_id: str) -> list[Profilversion]:
    zeilen = db.execute(text(f"SELECT {_SPALTEN} FROM {PROFILE} WHERE tenant_id = :t ORDER BY version"),  # nosec B608  # reviewed-safe: Tabellen- und Spaltennamen sind Code-Literale
                        {"t": tenant_id}).fetchall()
    return [_version(z) for z in zeilen]


def profil_am(db: Session, tenant_id: str, stichtag: date) -> Profilversion:
    """Die Satzungsversion, die am ``stichtag`` gilt - oder ``ConflictError``."""
    zeile = db.execute(text(
        f"SELECT {_SPALTEN} FROM {PROFILE} WHERE tenant_id = :t AND gueltig_ab <= :am "  # nosec B608  # reviewed-safe: Tabellen- und Spaltennamen sind Code-Literale
        "ORDER BY gueltig_ab DESC LIMIT 1"), {"t": tenant_id, "am": stichtag}).first()
    if zeile is None:
        raise ConflictError(f"Fuer den {stichtag:%d.%m.%Y} ist kein Satzungsprofil hinterlegt - die "
                            "Ergebnisverwendung einer eG braucht die Regeln ihrer Satzung.")
    return _version(zeile)


def lege_profil_an(db: Session, tenant_id: str, daten: dict, *, gueltig_ab: date, quelle: str, akteur: str,
                   beschluss_datum: date | None = None, beschluss_organ: str | None = None) -> Profilversion:
    """Legt die naechste Version an. Sie muss nach der letzten beginnen; geaendert wird nichts Bestehendes."""
    try:
        lade_profil(daten)
    except ProfilFehler as fehler:
        raise BadRequestError(str(fehler)) from fehler
    if not (quelle or "").strip():
        raise BadRequestError("Die Quelle des Profils (Satzungsfassung, Beschluss) ist anzugeben.")
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"geno_satzung:{tenant_id}"})
    letzte = db.execute(text(f"SELECT MAX(version), MAX(gueltig_ab) FROM {PROFILE} WHERE tenant_id = :t"),  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
                        {"t": tenant_id}).one()
    if letzte[1] is not None and gueltig_ab <= letzte[1]:
        raise ConflictError(f"Eine neue Satzungsversion muss nach der letzten beginnen (gueltig ab "
                            f"{letzte[1]:%d.%m.%Y}); bestehende Versionen werden nicht geaendert.")
    version = int(letzte[0] or 0) + 1
    db.execute(text(
        f"INSERT INTO {PROFILE} (id, tenant_id, version, gueltig_ab, profil, beschluss_datum, beschluss_organ, "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "quelle, erfasst_von) VALUES (:id, :t, :v, :ab, CAST(:p AS jsonb), :bd, :bo, :q, :von)"),
        {"id": str(uuid7()), "t": tenant_id, "v": version, "ab": gueltig_ab, "p": json.dumps(daten),
         "bd": beschluss_datum, "bo": beschluss_organ, "q": quelle.strip(), "von": akteur})
    db.commit()
    return profil_am(db, tenant_id, gueltig_ab)


def kontenrollen(db: Session, tenant_id: str) -> dict[str, str]:
    return {str(r): str(nr) for r, nr in db.execute(
        text(f"SELECT rolle, account_number FROM {ROLLEN} WHERE tenant_id = :t"), {"t": tenant_id})}  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal


def _konto(db: Session, tenant_id: str, nummer: str) -> tuple[str, str] | None:
    zeile = db.execute(text(
        "SELECT account_name, LOWER(COALESCE(account_type, '')) FROM domain_erp.chart_of_accounts "
        "WHERE tenant_id = :t AND account_number = :nr AND COALESCE(is_active, true) AND deleted_at IS NULL "
        "AND NOT COALESCE(posting_blocked, false) AND NOT COALESCE(is_summary, false)"),
        {"t": tenant_id, "nr": nummer}).first()
    return (str(zeile[0]), str(zeile[1])) if zeile else None


def setze_kontenrolle(db: Session, tenant_id: str, rolle: str, nummer: str, *, akteur: str) -> dict[str, str]:
    if rolle not in KONTENROLLEN:
        raise BadRequestError(f"Kontenrolle {rolle!r} ist unbekannt.")
    name, art = KONTENROLLEN[rolle]
    nummer = (nummer or "").strip()
    konto = _konto(db, tenant_id, nummer)
    if konto is None:
        raise ConflictError(f"{name}: Konto {nummer} steht nicht bebuchbar im Kontenplan des Mandanten.")
    if konto[1] != art:
        raise ConflictError(f"{name}: Konto {nummer} ({konto[0]}) hat die Kontoart {konto[1] or 'keine'}, "
                            f"verlangt ist {art}.")
    db.execute(text(
        f"INSERT INTO {ROLLEN} (tenant_id, rolle, account_number, geaendert_von) VALUES (:t, :r, :nr, :von) "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "ON CONFLICT (tenant_id, rolle) DO UPDATE SET account_number = EXCLUDED.account_number, "
        "geaendert_von = EXCLUDED.geaendert_von, geaendert_am = now()"),
        {"t": tenant_id, "r": rolle, "nr": nummer, "von": akteur})
    db.commit()
    return kontenrollen(db, tenant_id)


def konto_der_rolle(db: Session, tenant_id: str, rolle: str) -> str:
    """Das Konto der Rolle - geprueft gegen den aktuellen Kontenplan, sonst ``ConflictError``."""
    name, art = KONTENROLLEN[rolle]
    nummer = kontenrollen(db, tenant_id).get(rolle)
    if nummer is None:
        raise ConflictError(f"Kontenrolle {name} ist keinem Konto zugeordnet.")
    konto = _konto(db, tenant_id, nummer)
    if konto is None or konto[1] != art:
        raise ConflictError(f"Kontenrolle {name}: Konto {nummer} ist nicht (mehr) bebuchbar oder hat nicht die "
                            f"Kontoart {art}.")
    return nummer
