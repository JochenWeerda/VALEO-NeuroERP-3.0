"""Saatgutmengen aus Gebinde, Kornzahl je EH und partieweisem Nettogewicht berechnen."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from app.core.agrar_units import (
    ArtikelEinheiten,
    ChargenEinheiten,
    ist_zulaessige_menge,
    normalisiere,
)


class Kornbezug(str, Enum):
    PHYSISCH = "physisch"
    KEIMFAEHIG = "keimfaehig"


def _positiv(wert: Decimal, feld: str) -> None:
    if not isinstance(wert, Decimal) or not wert.is_finite() or wert <= 0:
        raise ValueError(f"{feld} muss eine positive endliche Dezimalzahl sein.")


def _pruefe_qualitaet(tkg_gramm: Decimal | None, keimfaehigkeit_prozent: Decimal | None) -> None:
    if keimfaehigkeit_prozent is not None:
        _positiv(keimfaehigkeit_prozent, "Keimfähigkeit")
        if keimfaehigkeit_prozent > 100:
            raise ValueError("Keimfähigkeit über 100 Prozent.")
    if tkg_gramm is not None:
        _positiv(tkg_gramm, "Tausendkorngewicht")


@dataclass(frozen=True)
class SaatgutEH:
    """Verkaufsdeklaration des Artikels, unabhängig von der konkreten Partie."""

    koerner_je_eh: int
    bezug: Kornbezug

    def __post_init__(self) -> None:
        if type(self.koerner_je_eh) is not int or self.koerner_je_eh <= 0:
            raise ValueError("Kornzahl je EH muss positiv und ganzzahlig sein.")
        if not isinstance(self.bezug, Kornbezug):
            raise TypeError("Kornbezug muss ein Wert des Enums Kornbezug sein.")

    def partie(
        self,
        artikel: ArtikelEinheiten,
        charge: str,
        *,
        tkg_gramm: Decimal | None = None,
        keimfaehigkeit_prozent: Decimal | None = None,
        netto_kg_je_eh: Decimal | None = None,
    ) -> ChargenEinheiten:
        """Gemessenes Netto hat Vorrang. Ohne belastbare Daten bleibt EH → kg offen."""
        if not charge.strip() or normalisiere(artikel.basis_einheit) != "einheit":
            raise ValueError("Partienummer und Bestandsführung in EH erforderlich.")
        if artikel.faktor("eh", "kg") is not None:
            raise ValueError("Kein fixes EH-Gewicht am Artikel zulässig.")
        _pruefe_qualitaet(tkg_gramm, keimfaehigkeit_prozent)
        gewicht = netto_kg_je_eh
        if gewicht is not None:
            _positiv(gewicht, "Nettogewicht")
        elif tkg_gramm is not None:
            if self.bezug == Kornbezug.PHYSISCH:
                gewicht = tkg_gramm * self.koerner_je_eh / 1_000_000
            elif keimfaehigkeit_prozent is not None:
                gewicht = tkg_gramm * self.koerner_je_eh / (10_000 * keimfaehigkeit_prozent)
        faktoren = () if gewicht is None else (("eh", "kg", gewicht),)
        return ChargenEinheiten(charge, artikel, faktoren)


@dataclass(frozen=True)
class SaatgutMenge:
    kg: Decimal | None
    eh: Decimal | None
    garantierte_keimfaehige_koerner: Decimal | None


def saatgutmenge(
    artikel: ArtikelEinheiten,
    menge: Decimal,
    einheit: str,
    *,
    deklaration: SaatgutEH | None = None,
    charge: str | None = None,
    tkg_gramm: Decimal | None = None,
    keimfaehigkeit_prozent: Decimal | None = None,
    netto_kg_je_eh: Decimal | None = None,
) -> SaatgutMenge:
    """Erfasst Gebinde in der Bestandsgröße. Gewicht ersetzt keine EH im Beleg."""
    _positiv(menge, "Menge")
    if not ist_zulaessige_menge(artikel, menge, einheit):
        raise ValueError("Unzulässige Teilmenge.")
    basis = normalisiere(artikel.basis_einheit)
    if artikel.faktor("eh", "kg") is not None:
        raise ValueError("Keine feste Umrechnung zwischen EH und kg am Artikel.")
    faktor = artikel.faktor(einheit, basis)
    if faktor is None:
        raise ValueError("Gebindefaktor fehlt.")
    bestand = menge * faktor
    _positiv(bestand, "Bestandsmenge")
    if basis == "kg" and deklaration is None and netto_kg_je_eh is None:
        _pruefe_qualitaet(tkg_gramm, keimfaehigkeit_prozent)
        return SaatgutMenge(bestand, None, None)
    if basis != "einheit" or deklaration is None:
        raise ValueError("Bestandseinheit und EH-Deklaration passen nicht zusammen.")
    if not ist_zulaessige_menge(artikel, bestand, basis):
        raise ValueError("Unzulässige Teilmenge in EH.")
    garantie = bestand * deklaration.koerner_je_eh if deklaration.bezug == Kornbezug.KEIMFAEHIG else None
    if charge is None and all(x is None for x in (tkg_gramm, keimfaehigkeit_prozent, netto_kg_je_eh)):
        return SaatgutMenge(None, bestand, garantie)
    profil = deklaration.partie(
        artikel,
        charge or "",
        tkg_gramm=tkg_gramm,
        keimfaehigkeit_prozent=keimfaehigkeit_prozent,
        netto_kg_je_eh=netto_kg_je_eh,
    )
    kg = profil.faktor("eh", "kg")
    return SaatgutMenge(None if kg is None else bestand * kg, bestand, garantie)
