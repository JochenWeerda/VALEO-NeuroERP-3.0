"""Genossenschaftliche Ergebnisverwendung - der Rechenkern (M3, ADR-087).

Rechnet, bucht nicht. Aus Jahresergebnis, Vortraegen, Rückvergütung, Bilanzsumme und dem Satzungsprofil
(``app.finance.satzungsprofil``) entsteht ein **Vorschlag**: Mindestzufuehrungen zu den Rücklagen, Dividende,
neuer Gewinnvortrag - und die Kontrollen, ob er so beschlossen werden kann. Ein Vorschlag erzeugt keine
Dividendenverbindlichkeit; die entsteht erst mit dem Beschluss der Generalversammlung (§ 48 GenG, Satzung § 43).

Je Mitglied: Dividendenbasis nach der Quartalsregel, Aufteilung einer Gutschrift in Zuschreibung zum
Geschaeftsguthaben und Auszahlung, Kapitalertragsteuer, Verlustanteile nach Geschaeftsanteilen.

Rundung, an einer Stelle entschieden:

* Mindestzufuehrungen werden auf den Cent **aufgerundet** - "mindestens 50 Prozent" darf nicht um einen halben Cent
  unterschritten werden.
* Dividende und Rückvergütung je Mitglied kaufmaennisch auf den Cent; die Summe ist die Summe der Mitgliederbetraege,
  damit Hauptbuch und Mitglieder-Nebenbuch centgenau gleich sind.
* Steuerabzuege werden auf den Cent **abgerundet** (Bruchteile eines Cents bleiben ausser Ansatz, § 4 SolZG; fuer
  Kapitalertrag- und Kirchensteuer gleich gehandhabt - fachlicher Pruefpunkt in ADR-087).
* Verlustanteile nach groesstem Rest, damit ihre Summe genau den beschlossenen Betrag trifft.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, ROUND_UP, Decimal

from app.finance.satzungsprofil import Satzungsprofil

NULL = Decimal("0.00")
CENT = Decimal("0.01")


def _auf(betrag: Decimal) -> Decimal:
    return betrag.quantize(CENT, rounding=ROUND_UP)


def _kaufmaennisch(betrag: Decimal) -> Decimal:
    return betrag.quantize(CENT, rounding=ROUND_HALF_UP)


def _ab(betrag: Decimal) -> Decimal:
    return betrag.quantize(CENT, rounding=ROUND_DOWN)


def _betrag(wert: Decimal | int | str, name: str, *, negativ: bool = False) -> Decimal:
    zahl = Decimal(str(wert))
    if not negativ and zahl < 0:
        raise ValueError(f"{name} darf nicht negativ sein")
    return zahl.quantize(CENT)


# --- Ergebnisverwendung des Geschaeftsjahres -------------------------------------------------------------------------

@dataclass(frozen=True)
class Abschlusszahlen:
    """Was der Jahresabschluss liefert und was beschlossen werden soll."""

    #: Jahresueberschuss (positiv) bzw. -fehlbetrag (negativ) **nach** der Rückvergütung.
    jahresergebnis: Decimal
    bilanzsumme: Decimal
    #: Bestand der gesetzlichen Rücklage vor der Zufuehrung dieses Jahres.
    gesetzliche_ruecklage: Decimal
    gewinnvortrag: Decimal = NULL
    verlustvortrag: Decimal = NULL
    #: Von Vorstand und Aufsichtsrat vorgesehene Rückvergütung (Satzung § 39, § 42a).
    rueckverguetung: Decimal = NULL
    #: Vorgeschlagener oder beschlossener Dividendensatz, ``None`` = keine Dividende.
    dividendensatz: Decimal | None = None
    #: Dividendenberechtigtes Geschaeftsguthaben (Summe der Mitgliederbasen, ``dividendenbasis``).
    dividendenbasis: Decimal = NULL
    #: Summe der je Mitglied gerundeten Dividenden (``dividende_je_mitglied``). Gesetzt, wenn die Basis aus dem
    #: Mitglieder-Nebenbuch kommt - dann ist die gebuchte Dividende genau die Summe der Mitgliederabrechnungen.
    dividende_je_mitglied_summe: Decimal | None = None
    #: Ueber die Mindestzufuehrung hinaus vorgeschlagene Zufuehrungen.
    weitere_gesetzliche: Decimal = NULL
    weitere_andere: Decimal = NULL


@dataclass(frozen=True)
class Kontrolle:
    name: str
    erfuellt: bool
    hinweis: str = ""


@dataclass
class Verwendungsvorschlag:
    basis: Decimal
    jahresergebnis: Decimal
    gesetzliche_mindest: Decimal = NULL
    gesetzliche: Decimal = NULL
    andere_mindest: Decimal = NULL
    andere: Decimal = NULL
    dividende: Decimal = NULL
    gewinnvortrag_neu: Decimal = NULL
    #: Bilanzverlust, der zu decken oder vorzutragen ist (positiv), sonst 0.
    bilanzverlust: Decimal = NULL
    kontrollen: list[Kontrolle] = field(default_factory=list)

    @property
    def verwendet(self) -> Decimal:
        return self.gesetzliche + self.andere + self.dividende + self.gewinnvortrag_neu

    @property
    def beschlussfaehig(self) -> bool:
        return all(k.erfuellt for k in self.kontrollen)


def ergebnisbasis(profil: Satzungsprofil, zahlen: Abschlusszahlen) -> Decimal:
    """Jahresergebnis zuzueglich Gewinnvortrag bzw. abzueglich Verlustvortrag, wie die Satzung es verlangt (§ 38/§ 39)."""
    basis = _betrag(zahlen.jahresergebnis, "Jahresergebnis", negativ=True)
    if profil.basis_mit_gewinnvortrag:
        basis += _betrag(zahlen.gewinnvortrag, "Gewinnvortrag")
    if profil.basis_abzueglich_verlustvortrag:
        basis -= _betrag(zahlen.verlustvortrag, "Verlustvortrag")
    return basis


def schlage_verwendung_vor(profil: Satzungsprofil, zahlen: Abschlusszahlen) -> Verwendungsvorschlag:
    """Der Ergebnisverwendungsvorschlag mit seinen Kontrollen.

    Ist die Ergebnisbasis nicht positiv, gibt es nichts zu verteilen: Ein Bilanzverlust geht an den
    Verlustdeckungsassistenten (``verlustanteile``), ein Nullergebnis bleibt ohne Verwendung.
    """
    basis = ergebnisbasis(profil, zahlen)
    vorschlag = Verwendungsvorschlag(basis=basis, jahresergebnis=_betrag(zahlen.jahresergebnis, "Jahresergebnis",
                                                                         negativ=True))
    if basis <= NULL:
        vorschlag.bilanzverlust = -basis
        if zahlen.dividendensatz:
            vorschlag.kontrollen.append(Kontrolle("Dividende nur aus einem Bilanzgewinn", False,
                                                  "Ohne positive Ergebnisbasis ist keine Dividende verteilbar."))
        if basis < NULL:
            vorschlag.kontrollen.append(Kontrolle("Bilanzverlust gedeckt oder vorgetragen", False,
                                                  "Verlustdeckung beschliessen (Satzung § 44)."))
        return vorschlag

    bilanzsumme = _betrag(zahlen.bilanzsumme, "Bilanzsumme")
    bestand = _betrag(zahlen.gesetzliche_ruecklage, "Gesetzliche Rücklage")
    ziel = _kaufmaennisch(profil.gesetzlich_zielsatz * bilanzsumme)
    if bestand >= ziel:
        gesetzlich = NULL
    else:
        gesetzlich = _auf(profil.gesetzlich_mindestsatz * basis)
        if profil.gesetzlich_zielregel == "CAP_AT_TARGET":
            gesetzlich = min(gesetzlich, ziel - bestand)
    rueckverguetung = _betrag(zahlen.rueckverguetung, "Rückvergütung")
    andere = _auf(profil.andere_mindestsatz * basis) + _auf(profil.andere_rueckverguetungssatz * rueckverguetung)
    vorschlag.gesetzliche_mindest = gesetzlich
    vorschlag.andere_mindest = andere
    vorschlag.gesetzliche = gesetzlich + _betrag(zahlen.weitere_gesetzliche, "Weitere gesetzliche Zufuehrung")
    vorschlag.andere = andere + _betrag(zahlen.weitere_andere, "Weitere andere Zufuehrung")
    if zahlen.dividendensatz:
        satz = Decimal(str(zahlen.dividendensatz))
        if not NULL < satz <= Decimal("1"):
            raise ValueError("Dividendensatz muss zwischen 0 und 1 liegen")
        vorschlag.dividende = (_betrag(zahlen.dividende_je_mitglied_summe, "Dividende")
                               if zahlen.dividende_je_mitglied_summe is not None
                               else _kaufmaennisch(satz * _betrag(zahlen.dividendenbasis, "Dividendenbasis")))

    rest = basis - vorschlag.gesetzliche - vorschlag.andere - vorschlag.dividende
    vorschlag.gewinnvortrag_neu = max(rest, NULL)
    vorschlag.kontrollen.append(Kontrolle(
        "Mindestzufuehrungen gedeckt", basis >= gesetzlich + andere,
        "" if basis >= gesetzlich + andere else
        f"Die Ergebnisbasis {basis} reicht fuer die Mindestzufuehrungen {gesetzlich + andere} nicht - "
        "die vorgesehene Rückvergütung ist zu hoch (Satzung § 42a: angemessener Jahresueberschuss)."))
    vorschlag.kontrollen.append(Kontrolle(
        "Verteilbares Ergebnis nicht ueberschritten", rest >= NULL,
        "" if rest >= NULL else f"Rücklagen und Dividende uebersteigen die Ergebnisbasis um {-rest}."))
    return vorschlag


# --- Je Mitglied ----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Einzahlung:
    datum: date
    betrag: Decimal


def _naechstes_quartal(tag: date) -> date:
    quartal = (tag.month - 1) // 3
    if quartal == 3:
        return date(tag.year + 1, 1, 1)
    return date(tag.year, 3 * quartal + 4, 1)


def _monate(von: date, bis: date) -> int:
    """Volle Monate von ``von`` (Monatserster) bis einschliesslich des Monats von ``bis``."""
    return (bis.year - von.year) * 12 + bis.month - von.month + 1


def dividendenbasis(profil: Satzungsprofil, gj_beginn: date, gj_ende: date, guthaben_vorjahresende: Decimal,
                    einzahlungen: tuple[Einzahlung, ...] | list[Einzahlung] = ()) -> Decimal:
    """Dividendenberechtigtes Guthaben eines Mitglieds (Satzung § 43).

    Das Geschaeftsguthaben am Schluss des vorhergegangenen Geschaeftsjahres, dazu jede Einzahlung des abgelaufenen
    Jahres vom ersten Tag des auf sie folgenden Kalendervierteljahres an, zeitanteilig in vollen Monaten.
    """
    basis = _betrag(guthaben_vorjahresende, "Geschaeftsguthaben")
    if profil.dividende_nachzahlungen == "NONE":
        return basis
    monate_gj = _monate(gj_beginn, gj_ende)
    for zahlung in einzahlungen:
        if not gj_beginn <= zahlung.datum <= gj_ende:
            continue
        ab = _naechstes_quartal(zahlung.datum)
        if ab > gj_ende:
            continue
        basis += _betrag(zahlung.betrag, "Einzahlung") * _monate(ab, gj_ende) / monate_gj
    return _kaufmaennisch(basis)


def dividende_je_mitglied(satz: Decimal, basen: dict[str, Decimal]) -> dict[str, Decimal]:
    """Die Dividende je Mitglied; ihre Summe ist die zu buchende Dividende."""
    return {mitglied: _kaufmaennisch(Decimal(str(satz)) * Decimal(str(basis))) for mitglied, basis in basen.items()}


@dataclass(frozen=True)
class Gutschrift:
    zuschreibung: Decimal
    auszahlung: Decimal


def teile_gutschrift(betrag: Decimal, *, offene_einzahlung: Decimal = NULL, verlustminderung: Decimal = NULL,
                     bis_volleinzahlung: bool, wiederauffuellung: bool,
                     zuschreibungssatz: Decimal = Decimal("1")) -> Gutschrift:
    """Teilt eine Gutschrift (Dividende oder Rückvergütung) in Zuschreibung zum Geschaeftsguthaben und Auszahlung.

    Zugeschrieben wird hoechstens ``zuschreibungssatz`` des Betrags und hoechstens die Luecke bis zum vollen
    Geschaeftsanteil (offene Einzahlung) bzw. bis zur Wiederauffuellung nach einer Verlustabschreibung.
    """
    betrag = _betrag(betrag, "Gutschrift")
    luecke = NULL
    if bis_volleinzahlung:
        luecke += _betrag(offene_einzahlung, "Offene Einzahlung")
    if wiederauffuellung:
        luecke += _betrag(verlustminderung, "Verlustminderung")
    zuschreibung = min(_kaufmaennisch(betrag * Decimal(str(zuschreibungssatz))), luecke)
    return Gutschrift(zuschreibung=zuschreibung, auszahlung=betrag - zuschreibung)


@dataclass(frozen=True)
class Steuerprofil:
    """Steuerliche Behandlung des Mitglieds beim Kapitalertragsteuerabzug."""

    kirchensteuersatz: Decimal = NULL
    #: Noch nicht verbrauchtes Volumen des Freistellungsauftrags.
    freistellung_rest: Decimal = NULL
    #: Nichtveranlagungs-Bescheinigung: kein Abzug.
    nv_bescheinigung: bool = False


@dataclass(frozen=True)
class Steuerabzug:
    brutto: Decimal
    freigestellt: Decimal
    kapitalertragsteuer: Decimal
    solidaritaetszuschlag: Decimal
    kirchensteuer: Decimal

    @property
    def abzug(self) -> Decimal:
        return self.kapitalertragsteuer + self.solidaritaetszuschlag + self.kirchensteuer

    @property
    def netto(self) -> Decimal:
        return self.brutto - self.abzug


KAPEST_SATZ = Decimal("0.25")
SOLI_SATZ = Decimal("0.055")


def steuerabzug(brutto: Decimal, profil: Steuerprofil) -> Steuerabzug:
    """Kapitalertragsteuer, Solidaritaetszuschlag und Kirchensteuer auf eine Dividende (§§ 43, 43a, 44a EStG).

    Mit Kirchensteuer mindert sie die Kapitalertragsteuer: KapESt = e / (4 + k) (§ 43a Abs. 1 Satz 2 i. V. m. § 32d
    Abs. 1 Satz 4 EStG). Die Dividende ist auch dann zugeflossen, wenn sie dem Geschaeftsguthaben zugeschrieben wird.
    """
    brutto = _betrag(brutto, "Dividende")
    if profil.nv_bescheinigung:
        return Steuerabzug(brutto, brutto, NULL, NULL, NULL)
    frei = min(brutto, _betrag(profil.freistellung_rest, "Freistellungsvolumen"))
    bemessung = brutto - frei
    k = Decimal(str(profil.kirchensteuersatz))
    if k not in (Decimal("0"), Decimal("0.08"), Decimal("0.09")):
        raise ValueError("Kirchensteuersatz muss 0, 8 oder 9 Prozent sein")
    kapest = _ab(bemessung / (4 + k)) if k else _ab(bemessung * KAPEST_SATZ)
    return Steuerabzug(brutto=brutto, freigestellt=frei, kapitalertragsteuer=kapest,
                       solidaritaetszuschlag=_ab(kapest * SOLI_SATZ), kirchensteuer=_ab(kapest * k))


@dataclass(frozen=True)
class Verlustverteilung:
    anteile: dict[str, Decimal]
    #: Was die Geschaeftsguthaben nicht tragen (keine Nachschusspflicht) und anders zu decken ist.
    ungedeckt: Decimal


def verlustanteile(betrag: Decimal, anteile: dict[str, int], guthaben: dict[str, Decimal]) -> Verlustverteilung:
    """Verteilt eine beschlossene Verlustabschreibung auf die Geschaeftsguthaben (Satzung § 44 Abs. 3).

    Schluessel: die Geschaeftsanteile bei Beginn des Verlustjahres. Kein Guthaben wird negativ; was es nicht traegt,
    bleibt ``ungedeckt`` und muss anders gedeckt werden.
    """
    betrag = _betrag(betrag, "Verlustabschreibung")
    summe = sum(anteile.values())
    if summe <= 0:
        raise ValueError("Ohne Geschaeftsanteile ist keine Verlustabschreibung verteilbar")
    roh = {m: betrag * Decimal(a) / Decimal(summe) for m, a in anteile.items()}
    verteilt = {m: _ab(wert) for m, wert in roh.items()}
    rest = int((betrag - sum(verteilt.values(), NULL)) / CENT)
    for mitglied in sorted(roh, key=lambda m: (-(roh[m] - verteilt[m]), m))[:rest]:
        verteilt[mitglied] += CENT
    gedeckt = {m: min(wert, _betrag(guthaben.get(m, NULL), "Geschaeftsguthaben")) for m, wert in verteilt.items()}
    return Verlustverteilung(anteile=gedeckt, ungedeckt=betrag - sum(gedeckt.values(), NULL))
