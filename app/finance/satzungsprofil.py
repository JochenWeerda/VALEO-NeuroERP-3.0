"""Satzungsprofil einer eingetragenen Genossenschaft - die Regeln der Ergebnisverwendung als Daten (M3, ADR-087).

Was eine eG mit ihrem Ergebnis tun muss, steht in **ihrer** Satzung, nicht im Programm: Rücklagensaetze, Zielgroesse
der gesetzlichen Rücklage, Dividendenbasis, Zuschreibung bis zur Volleinzahlung, Verteilungsschluessel einer
Verlustdeckung. Dieses Modul liest ein solches Profil und prueft es; es kennt **keine Vorgabewerte**. Fehlt ein
Schluessel, ist das Profil ungueltig - ein stillschweigend angenommener Satz waere eine Satzungsregel, die keine
Generalversammlung beschlossen hat.

Das Referenzprofil der Raiffeisen-Warengenossenschaft Niedersachsen Mitte eG liegt als Datei unter
``app/data/genossenschaft/referenzprofil_agrar_eg.json`` und wird nur auf ausdruecklichen Auftrag uebernommen.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
REFERENZPROFIL = Path(__file__).resolve().parents[1] / "data" / "genossenschaft" / "referenzprofil_agrar_eg.json"

#: Was mit der Mindestzufuehrung zur gesetzlichen Rücklage geschieht, wenn ihre Zielgroesse erreicht ist.
#: ``NO_MINIMUM``: Ist die Rücklage vor der Zufuehrung schon auf Zielhoehe, entfaellt die Mindestzufuehrung; sonst gilt
#: der volle Satz (Wortlaut "solange die Rücklage 20 Prozent der Bilanzsumme nicht erreicht").
#: ``CAP_AT_TARGET``: Die Mindestzufuehrung ist auf den Abstand zur Zielgroesse begrenzt.
ZIELREGELN = ("NO_MINIMUM", "CAP_AT_TARGET")
ZIELBASEN = ("TOTAL_ASSETS",)
DIVIDENDENBASEN = ("PRIOR_YEAR_END_CAPITAL",)
NACHZAHLUNGSREGELN = ("FROM_NEXT_CALENDAR_QUARTER", "NONE")
BESCHLUSSORGANE = ("GENERAL_ASSEMBLY", "BOARD_AND_SUPERVISORY_BOARD")
VERLUSTSCHLUESSEL = ("SHARES_AT_FISCAL_YEAR_START",)


class ProfilFehler(ValueError):
    """Das Satzungsprofil ist unvollstaendig oder widerspruechlich."""


@dataclass(frozen=True)
class Satzungsprofil:
    profil: str
    rechtsform: str
    referenz: str | None
    gj_beginn_monat: int
    gj_beginn_tag: int
    anteil_nennwert: Decimal
    anteile_hoechstzahl: int | None
    gesetzlich_mindestsatz: Decimal
    gesetzlich_zielbasis: str
    gesetzlich_zielsatz: Decimal
    gesetzlich_zielregel: str
    andere_mindestsatz: Decimal
    andere_rueckverguetungssatz: Decimal
    basis_mit_gewinnvortrag: bool
    basis_abzueglich_verlustvortrag: bool
    dividende_basis: str
    dividende_nachzahlungen: str
    dividende_zuschreibung_bis_volleinzahlung: bool
    dividende_wiederauffuellung: bool
    dividende_beschluss: str
    rueckverguetung_aktiv: bool
    rueckverguetung_beschluss: str
    rueckverguetung_vor_bilanz: bool
    rueckverguetung_zuschreibung_bis_volleinzahlung: bool
    rueckverguetung_zuschreibungssatz: Decimal
    verlust_beschluss: str
    verlust_schluessel: str
    nachschusspflicht: bool

    def geschaeftsjahr(self, beginnjahr: int) -> tuple[date, date]:
        """Beginn und Ende des Geschaeftsjahres, das im Kalenderjahr ``beginnjahr`` beginnt."""
        beginn = date(beginnjahr, self.gj_beginn_monat, self.gj_beginn_tag)
        ende = date(beginnjahr + 1, self.gj_beginn_monat, self.gj_beginn_tag) - timedelta(days=1)
        return beginn, ende


def _feld(daten: dict, pfad: str) -> Any:
    wert: Any = daten
    for teil in pfad.split("."):
        if not isinstance(wert, dict) or teil not in wert:
            raise ProfilFehler(f"Satzungsprofil: '{pfad}' fehlt")
        wert = wert[teil]
    return wert


def _satz(daten: dict, pfad: str) -> Decimal:
    roh = _feld(daten, pfad)
    if isinstance(roh, bool) or roh is None:
        raise ProfilFehler(f"Satzungsprofil: '{pfad}' ist kein Satz")
    try:
        wert = Decimal(str(roh))
    except InvalidOperation as fehler:
        raise ProfilFehler(f"Satzungsprofil: '{pfad}' ist kein Satz") from fehler
    if not Decimal("0") <= wert <= Decimal("1"):
        raise ProfilFehler(f"Satzungsprofil: '{pfad}' muss zwischen 0 und 1 liegen")
    return wert


def _wahl(daten: dict, pfad: str, erlaubt: tuple[str, ...]) -> str:
    wert = _feld(daten, pfad)
    if wert not in erlaubt:
        raise ProfilFehler(f"Satzungsprofil: '{pfad}' = {wert!r}; erlaubt: {', '.join(erlaubt)}")
    return str(wert)


def _schalter(daten: dict, pfad: str) -> bool:
    wert = _feld(daten, pfad)
    if not isinstance(wert, bool):
        raise ProfilFehler(f"Satzungsprofil: '{pfad}' muss true oder false sein")
    return wert


def lade_profil(daten: dict) -> Satzungsprofil:
    """Das Profil aus seiner JSON-Form - vollstaendig und geprueft, oder ``ProfilFehler``."""
    if _feld(daten, "schema_version") != SCHEMA_VERSION:
        raise ProfilFehler(f"Satzungsprofil: schema_version {daten.get('schema_version')!r} unbekannt")
    if _feld(daten, "legal_form") != "eG":
        raise ProfilFehler("Satzungsprofil: Die Ergebnisverwendung nach GenG gilt nur fuer die Rechtsform eG")
    monat, tag = _feld(daten, "fiscal_year.start_month"), _feld(daten, "fiscal_year.start_day")
    try:
        date(2001, int(monat), int(tag))  # kein Schaltjahr: ein Geschaeftsjahr beginnt nicht am 29.02.
    except (TypeError, ValueError) as fehler:
        raise ProfilFehler("Satzungsprofil: Beginn des Geschaeftsjahres ist kein Kalendertag") from fehler
    try:
        nennwert = Decimal(str(_feld(daten, "share.nominal_value")))
    except InvalidOperation as fehler:
        raise ProfilFehler("Satzungsprofil: 'share.nominal_value' ist kein Betrag") from fehler
    if nennwert <= 0:
        raise ProfilFehler("Satzungsprofil: Der Geschaeftsanteil muss groesser 0 sein (§ 7 GenG)")
    hoechst = _feld(daten, "share.max_shares")
    if hoechst is not None and (not isinstance(hoechst, int) or isinstance(hoechst, bool) or hoechst < 1):
        raise ProfilFehler("Satzungsprofil: 'share.max_shares' muss eine positive Zahl oder null sein")
    profil = Satzungsprofil(
        profil=str(_feld(daten, "profile")),
        rechtsform="eG",
        referenz=daten.get("reference_profile"),
        gj_beginn_monat=int(monat),
        gj_beginn_tag=int(tag),
        anteil_nennwert=nennwert.quantize(Decimal("0.01")),
        anteile_hoechstzahl=hoechst,
        gesetzlich_mindestsatz=_satz(daten, "legal_reserve.minimum_allocation_rate"),
        gesetzlich_zielbasis=_wahl(daten, "legal_reserve.target_basis", ZIELBASEN),
        gesetzlich_zielsatz=_satz(daten, "legal_reserve.target_rate"),
        gesetzlich_zielregel=_wahl(daten, "legal_reserve.when_target_reached", ZIELREGELN),
        andere_mindestsatz=_satz(daten, "other_revenue_reserves.minimum_allocation_rate"),
        andere_rueckverguetungssatz=_satz(daten, "other_revenue_reserves.additional_rebate_rate"),
        basis_mit_gewinnvortrag=_schalter(daten, "allocation_basis.include_profit_carryforward"),
        basis_abzueglich_verlustvortrag=_schalter(daten, "allocation_basis.deduct_loss_carryforward"),
        dividende_basis=_wahl(daten, "dividend.basis", DIVIDENDENBASEN),
        dividende_nachzahlungen=_wahl(daten, "dividend.additional_payments", NACHZAHLUNGSREGELN),
        dividende_zuschreibung_bis_volleinzahlung=_schalter(daten, "dividend.credit_until_fully_paid"),
        dividende_wiederauffuellung=_schalter(daten, "dividend.restore_capital_after_losses"),
        dividende_beschluss=_wahl(daten, "dividend.approval", BESCHLUSSORGANE),
        rueckverguetung_aktiv=_schalter(daten, "member_rebate.enabled"),
        rueckverguetung_beschluss=_wahl(daten, "member_rebate.approval", BESCHLUSSORGANE),
        rueckverguetung_vor_bilanz=_schalter(daten, "member_rebate.approval_before_balance_sheet"),
        rueckverguetung_zuschreibung_bis_volleinzahlung=_schalter(daten, "member_rebate.credit_until_fully_paid"),
        rueckverguetung_zuschreibungssatz=_satz(daten, "member_rebate.credit_rate"),
        verlust_beschluss=_wahl(daten, "loss_coverage.approval", BESCHLUSSORGANE),
        verlust_schluessel=_wahl(daten, "loss_coverage.member_allocation_key", VERLUSTSCHLUESSEL),
        nachschusspflicht=_schalter(daten, "additional_contribution_obligation"),
    )
    if profil.gesetzlich_mindestsatz + profil.andere_mindestsatz > 1:
        raise ProfilFehler("Satzungsprofil: Die Mindestzufuehrungen uebersteigen zusammen 100 % der Ergebnisbasis")
    if profil.dividende_nachzahlungen == "FROM_NEXT_CALENDAR_QUARTER" and profil.gj_beginn_tag != 1:
        # Die Quartalsregel rechnet in vollen Monaten bis zum Geschaeftsjahresende; das setzt ein Geschaeftsjahr
        # voraus, das am Ersten eines Monats beginnt.
        raise ProfilFehler("Satzungsprofil: Die Quartalsregel der Dividende verlangt einen Geschaeftsjahresbeginn "
                           "am Monatsersten")
    return profil


def referenzprofil_daten() -> dict:
    """Das Referenzprofil Agrar-eG als JSON-Abbild - zum Uebernehmen, nicht zum stillen Anwenden."""
    return json.loads(REFERENZPROFIL.read_text(encoding="utf-8"))
