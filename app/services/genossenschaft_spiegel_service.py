"""Ruecklagen- und Mitgliederkapitalspiegel einer eG je Geschaeftsjahr (M3, ADR-087, Schnitt 9).

* **Ruecklagenspiegel** (§ 270 Abs. 2, § 336 HGB i. V. m. § 337 Abs. 2 HGB): je Ruecklagen- und Vortragskonto der
  Satzung der Bestand zu Beginn (Saldenvortrag), die Vorwegzuweisung bei der Aufstellung, die Verwendung des
  Vorjahresergebnisses nach Beschluss der Generalversammlung, Entnahmen zur Verlustdeckung, sonstige Bewegungen und der
  Bestand am Ende. Gelesen wird das Hauptbuch; zugeordnet wird ueber die Belegreferenz des Laufs (``EV-<jahr>-...``).
* **Mitgliederkapitalspiegel** (§ 337 Abs. 1, § 338 Abs. 1 HGB): Mitglieder und Anteile zu Beginn und am Ende, Zu- und
  Abgaenge, das Geschaeftsguthaben mit Einzahlungen, Zuschreibungen, Verlustabschreibungen, Rueckzahlungen und
  Uebertragungen - aus dem Mitglieder-Nebenbuch, abgestimmt mit dem Hauptbuch am Ende des Geschaeftsjahres.

Beide Spiegel buchen nichts. Jede Spalte ist ein Haben-Betrag (Eigenkapital positiv); Anfang plus Bewegungen ist das
Ende - sonst stimmt der Spiegel nicht und meldet es.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.finance.ergebnisverwendung import NULL
from app.finance.geschaeftsjahr import geschaeftsjahr
from app.services import genossenschaft_satzung_service as satzung

#: Zeilen des Ruecklagenspiegels in der Reihenfolge der Bilanz (§ 337 Abs. 2 HGB).
RUECKLAGEN = ("kapitalruecklage", "gesetzliche_ruecklage", "andere_ergebnisruecklagen", "gewinnvortrag",
              "verlustvortrag")
SPALTEN = ("anfang", "vorwegzuweisung", "verwendung_vorjahr", "verlustdeckung", "sonstige")
_LAUF = re.compile(r"^EV-\d{4}-(VORWEG|BESCHLUSS|VERLUST)$")
_SPALTE_DES_LAUFS = {"VORWEG": "vorwegzuweisung", "BESCHLUSS": "verwendung_vorjahr", "VERLUST": "verlustdeckung"}


def spalte(source: str | None, reference: str | None) -> str:
    """Die Spalte des Ruecklagenspiegels fuer eine Buchung - nach Quelle und Belegreferenz."""
    if source == "saldenvortrag":
        return "anfang"
    treffer = _LAUF.match(reference or "") if source == "geno_ergebnisverwendung" else None
    return _SPALTE_DES_LAUFS[treffer.group(1)] if treffer else "sonstige"


@dataclass
class Ruecklagenzeile:
    rolle: str
    bezeichnung: str
    konto: str
    werte: dict[str, Decimal] = field(default_factory=lambda: dict.fromkeys(SPALTEN, NULL))
    ende: Decimal = NULL

    @property
    def stimmt(self) -> bool:
        return sum(self.werte.values(), NULL) == self.ende


def ruecklagenspiegel(db: Session, tenant_id: str, jahr: int) -> list[Ruecklagenzeile]:
    """Ruecklagenspiegel des Geschaeftsjahres ``jahr``; Rollen ohne Konto fehlen (z. B. keine Kapitalruecklage)."""
    gj = geschaeftsjahr(db, tenant_id, jahr)
    zugeordnet = satzung.kontenrollen(db, tenant_id)
    zeilen = []
    for rolle in RUECKLAGEN:
        if rolle not in zugeordnet:
            continue
        konto = satzung.konto_der_rolle(db, tenant_id, rolle)
        zeile = Ruecklagenzeile(rolle=rolle, bezeichnung=satzung.KONTENROLLEN[rolle][0], konto=konto)
        for source, reference, haben in db.execute(text(
                "SELECT je.source, je.reference, SUM(jel.credit_amount - jel.debit_amount) "
                "FROM domain_erp.journal_entry_lines jel "
                "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id AND je.tenant_id = :t "
                "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t "
                "WHERE coa.account_number = :nr AND je.status IN ('posted', 'reversed') "
                "AND je.period BETWEEN :von AND :bis GROUP BY je.source, je.reference"),
                {"t": tenant_id, "nr": konto, "von": gj.erste_periode, "bis": gj.letzte_periode}):
            zeile.werte[spalte(source, reference)] += Decimal(str(haben)).quantize(NULL)
        zeile.ende = sum(zeile.werte.values(), NULL)
        zeilen.append(zeile)
    return zeilen


@dataclass(frozen=True)
class Mitgliederkapitalspiegel:
    geschaeftsjahr: int
    mitglieder_anfang: int
    mitglieder_zugang: int
    mitglieder_abgang: int
    mitglieder_ende: int
    anteile_anfang: int
    anteile_ende: int
    guthaben_anfang: Decimal
    #: Summe je Bewegungsart des Nebenbuchs im Geschaeftsjahr (vorzeichenrichtig: Zugang positiv).
    bewegungen: dict[str, Decimal]
    guthaben_ende: Decimal
    hauptbuch_ende: Decimal

    @property
    def stimmt(self) -> bool:
        return self.guthaben_anfang + sum(self.bewegungen.values(), NULL) == self.guthaben_ende

    @property
    def abgestimmt(self) -> bool:
        return self.guthaben_ende == self.hauptbuch_ende


def mitgliederkapitalspiegel(db: Session, tenant_id: str, jahr: int) -> Mitgliederkapitalspiegel:
    """Mitgliederbewegung und Geschaeftsguthaben im Geschaeftsjahr ``jahr`` (§ 338 Abs. 1 HGB)."""
    from app.services.genossenschaft_nebenbuch_service import GUTHABEN, konten, stimme_ab

    gj = geschaeftsjahr(db, tenant_id, jahr)
    vorher = gj.beginn - timedelta(days=1)
    anfang = [k for k in konten(db, tenant_id, vorher) if k.anteile > 0]
    ende = [k for k in konten(db, tenant_id, gj.ende) if k.anteile > 0]
    vorher_ids = {k.mitglieds_id for k in anfang}
    ende_ids = {k.mitglieds_id for k in ende}
    bewegungen = {str(art): Decimal(str(summe)).quantize(NULL) for art, summe in db.execute(text(
        f"SELECT art, SUM(betrag) FROM {GUTHABEN} WHERE tenant_id = :t AND datum BETWEEN :von AND :bis "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "GROUP BY art ORDER BY art"), {"t": tenant_id, "von": gj.beginn, "bis": gj.ende})}
    # Ausgeschiedene behalten ihr Guthaben bis zur Auszahlung; gezaehlt wird das Guthaben aller Konten.
    guthaben_anfang = sum((k.guthaben for k in konten(db, tenant_id, vorher)), NULL)
    abstimmung = stimme_ab(db, tenant_id, gj.ende)
    spiegel = Mitgliederkapitalspiegel(
        geschaeftsjahr=jahr, mitglieder_anfang=len(anfang), mitglieder_zugang=len(ende_ids - vorher_ids),
        mitglieder_abgang=len(vorher_ids - ende_ids), mitglieder_ende=len(ende),
        anteile_anfang=sum(k.anteile for k in anfang), anteile_ende=sum(k.anteile for k in ende),
        guthaben_anfang=guthaben_anfang, bewegungen=bewegungen, guthaben_ende=abstimmung.nebenbuch,
        hauptbuch_ende=abstimmung.hauptbuch)
    if not spiegel.stimmt:
        raise ConflictError(f"Mitgliederkapitalspiegel {jahr}: Anfang {guthaben_anfang:.2f} plus Bewegungen ergibt "
                            f"nicht das Ende {spiegel.guthaben_ende:.2f}.")
    return spiegel
