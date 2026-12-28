"""Das Geschaeftsjahr eines Mandanten - Kalenderjahr oder abweichend (M3, 29.11.2026, ADR-087).

Quelle ist ``domain_shared.fibu_geschaeftsjahre`` (Maske FIBU Geschaeftsjahre). Hat ein Mandant dort **kein** Jahr
angelegt, ist sein Geschaeftsjahr das Kalenderjahr - so rechneten Bilanz, BWA und Saldenvortrag bis 29.11.2026 fuer
alle. Hat er Jahre angelegt, gilt nur, was angelegt ist: Ein Datum ausserhalb jedes Jahres ist ein Fehler, kein
stilles Kalenderjahr.

Buchungsperioden sind Kalendermonate (``JJJJ-MM``). Ein Geschaeftsjahr beginnt deshalb am Monatsersten und endet am
Monatsletzten; ein Rumpfgeschaeftsjahr (Umstellung auf ein abweichendes Jahr) hat weniger als zwoelf Perioden.
Beispiel Agrar-eG: 01.07.2025 - 30.06.2026 = Perioden 2025-07 bis 2026-06.
"""
from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError

KALENDERJAHR = "kalenderjahr"
ANGELEGT = "fibu_geschaeftsjahre"


@dataclass(frozen=True)
class Geschaeftsjahr:
    jahr: int
    beginn: date
    ende: date
    quelle: str

    @property
    def perioden(self) -> list[str]:
        perioden, jahr, monat = [], self.beginn.year, self.beginn.month
        while (jahr, monat) <= (self.ende.year, self.ende.month):
            perioden.append(f"{jahr}-{monat:02d}")
            jahr, monat = (jahr + 1, 1) if monat == 12 else (jahr, monat + 1)
        return perioden

    @property
    def erste_periode(self) -> str:
        return self.perioden[0]

    @property
    def letzte_periode(self) -> str:
        return self.perioden[-1]

    @property
    def folgebeginn(self) -> date:
        """Der erste Tag des folgenden Geschaeftsjahres - Stichtag der Eroeffnungsbuchung."""
        return self.ende + timedelta(days=1)


def _kalenderjahr(jahr: int) -> Geschaeftsjahr:
    return Geschaeftsjahr(jahr=jahr, beginn=date(jahr, 1, 1), ende=date(jahr, 12, 31), quelle=KALENDERJAHR)


def _pruefe(jahr: int, beginn: date, ende: date) -> Geschaeftsjahr:
    if beginn.day != 1 or ende.day != monthrange(ende.year, ende.month)[1] or ende <= beginn:
        raise ConflictError(f"Geschaeftsjahr {jahr} ({beginn:%d.%m.%Y} - {ende:%d.%m.%Y}) muss am Monatsersten beginnen "
                            "und am Monatsletzten enden - Buchungsperioden sind Kalendermonate.")
    gj = Geschaeftsjahr(jahr=jahr, beginn=beginn, ende=ende, quelle=ANGELEGT)
    if len(gj.perioden) > 12:
        raise ConflictError(f"Geschaeftsjahr {jahr} umfasst {len(gj.perioden)} Monate; zulaessig sind hoechstens 12 "
                            "(§ 240 Abs. 2 HGB).")
    return gj


def pruefe_grenzen(jahr: int, beginn: date, ende: date) -> Geschaeftsjahr:
    """Prueft ein Jahr vor dem Anlegen wie beim Lesen: Monatserster bis Monatsletzter, hoechstens zwoelf Monate."""
    return _pruefe(jahr, beginn, ende)


def _angelegte(db: Session, tenant_id: str, *, jahr: int | None = None, am: date | None = None) -> list[tuple]:
    return db.execute(text(
        "SELECT jahr_nr, datum_beginn, datum_ende FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :t "
        "AND (CAST(:jahr AS integer) IS NULL OR jahr_nr = :jahr) "
        "AND (CAST(:am AS date) IS NULL OR CAST(:am AS date) BETWEEN datum_beginn AND datum_ende) "
        "ORDER BY datum_beginn"), {"t": tenant_id, "jahr": jahr, "am": am}).fetchall()


def _hat_angelegte(db: Session, tenant_id: str) -> bool:
    return db.execute(text("SELECT 1 FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :t LIMIT 1"),
                      {"t": tenant_id}).first() is not None


def geschaeftsjahr(db: Session, tenant_id: str, jahr: int) -> Geschaeftsjahr:
    """Das Geschaeftsjahr mit der Nummer ``jahr`` (``fibu_geschaeftsjahre.jahr_nr``, sonst das Kalenderjahr)."""
    zeilen = _angelegte(db, tenant_id, jahr=jahr)
    if zeilen:
        nr, beginn, ende = zeilen[0]
        return _pruefe(int(nr), beginn, ende)
    if _hat_angelegte(db, tenant_id):
        raise ConflictError(f"Geschaeftsjahr {jahr} ist nicht angelegt (FIBU Geschaeftsjahre).")
    return _kalenderjahr(jahr)


def geschaeftsjahr_am(db: Session, tenant_id: str, tag: date) -> Geschaeftsjahr:
    """Das Geschaeftsjahr, in das ``tag`` faellt."""
    zeilen = _angelegte(db, tenant_id, am=tag)
    if len(zeilen) > 1:
        raise ConflictError(f"Der {tag:%d.%m.%Y} liegt in mehreren Geschaeftsjahren ({', '.join(str(z[0]) for z in zeilen)}).")
    if zeilen:
        nr, beginn, ende = zeilen[0]
        return _pruefe(int(nr), beginn, ende)
    if _hat_angelegte(db, tenant_id):
        raise ConflictError(f"Fuer den {tag:%d.%m.%Y} ist kein Geschaeftsjahr angelegt (FIBU Geschaeftsjahre).")
    return _kalenderjahr(tag.year)


def geschaeftsjahr_der_periode(db: Session, tenant_id: str, periode: str) -> Geschaeftsjahr:
    """Das Geschaeftsjahr der Buchungsperiode ``JJJJ-MM``."""
    from app.finance.jahresabschluss import zerlege_periode

    jahr, monat = zerlege_periode(periode)
    return geschaeftsjahr_am(db, tenant_id, date(jahr, monat, 1))
