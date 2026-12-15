"""Generisches Mengen- und Qualitaetsabrechnungsmodell (Nutzerentscheidung 08.12.2026) - domaenenuebergreifend.

Jede Position einer Mengen-/Qualitaetsabrechnung (Ernteannahme, Wareneingang, Strecke, Selbstfakturierung,
Einkaufsrechnung) gehoert genau einer Kategorie an:

* **A - physische Warenbewegung**: gewogene/gelieferte Menge (Wiegeschein, Wareneingang). Nur A wirkt auf den Lager-
  bestand - und nur bei eigenem Lager (Strecke: keine Lagerwirkung).
* **B - kaufmaennische Abrechnungsmenge**: A nach Feuchte, Besatz, Windabgang, rechnerischem Schwund,
  Gewichtsdifferenz. Ein Mengenabzug (A - B) aendert **nie** den Lagerbestand; tatsaechlicher physischer Trocknungs-,
  Reinigungs- oder Lagerschwund ist eine **eigene Warenbewegung** (Kategorie A, eigener Beleg).
* **C - monetaere Preis- und Qualitaetskorrekturen**: Protein, Oel, Hektolitergewicht, Mykotoxin, Kontraktformel -
  Preis je Einheit oder eigene Anpassungsposition der Ware (Steuer der Ware).
* **D - eigenstaendige Dienstleistungen und Nebenkosten**: Trocknung, Reinigung, Lagergeld, Fracht, Maut,
  Wiegegebuehr - eigene Position mit eigenem Steuerschluessel (Leistung, nicht Ware).

Fibu/Controlling unterscheidet je Position die **Behandlung** - nie pauschal „Beschaffungskosten“ fuer C und D
(Doppelzaehlung in Bewertung, Rohertrag und Deckungsbeitrag vermeiden):

* ``anschaffungspreiskorrektur`` (C im Einkauf: mindert/erhoeht die Anschaffungskosten der Ware),
* ``erloesschmaelerung`` (C im Verkauf),
* ``anschaffungsnebenkosten`` (D, dem Erwerb einzeln zurechenbar, aktivierungsfaehig - z. B. Eingangsfracht),
* ``dienstleistung`` (D als eigenstaendige Leistung - z. B. Lagergeld, Trocknung als Dienstleistung an den Landwirt),
* ``menge`` (A/B: Mengenangaben ohne eigenen Betrag).
"""
from __future__ import annotations

from enum import Enum


class Kategorie(str, Enum):
    PHYSISCH = "A"
    ABRECHNUNGSMENGE = "B"
    PREISKORREKTUR = "C"
    DIENSTLEISTUNG = "D"


class Behandlung(str, Enum):
    MENGE = "menge"
    ANSCHAFFUNGSPREISKORREKTUR = "anschaffungspreiskorrektur"
    ERLOESSCHMAELERUNG = "erloesschmaelerung"
    ANSCHAFFUNGSNEBENKOSTEN = "anschaffungsnebenkosten"
    DIENSTLEISTUNG = "dienstleistung"


#: Welche Kategorien den physischen Lagerbestand beruehren duerfen.
LAGERWIRKSAM = frozenset({Kategorie.PHYSISCH})

#: Zulaessige Behandlung je Kategorie (Pruefung der Regelwerke und Belegpositionen).
ZULAESSIG: dict[Kategorie, frozenset[Behandlung]] = {
    Kategorie.PHYSISCH: frozenset({Behandlung.MENGE}),
    Kategorie.ABRECHNUNGSMENGE: frozenset({Behandlung.MENGE}),
    Kategorie.PREISKORREKTUR: frozenset({Behandlung.ANSCHAFFUNGSPREISKORREKTUR, Behandlung.ERLOESSCHMAELERUNG}),
    Kategorie.DIENSTLEISTUNG: frozenset({Behandlung.ANSCHAFFUNGSNEBENKOSTEN, Behandlung.DIENSTLEISTUNG}),
}


def lagerwirksam(kategorie: Kategorie) -> bool:
    """Nur physische Warenbewegungen (A) aendern den Bestand - Abzuege (B), Korrekturen (C), Leistungen (D) nie."""
    return Kategorie(kategorie) in LAGERWIRKSAM


def pruefe(kategorie: Kategorie, behandlung: Behandlung) -> None:
    if Behandlung(behandlung) not in ZULAESSIG[Kategorie(kategorie)]:
        raise ValueError(f"Behandlung {behandlung} ist fuer Kategorie {kategorie} nicht zulaessig.")
