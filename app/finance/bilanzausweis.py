"""Bilanzausweis nach freigegebenen Berichtszuordnungen - fest, Wechselkonto, brutto je Personenkonto (Wave D4b).

Erweitert ``app/finance/jahresabschluss.py`` (dieselben Kontensalden, dasselbe Jahresergebnis) um den Ausweis je
Berichtsposition. Entscheidung 04.12.2026 und Vorgabe ``docs/specs/steuer/valeo-agrar-architektur.md``:

* **Vorzeichen:** Saldo = Soll minus Haben (wie ``Kontosaldo.saldo``). Aktivposten zeigen den Saldo, Passivposten
  den negierten Saldo - ein Haben-Saldo erscheint auf der Passivseite positiv.
* **fest** - das Konto steht immer auf der Seite seines einen Codes; ein Gegensaldo bleibt dort (Korrekturposten
  werden nicht pauschal umgegliedert).
* **wechsel** - Einzelkonto: Soll-Saldo -> Aktivposition, Haben-Saldo -> Passivposition, Null -> kein Ausweis.
* **personenkonten** - Sammelkonto brutto: je Personenkonto (``journal_entry_lines.partner_konto``) nach dessen
  Saldo; debitorische Kreditoren und kreditorische Debitoren werden so getrennt ausgewiesen, keine Nettosaldierung
  (§ 246 Abs. 2 HGB). Buchungen ohne Personenkonto sind eine Klaerung.
* Nichts wird geraten: Bestandskonten ohne freigegebene Zuordnung, Zuordnungen mit unpassendem Code und Buchungen
  ohne Personenkonto sind **Klaerungen**; mit Klaerungen ist die Bilanz **nicht abschlussfaehig**.
* Die Buchungen selbst bleiben unveraendert - der Ausweis ist eine Auswertung zum Stichtag.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError
from app.finance.jahresabschluss import BESTAND, CENT, ERFOLG, NULL, jahresbeginn, kontensalden, zerlege_periode

AKTIVA, PASSIVA = "aktiva", "passiva"
NICHT_ZUGEORDNET = "ohne_zuordnung"


@dataclass
class Anteil:
    """Ein Beitrag zu einer Berichtsposition - Konto (und Personenkonto) mit Betrag, fuer den Drilldown."""

    konto: str
    betrag: Decimal
    personenkonto: Optional[str] = None


@dataclass
class Position:
    code: str
    seite: str
    betrag: Decimal = NULL
    anteile: list[Anteil] = field(default_factory=list)

    def dazu(self, konto: str, betrag: Decimal, personenkonto: Optional[str] = None) -> None:
        self.betrag += betrag
        self.anteile.append(Anteil(konto=konto, betrag=betrag, personenkonto=personenkonto))


@dataclass
class Bilanzausweis:
    periode: str
    stichtag: date
    positionen: dict[tuple[str, str], Position] = field(default_factory=dict)
    jahresergebnis: Decimal = NULL
    klaerungen: list[str] = field(default_factory=list)
    zuordnungen_genutzt: int = 0

    def position(self, seite: str, code: str) -> Position:
        return self.positionen.setdefault((seite, code), Position(code=code, seite=seite))

    def summe(self, seite: str) -> Decimal:
        return sum((p.betrag for (s, _), p in self.positionen.items() if s == seite), NULL)

    @property
    def summe_aktiva(self) -> Decimal:
        return self.summe(AKTIVA)

    @property
    def summe_passiva(self) -> Decimal:
        """Passivpositionen zuzueglich des laufenden Jahresergebnisses (steht im Eigenkapital)."""
        return self.summe(PASSIVA) + self.jahresergebnis

    @property
    def ausgeglichen(self) -> bool:
        return abs(self.summe_aktiva - self.summe_passiva) < CENT

    @property
    def abschlussfaehig(self) -> bool:
        return self.ausgeglichen and not self.klaerungen

    def als_dict(self) -> dict[str, Any]:
        return {
            "periode": self.periode, "stichtag": self.stichtag.isoformat(),
            "positionen": [
                {"seite": p.seite, "code": p.code, "betrag": str(p.betrag),
                 "anteile": [{"konto": a.konto, "personenkonto": a.personenkonto, "betrag": str(a.betrag)}
                             for a in p.anteile]}
                for _, p in sorted(self.positionen.items())],
            "summe_aktiva": str(self.summe_aktiva), "summe_passiva": str(self.summe_passiva),
            "jahresergebnis": str(self.jahresergebnis), "ausgeglichen": self.ausgeglichen,
            "abschlussfaehig": self.abschlussfaehig, "klaerungen": self.klaerungen,
            "zuordnungen_genutzt": self.zuordnungen_genutzt,
        }


def stichtag(periode: str) -> date:
    from calendar import monthrange

    jahr, monat = zerlege_periode(periode)
    return date(jahr, monat, monthrange(jahr, monat)[1])


def _zuordnungen(db: Session, tenant_id: str, am: date) -> dict[str, dict[str, Any]]:
    """Je Konto die am Stichtag gueltige freigegebene Berichtszuordnung."""
    return {z["konto"]: dict(z) for z in db.execute(text(
        "SELECT DISTINCT ON (konto) konto, aktiva_code, passiva_code, guv_code, ausweis "
        "FROM domain_erp.konto_berichtszuordnungen WHERE tenant_id = :t AND freigabe = 'freigegeben' "
        "AND gueltig_von <= :am AND (gueltig_bis IS NULL OR gueltig_bis >= :am) ORDER BY konto, gueltig_von DESC"),
        {"t": tenant_id, "am": am}).mappings().fetchmany(50000)}


def _personensalden(db: Session, tenant_id: str, konto: str, von: str, bis: str) -> list[tuple[Optional[str], Decimal]]:
    """(Personenkonto, Saldo Soll minus Haben) eines Sammelkontos ueber die Perioden."""
    return [(r[0], Decimal(str(r[1])).quantize(CENT)) for r in db.execute(text(
        "SELECT NULLIF(TRIM(jel.partner_konto), ''), COALESCE(SUM(jel.debit_amount), 0) - "
        "COALESCE(SUM(jel.credit_amount), 0) "
        "FROM domain_erp.journal_entry_lines jel "
        "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id AND je.tenant_id = :t "
        "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t "
        "WHERE je.status IN ('posted', 'reversed') AND je.period BETWEEN :von AND :bis AND coa.account_number = :k "
        "GROUP BY 1 ORDER BY 1"), {"t": tenant_id, "k": konto, "von": von, "bis": bis}).fetchmany(100000)]


def _seite_des_codes(code: Optional[str]) -> Optional[str]:
    if not code:
        return None
    return AKTIVA if code.startswith("1") else PASSIVA if code.startswith("2") else None


def _nach_saldo(ausweis: Bilanzausweis, konto: str, saldo: Decimal, aktiv: str, passiv: str,
                personenkonto: Optional[str] = None) -> None:
    if saldo > NULL:
        ausweis.position(AKTIVA, aktiv).dazu(konto, saldo, personenkonto)
    elif saldo < NULL:
        ausweis.position(PASSIVA, passiv).dazu(konto, -saldo, personenkonto)


def bilanzausweis(db: Session, tenant_id: str, periode: str) -> Bilanzausweis:
    """Ausweis zum Ende von ``periode`` (Geschaeftsjahr ab Jahresbeginn wie ``jahresabschluss.bilanz``)."""
    von = jahresbeginn(db, tenant_id, periode)
    am = stichtag(periode)
    salden = kontensalden(db, tenant_id, von, periode)
    zuordnung = _zuordnungen(db, tenant_id, am)
    ausweis = Bilanzausweis(periode=periode, stichtag=am,
                            jahresergebnis=-sum((k.saldo for k in salden if k.art in ERFOLG), NULL))
    for k in salden:
        if k.art in ERFOLG or k.art not in BESTAND:
            if k.art not in ERFOLG and k.saldo != NULL:
                ausweis.klaerungen.append(f"Konto {k.nummer}: ohne Kontoart (Bestand/Erfolg).")
            continue
        z = zuordnung.get(k.nummer)
        if z is None:
            if k.saldo != NULL:
                ausweis.klaerungen.append(f"Konto {k.nummer}: keine freigegebene Berichtszuordnung.")
                seite = AKTIVA if k.art == "asset" else PASSIVA
                ausweis.position(seite, NICHT_ZUGEORDNET).dazu(k.nummer, k.saldo if seite == AKTIVA else -k.saldo)
            continue
        ausweis.zuordnungen_genutzt += 1
        verfahren = z["ausweis"]
        if verfahren == "fest":
            codes = [c for c in (z["aktiva_code"], z["passiva_code"]) if c]
            seite = _seite_des_codes(codes[0]) if len(codes) == 1 else None
            if seite is None:
                ausweis.klaerungen.append(f"Konto {k.nummer}: fester Ausweis braucht genau einen Bilanzcode "
                                          f"(1xxxx oder 2xxxx).")
                seite = AKTIVA if k.art == "asset" else PASSIVA
                ausweis.position(seite, NICHT_ZUGEORDNET).dazu(k.nummer, k.saldo if seite == AKTIVA else -k.saldo)
                continue
            if k.saldo != NULL:
                ausweis.position(seite, codes[0]).dazu(k.nummer, k.saldo if seite == AKTIVA else -k.saldo)
        elif verfahren == "wechsel":
            _nach_saldo(ausweis, k.nummer, k.saldo, z["aktiva_code"], z["passiva_code"])
        else:  # personenkonten
            for partner, saldo in _personensalden(db, tenant_id, k.nummer, von, periode):
                if partner is None and saldo != NULL:
                    ausweis.klaerungen.append(f"Konto {k.nummer}: Buchungen ohne Personenkonto ({saldo:.2f}) - "
                                              "Bruttoausweis nicht moeglich.")
                _nach_saldo(ausweis, k.nummer, saldo, z["aktiva_code"], z["passiva_code"], partner)
    for p in ausweis.positionen.values():
        p.betrag = p.betrag.quantize(CENT)
    ausweis.jahresergebnis = ausweis.jahresergebnis.quantize(CENT)
    if not ausweis.ausgeglichen:
        ausweis.klaerungen.append(f"Aktiva {ausweis.summe_aktiva:.2f} und Passiva {ausweis.summe_passiva:.2f} "
                                  "stimmen nicht ueberein.")
    return ausweis


def nutzt_berichtszuordnungen(db: Session, tenant_id: str) -> bool:
    """Der Mandant hat mindestens eine freigegebene Berichtszuordnung - dann gilt der Ausweis fuer den Abschluss.

    Eine fehlende Tabelle verhindert die Prüfung der Freigaben.
    """
    if not db.execute(text("SELECT to_regclass('domain_erp.konto_berichtszuordnungen')")).scalar():
        raise ValidationFailedError("Bilanzausweis nicht prüfbar: Tabelle für Berichtszuordnungen fehlt.")
    return bool(db.execute(text("SELECT 1 FROM domain_erp.konto_berichtszuordnungen WHERE tenant_id = :t "
                                "AND freigabe = 'freigegeben' LIMIT 1"), {"t": tenant_id}).scalar())


def abschluss_blocker(db: Session, tenant_id: str, periode: str) -> list[str]:
    """Klaerungen des Ausweises zum Geschaeftsjahresende - leer, wenn abschlussfaehig oder der Mandant keine
    Berichtszuordnungen nutzt (dann gilt der bisherige Abschluss unveraendert)."""
    from app.finance.geschaeftsjahr import geschaeftsjahr_der_periode

    if not nutzt_berichtszuordnungen(db, tenant_id):
        return []
    if geschaeftsjahr_der_periode(db, tenant_id, periode).letzte_periode != periode:
        return []
    return bilanzausweis(db, tenant_id, periode).klaerungen
