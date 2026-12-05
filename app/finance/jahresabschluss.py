"""Bilanz, GuV und Summen- und Saldenliste aus dem Journal (M3 Jahresabschluss, 29.11.2026).

Eine Quelle fuer alle Abschlussberichte: gebuchte Zeilen (``posted`` und ``reversed`` - ein Storno zaehlt mit seinem
Original) in den **Buchungsperioden** des Geschaeftsjahres (``app.finance.geschaeftsjahr``: angelegtes, auch
abweichendes Geschaeftsjahr, sonst das Kalenderjahr). Der Stand des Vorjahres steckt in dessen Eroeffnungsbuchung (erste
Periode des Folgejahres), deshalb liest kein Bericht ueber die Jahresgrenze zurueck.

Ob ein Konto in Bilanz oder GuV steht, entscheidet seine Kontoart (``asset``, ``liability``, ``equity`` bzw.
``revenue``, ``expense``), nie die Kontonummer: In SKR03 sind 4xxx Aufwand und 8xxx Erloese, in SKR04 ist es anders.
Bis 29.11.2026 erkannten die Berichte Erloese an einer fuehrenden 4, verglichen die Kontoart mit ``'ASSET'`` (gefuehrt
wird ``asset``) und lieferten bei jedem Fehler einen leeren Bericht - die Bilanz war immer leer und "ausgeglichen".

Ein Konto mit Saldo, aber ohne bekannte Kontoart, bricht den Bericht ab: Es gehoert in Bilanz oder GuV, und raten
waere falsch.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError

BESTAND = ("asset", "liability", "equity")
ERFOLG = ("revenue", "expense")
NULL = Decimal("0.00")
CENT = Decimal("0.01")
#: Kontenkategorie des Wareneinsatzes (Kontenplan-Schema); die BWA weist ihn als Materialaufwand aus.
MATERIAL = "cost_of_goods_sold"
_PERIODE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


@dataclass(frozen=True)
class Kontosaldo:
    nummer: str
    name: str
    art: str
    kategorie: str
    soll: Decimal
    haben: Decimal

    @property
    def saldo(self) -> Decimal:
        """Soll minus Haben."""
        return self.soll - self.haben


@dataclass
class Bilanz:
    periode: str
    aktiva: list[Kontosaldo] = field(default_factory=list)
    fremdkapital: list[Kontosaldo] = field(default_factory=list)
    eigenkapital: list[Kontosaldo] = field(default_factory=list)
    #: Saldo der Erfolgskonten im laufenden Jahr (Gewinn positiv) - steht im Eigenkapital, bis der Vortrag es bucht.
    jahresergebnis: Decimal = NULL

    @property
    def summe_aktiva(self) -> Decimal:
        return sum((k.saldo for k in self.aktiva), NULL)

    @property
    def summe_fremdkapital(self) -> Decimal:
        return -sum((k.saldo for k in self.fremdkapital), NULL)

    @property
    def summe_eigenkapital(self) -> Decimal:
        """Eigenkapitalkonten zuzueglich des laufenden Jahresergebnisses."""
        return -sum((k.saldo for k in self.eigenkapital), NULL) + self.jahresergebnis

    @property
    def summe_passiva(self) -> Decimal:
        return self.summe_fremdkapital + self.summe_eigenkapital

    @property
    def ausgeglichen(self) -> bool:
        return abs(self.summe_aktiva - self.summe_passiva) < CENT


@dataclass
class GuV:
    von: str
    bis: str
    erloese: list[Kontosaldo] = field(default_factory=list)
    aufwendungen: list[Kontosaldo] = field(default_factory=list)

    @property
    def summe_erloese(self) -> Decimal:
        return -sum((k.saldo for k in self.erloese), NULL)

    @property
    def summe_aufwendungen(self) -> Decimal:
        return sum((k.saldo for k in self.aufwendungen), NULL)

    @property
    def materialaufwand(self) -> Decimal:
        return sum((k.saldo for k in self.aufwendungen if k.kategorie == MATERIAL), NULL)

    @property
    def ergebnis(self) -> Decimal:
        """Gewinn positiv, Verlust negativ."""
        return self.summe_erloese - self.summe_aufwendungen


def zerlege_periode(periode: str) -> tuple[int, int]:
    """``JJJJ-MM`` in (Jahr, Monat); alles andere ist ein ``ValueError``."""
    treffer = _PERIODE.fullmatch(periode or "")
    if not treffer:
        raise ValueError("Periode muss JJJJ-MM sein (z. B. 2026-03)")
    return int(treffer.group(1)), int(treffer.group(2))


def jahresbeginn(db: Session, tenant_id: str, periode: str) -> str:
    """Erste Periode des Geschaeftsjahres, in das ``periode`` faellt (``app.finance.geschaeftsjahr``)."""
    from app.finance.geschaeftsjahr import geschaeftsjahr_der_periode

    return geschaeftsjahr_der_periode(db, tenant_id, periode).erste_periode


def kontensalden(db: Session, tenant_id: str, von: str, bis: str, *, agrar_sparte: str | None = None) -> list[Kontosaldo]:
    """Soll und Haben je Konto ueber die Buchungsperioden ``von`` bis ``bis`` (beide JJJJ-MM, einschliesslich).

    Nur bebuchte Konten; Grundlage der Summen- und Saldenliste und aller Abschlussberichte.
    """
    zerlege_periode(von)
    zerlege_periode(bis)
    if von > bis:
        raise ValueError(f"Periode von {von} liegt nach bis {bis}")
    spartenfilter = ""
    parameter = {"t": tenant_id, "von": von, "bis": bis}
    if agrar_sparte is not None:
        from app.finance.agrar_rollenkatalog import SPARTEN_V1
        from app.core.exceptions import ValidationFailedError

        if agrar_sparte not in {s.code for s in SPARTEN_V1}:
            raise ValidationFailedError("Unbekannte AGRAR-Sparte.")
        spartenfilter = ("AND EXISTS (SELECT 1 FROM domain_erp.agrar_kontierungsregeln ar "
                        "WHERE ar.tenant_id = :t AND ar.id = jel.agrar_regel_id AND ar.sparte = :sparte) ")
        parameter["sparte"] = agrar_sparte
    zeilen = db.execute(text(
        "SELECT coa.account_number, COALESCE(coa.account_name, ''), LOWER(COALESCE(coa.account_type, '')), "
        "LOWER(COALESCE(coa.category, '')), "
        "COALESCE(SUM(jel.debit_amount), 0), COALESCE(SUM(jel.credit_amount), 0) "
        "FROM domain_erp.journal_entry_lines jel "
        "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id AND je.tenant_id = :t "
        "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t "
        "WHERE je.status IN ('posted', 'reversed') AND je.period BETWEEN :von AND :bis "
        + spartenfilter + "GROUP BY coa.account_number, coa.account_name, coa.account_type, coa.category "
        "ORDER BY coa.account_number"),
        parameter).fetchall()
    return [Kontosaldo(nummer=str(nr), name=str(name), art=str(art), kategorie=str(kat),
                       soll=Decimal(str(soll)).quantize(CENT), haben=Decimal(str(haben)).quantize(CENT))
            for nr, name, art, kat, soll, haben in zeilen]


def _pruefe_kontoarten(salden: list[Kontosaldo]) -> None:
    unbekannt = sorted({k.nummer for k in salden if k.saldo != NULL and k.art not in BESTAND + ERFOLG})
    if unbekannt:
        raise ConflictError(f"Konten ohne Kontoart (Bestand/Erfolg) - Bericht nicht bestimmbar: {', '.join(unbekannt)}")


def bilanz(db: Session, tenant_id: str, periode: str) -> Bilanz:
    """Bilanz zum Ende von ``periode``: Bestandskonten und laufendes Ergebnis seit Jahresbeginn."""
    salden = kontensalden(db, tenant_id, jahresbeginn(db, tenant_id, periode), periode)
    _pruefe_kontoarten(salden)
    ergebnis = -sum((k.saldo for k in salden if k.art in ERFOLG), NULL)
    mit_saldo = [k for k in salden if k.saldo != NULL]
    return Bilanz(periode=periode,
                  aktiva=[k for k in mit_saldo if k.art == "asset"],
                  fremdkapital=[k for k in mit_saldo if k.art == "liability"],
                  eigenkapital=[k for k in mit_saldo if k.art == "equity"],
                  jahresergebnis=ergebnis)


def guv(db: Session, tenant_id: str, von: str, bis: str) -> GuV:
    """Gewinn- und Verlustrechnung ueber die Perioden ``von`` bis ``bis``."""
    salden = kontensalden(db, tenant_id, von, bis)
    _pruefe_kontoarten(salden)
    mit_saldo = [k for k in salden if k.saldo != NULL]
    return GuV(von=von, bis=bis,
               erloese=[k for k in mit_saldo if k.art == "revenue"],
               aufwendungen=[k for k in mit_saldo if k.art == "expense"])
