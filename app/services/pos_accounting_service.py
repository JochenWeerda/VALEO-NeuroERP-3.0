from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal


ZERO = Decimal("0.00")


@dataclass(frozen=True)
class PosAccountDefinition:
    name: str
    account_type: str
    category: str


ACCOUNT_DEFINITIONS: dict[str, PosAccountDefinition] = {
    "1000": PosAccountDefinition("Kasse", "asset", "current_assets"),
    # ABN-01 (23.12.2026): allgemeiner Geldtransit - an der Kasse fuer Kartenzahlungen bis zur Gutschrift des Acquirers.
    "1360": PosAccountDefinition("Geldtransit", "asset", "current_assets"),
    # ABN-01: Bargeld zwischen Kasse und Bank (Kontenrolle GELDTRANSIT_KASSE_BANK).
    "1361": PosAccountDefinition("Geldtransit Kasse/Bank", "asset", "current_assets"),
    "1210": PosAccountDefinition("PayPal / Verrechnung", "asset", "current_assets"),
    "1400": PosAccountDefinition("Forderungen aus Lieferungen und Leistungen", "asset", "current_assets"),
    # Gutscheine stehen auf einem eigenen Konto.
    #
    # Gebucht wurde auf 1600 — dort liegen die Verbindlichkeiten aus
    # Lieferungen und Leistungen, also das, was wir Lieferanten schulden. Ein
    # ausgegebener Gutschein ist etwas anderes: eine Leistungsverpflichtung
    # gegenueber einem Kunden. Beides auf einem Konto heisst, dass weder der
    # Lieferantensaldo noch der Gutscheinbestand stimmt — und keiner von
    # beiden ist aus dem Konto heraus zu erklaeren. GoBD (Rz. 30 ff.,
    # Klarheit und Nachvollziehbarkeit) verlangt die Trennung.
    "1700": PosAccountDefinition(
        "Verbindlichkeiten aus ausgegebenen Gutscheinen", "liability", "current_liabilities"
    ),
    "1800": PosAccountDefinition("Privatentnahmen / Barauszahlungen", "equity", "equity"),
    "2150": PosAccountDefinition("Kassendifferenzen", "expense", "operating_expenses"),
    "8400": PosAccountDefinition("Umsatzerloese POS", "revenue", "revenue"),
}


@dataclass(frozen=True)
class Kassenkonten:
    """Konten der Kasse; Vorgabe SKR 03. ``None``: der Kontenrahmen hat keine Vorgabe, das Konto wird je Kasse gesetzt.

    Fachliche Entscheidung ABN-01 (23.12.2026): Bargeld zwischen Kasse und Bank steht auf dem eigenen Geldtransit
    Kasse/Bank (Kontenrolle GELDTRANSIT_KASSE_BANK, SKR03 1361 / SKR04 1461), erfolgsneutral und ohne Umsatzsteuer, bis
    der Kontoauszug die Bewegung bestaetigt. Kartenzahlungen stehen bis zur Gutschrift des Acquirers auf dem
    allgemeinen Geldtransit (SKR03 1360 / SKR04 1460) - getrennt vom Bargeldtransit (FIBU-03), den Bargeldbestand
    beruehren sie nie. Bis 21.12.2026 ging die Karte direkt auf die Bank, bis 23.12.2026 auf 1361/1461.
    Je Kasse ueberschreibbar (``settings.konten.bank`` / ``.karte``); ``pruefe_kassenkonten`` validiert die Wahl vor
    der ersten Buchung. Produktiv erst nach Abgleich mit dem tatsaechlichen Kontenplan des Mandanten.
    """

    kasse: str | None = "1000"
    karte: str | None = "1360"
    #: Geldtransit Kasse/Bank (Kontenrolle GELDTRANSIT_KASSE_BANK)
    bank: str | None = "1361"
    paypal: str | None = "1210"
    forderungen: str | None = "1400"
    gutscheine: str | None = "1700"
    privat: str | None = "1800"
    differenz: str | None = "2150"


KONTEN_JE_RAHMEN = {
    "SKR03": Kassenkonten(),
    "SKR04": Kassenkonten(kasse="1600", karte="1460", bank="1461", paypal=None, forderungen=None, gutscheine=None,
                          privat=None, differenz=None),
}


def kassenkonten(db, tenant_id: str, einstellungen: dict) -> Kassenkonten:
    """Konten nach Kontenrahmen des Mandanten, je Kasse ueberschreibbar (``settings.konten``)."""
    from app.finance.steuerschluessel import kontenrahmen

    rahmen = kontenrahmen(db, tenant_id)
    if rahmen not in KONTEN_JE_RAHMEN:
        raise ValueError("Der Kontenrahmen des Mandanten ist nicht festgelegt")
    eigene = {k: str(v) for k, v in (einstellungen.get("konten") or {}).items() if k in Kassenkonten.__annotations__ and v}
    konten = replace(KONTEN_JE_RAHMEN[rahmen], **eigene)
    pruefe_kassenkonten(konten)
    return konten


def pruefe_kassenkonten(konten: Kassenkonten) -> None:
    """Kontenfunktionen der Kasse duerfen sich kein Konto teilen (ABN-01): sonst verschwimmen Bargeldbestand,
    Bargeldtransit und Kartenverrechnung, und kein offener Posten ist mehr abstimmbar."""
    belegt: dict[str, str] = {}
    for rolle in ("kasse", "bank", "karte", "paypal", "privat", "differenz", "gutscheine", "forderungen"):
        konto = getattr(konten, rolle)
        if konto is None:
            continue
        if konto in belegt:
            raise ValueError(f"Konto {konto} ist zugleich '{belegt[konto]}' und '{rolle}' - jede Kontenfunktion der "
                             "Kasse braucht ein eigenes Konto")
        belegt[konto] = rolle


@dataclass(frozen=True)
class PosClosingAmounts:
    cash_sales: Decimal = ZERO
    card_sales: Decimal = ZERO
    paypal_sales: Decimal = ZERO
    b2b_sales: Decimal = ZERO
    voucher_redemptions: Decimal = ZERO
    voucher_issues: Decimal = ZERO
    cash_withdrawals: Decimal = ZERO
    #: Bargeld von der Kasse zur Bank und umgekehrt
    bank_deposits: Decimal = ZERO
    bank_withdrawals: Decimal = ZERO
    #: positiv = Fehlbetrag
    cash_difference: Decimal = ZERO

    @property
    def sales_total(self) -> Decimal:
        return (
            self.cash_sales
            + self.card_sales
            + self.paypal_sales
            + self.b2b_sales
            + self.voucher_redemptions
        )


@dataclass(frozen=True)
class PosAccountingLine:
    account_number: str
    debit: Decimal
    credit: Decimal
    description: str
    #: Transitreferenz einer Bargeldbewegung zur Bank (ADR-FIN-CASH-001 GT-01): verbindet Ausgangs- und Eingangsbuchung
    reference: str | None = None


@dataclass(frozen=True)
class Transit:
    """Bargeld zwischen Kasse und Bank: positiv zur Bank (Einzahlung), negativ von der Bank (Wechselgeld)."""

    referenz: str
    betrag: Decimal


#: Platzhalter fuer den Bruttoerloes; ``mit_umsatzsteuer`` ersetzt ihn durch die Konten der Steuerschluessel.
ERLOES = "8400"


def _zeile(konto: str, betrag: Decimal, text: str, referenz: str | None = None) -> PosAccountingLine:
    """Positiver Betrag im Soll, negativer im Haben: An einem Rueckgabetag kehren sich die Seiten um."""
    return PosAccountingLine(konto, max(betrag, ZERO), max(-betrag, ZERO), text, referenz)


def build_pos_closing_lines(amounts: PosClosingAmounts, konten: Kassenkonten = Kassenkonten(),
                            transite: tuple[Transit, ...] | None = None) -> list[PosAccountingLine]:
    """Buchungszeilen des Tagesabschlusses. ``transite``: Bargeld zwischen Kasse und Bank je Vorgang mit Referenz
    (GT-01/GT-02); ihre Summen muessen ``bank_deposits`` und ``bank_withdrawals`` entsprechen."""
    lines: list[PosAccountingLine] = []

    def soll(feld: str, betrag: Decimal, text: str, referenz: str | None = None) -> None:
        if betrag == ZERO:
            return
        konto = getattr(konten, feld)
        if konto is None:
            raise ValueError(f"Fuer '{feld}' ist in der Kasse kein Konto hinterlegt")
        lines.append(_zeile(konto, betrag, text, referenz))

    soll("kasse", amounts.cash_sales + amounts.voucher_issues, "Kasseneinnahmen Bar")
    soll("karte", amounts.card_sales, "EC- und Kartenzahlungen")
    soll("paypal", amounts.paypal_sales, "PayPal-Zahlungen")
    soll("forderungen", amounts.b2b_sales, "B2B-Forderungen")
    soll("gutscheine", amounts.voucher_redemptions, "Eingeloeste Gutscheine")
    if amounts.sales_total != ZERO:
        lines.append(_zeile(ERLOES, -amounts.sales_total, "Umsatzerloese POS"))
    soll("gutscheine", -amounts.voucher_issues, "Ausgegebene Gutscheine")
    soll("privat", amounts.cash_withdrawals, "Barentnahme / Barauszahlung")
    soll("kasse", -amounts.cash_withdrawals, "Barentnahme aus Kasse")
    if transite is None:
        transite = tuple(t for t in (Transit("", amounts.bank_deposits), Transit("", -amounts.bank_withdrawals))
                         if t.betrag != ZERO)
    elif (sum((t.betrag for t in transite if t.betrag > ZERO), ZERO) != amounts.bank_deposits
          or -sum((t.betrag for t in transite if t.betrag < ZERO), ZERO) != amounts.bank_withdrawals):
        raise ValueError("Transitvorgaenge passen nicht zu Einzahlung und Auszahlung des Tages")
    for t in transite:
        text = ("Bareinzahlung zur Bank" if t.betrag > ZERO else "Wechselgeld von der Bank") + (
            f" {t.referenz}" if t.referenz else "")
        soll("bank", t.betrag, text, t.referenz or None)
        soll("kasse", -t.betrag, text, t.referenz or None)
    abweichung = "Kassenfehlbetrag" if amounts.cash_difference > ZERO else "Kassenueberbestand"
    soll("differenz", amounts.cash_difference, abweichung)
    soll("kasse", -amounts.cash_difference, abweichung)

    debit = sum((line.debit for line in lines), ZERO)
    credit = sum((line.credit for line in lines), ZERO)
    if debit != credit:
        raise ValueError(f"POS-Buchung ist nicht ausgeglichen: Soll={debit}, Haben={credit}")
    return lines


@dataclass(frozen=True)
class PosVerkaufsschluessel:
    """Steuerschluessel, auf den die Kasse einen Umsatzsteuersatz bucht (aus ``domain_erp.tax_keys``)."""

    code: str
    satz: Decimal
    erloeskonto: str
    steuerkonto: str | None


def mit_umsatzsteuer(
    lines: list[PosAccountingLine],
    brutto_je_satz: dict[Decimal, Decimal],
    schluessel: dict[Decimal, PosVerkaufsschluessel],
) -> list[PosAccountingLine]:
    """Ersetzt den Brutto-Erloes (8400) durch Netto-Erloes und Umsatzsteuer je Satz.

    Bis 19.11.2026 ging der ganze Kassenumsatz brutto auf 8400 - ohne Umsatzsteuer. Je Satz wird aus dem Brutto
    zurueckgerechnet: Netto = Brutto * 100 / (100 + Satz), auf Cent gerundet; die Steuer ist der Rest, damit die
    Summe je Satz bitgleich das Brutto bleibt. Konten kommen aus dem Steuerschluessel, nie aus einer Vorgabe.
    """
    umsatz = sum((line.credit - line.debit for line in lines if line.account_number == ERLOES), ZERO)
    if sum(brutto_je_satz.values(), ZERO) != umsatz:
        raise ValueError(
            f"Brutto je Steuersatz ({sum(brutto_je_satz.values(), ZERO)}) deckt den Kassenumsatz ({umsatz}) nicht"
        )
    neu: list[PosAccountingLine] = [line for line in lines if line.account_number != ERLOES]
    for satz in sorted(brutto_je_satz):
        brutto = brutto_je_satz[satz]
        if brutto == ZERO:
            continue
        k = schluessel[satz]
        netto = (brutto * Decimal("100") / (Decimal("100") + satz)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        steuer = brutto - netto
        neu.append(_zeile(k.erloeskonto, -netto, f"Umsatzerloese POS {format(satz, 'f')} %"))
        if steuer != ZERO:
            if not k.steuerkonto:
                raise ValueError(f"Steuerschluessel {k.code} ({format(satz, 'f')} %) hat kein Umsatzsteuerkonto")
            neu.append(_zeile(k.steuerkonto, -steuer, f"Umsatzsteuer POS {format(satz, 'f')} %"))
    return neu


def pos_buchungszeilen_mit_ust(db, tenant_id: str, buchung, lines: list[PosAccountingLine], summary: dict,
                               stichtag) -> tuple[list[PosAccountingLine], dict[str, str]]:
    """Buchungszeilen des Tagesabschlusses mit Umsatzsteuer je Satz und aufgeloesten Konten - vor der TSE-Signatur.

    Prueft die Periode, waehlt je Kassensteuersatz den Verkaufs-Steuerschluessel und loest alle Konten des Mandanten
    auf. Jedes Hindernis wird ``ValueError``: Ist der TSE-Abschluss erst signiert, darf die Buchung nicht mehr
    scheitern. Vorgaenge ohne Steuersaetze (vor dem 19.11.2026) sperren den Abschluss, statt eine Steuer anzunehmen.
    """
    from app.core.exceptions import DomainError
    from app.finance.steuerschluessel import Steuerklaerung, kassen_verkaufsschluessel

    brutto_je_satz = dict(summary.get("gross_by_rate") or {})
    try:
        buchung.check_period_open(stichtag.strftime("%Y-%m"))
        # Auch ohne Erloeszeile: Verkauf zu 19 % und gleich hohe Rueckgabe zu 7 % heben sich im Brutto auf, nicht in der Steuer.
        if any(line.account_number == ERLOES for line in lines) or any(brutto_je_satz.values()):
            # Gutscheine stehen nicht im Brutto je Satz: verkaufte sind kein Erloes, eingeloeste schon (zum Warensatz).
            waren = (Decimal(str(summary.get("gross_total") or 0)) - Decimal(str(summary.get("gutscheine_ausgegeben") or 0))
                     + Decimal(str(summary.get("gutscheine_eingeloest") or 0)))
            if summary.get("gross_by_rate_total", ZERO) != waren:
                raise ValueError("Kassiervorgaenge ohne Steuersaetze (vor dem 19.11.2026) - Umsatzsteuer nicht bestimmbar")
            schluessel = {satz: PosVerkaufsschluessel(code, satz, erloes, steuer) for satz, (code, erloes, steuer)
                          in kassen_verkaufsschluessel(db, tenant_id, list(brutto_je_satz)).items()}
            lines = mit_umsatzsteuer(lines, brutto_je_satz, schluessel)
        konten = {line.account_number: buchung.account_id_for_number(line.account_number) for line in lines}
    except (DomainError, Steuerklaerung) as fehler:
        raise ValueError(str(fehler)) from fehler
    return lines, konten
