"""Abnahmefälle für Saatgut nach Gewicht und deklarierter Kornzahl."""

from decimal import Decimal as D

import pytest

from app.core.agrar_units import ArtikelEinheiten, Gebinde
from app.core.kaufmaennisch import positionsbetraege
from app.core.saatgut_einheiten import Kornbezug, SaatgutEH, SaatgutMenge, saatgutmenge

pytestmark = pytest.mark.unit

LINIE = ArtikelEinheiten("kg", "dt", (Gebinde("Sack", D(25)), Gebinde("BigBag", D(500))))
HYBRID = ArtikelEinheiten("EH", gebinde=(Gebinde("BigBag", D(2)),), teilbar=False)
GARANTIE = SaatgutEH(900_000, Kornbezug.KEIMFAEHIG)


@pytest.mark.parametrize(
    "anzahl, gebinde, kg, netto",
    [
        (4, "Sack", 100, 72),
        (20, "Sack", 500, 360),
        (1, "BigBag", 500, 360),
    ],
)
def test_z_saatgetreide_ohne_kornzahl(anzahl, gebinde, kg, netto):
    ergebnis = saatgutmenge(LINIE, D(anzahl), gebinde)
    assert ergebnis == SaatgutMenge(D(kg), None, None)
    assert positionsbetraege(ergebnis.kg, D(72), preisbezug=D(100)).netto == D(netto)


def test_z_saatgetreide_qualitaet_aendert_nicht_das_gewicht():
    assert saatgutmenge(LINIE, D(1), "dt", tkg_gramm=D(43), keimfaehigkeit_prozent=D(95)).kg == 100


def test_gleiche_garantie_unterschiedliches_partiegewicht():
    a = saatgutmenge(
        HYBRID,
        D(1),
        "BigBag",
        deklaration=GARANTIE,
        charge="A",
        tkg_gramm=D(42),
        keimfaehigkeit_prozent=D(95),
    )
    b = saatgutmenge(
        HYBRID, D(2), "EH", deklaration=GARANTIE, charge="B", tkg_gramm=D(40), keimfaehigkeit_prozent=D(90)
    )
    assert a.eh == b.eh == 2
    assert a.garantierte_keimfaehige_koerner == b.garantierte_keimfaehige_koerner == 1_800_000
    assert a.kg.quantize(D("0.01")) == D("79.58")
    assert b.kg == D(80)
    assert HYBRID.faktor("eh", "kg") is None


def test_physische_koerner_ohne_keimzuschlag():
    artikel = SaatgutEH(500_000, Kornbezug.PHYSISCH)
    assert saatgutmenge(
        HYBRID, D(1), "EH", deklaration=artikel, charge="A", tkg_gramm=D(42), keimfaehigkeit_prozent=D(85)
    ) == SaatgutMenge(D(21), D(1), None)


def test_gemessenes_gewicht_hat_vorrang_und_gilt_nur_in_der_charge():
    profil = GARANTIE.partie(
        HYBRID, "A", tkg_gramm=D(41), keimfaehigkeit_prozent=D(92), netto_kg_je_eh=D("38.7")
    )
    assert profil.faktor("BigBag", "kg") == D("77.4")
    assert GARANTIE.partie(HYBRID, "B", tkg_gramm=D(41)).faktor("EH", "kg") is None
    assert saatgutmenge(HYBRID, D(1), "EH", deklaration=GARANTIE) == SaatgutMenge(None, D(1), D(900_000))


@pytest.mark.parametrize(
    "angaben",
    [
        {"tkg_gramm": D(0)},
        {"keimfaehigkeit_prozent": D(101)},
        {"keimfaehigkeit_prozent": D(0)},
        {"netto_kg_je_eh": D(-1)},
        {"netto_kg_je_eh": D("NaN")},
        {"tkg_gramm": D("Infinity")},
    ],
)
def test_ungueltige_partiedaten(angaben):
    with pytest.raises(ValueError):
        GARANTIE.partie(HYBRID, "A", **angaben)


@pytest.mark.parametrize(
    "menge, einheit, angaben",
    [
        (D(1), "EH", {}),
        (D(1), "kg", {"deklaration": GARANTIE}),
        (D("0.5"), "EH", {"deklaration": GARANTIE}),
        (D(0), "EH", {"deklaration": GARANTIE}),
        (D(1), "EH", {"deklaration": GARANTIE, "netto_kg_je_eh": D(38)}),
    ],
)
def test_fehlende_oder_widerspruechliche_bezuege(menge, einheit, angaben):
    with pytest.raises(ValueError):
        saatgutmenge(HYBRID, menge, einheit, **angaben)


def test_keine_garantie_fuer_gewichtsartikel():
    with pytest.raises(ValueError):
        saatgutmenge(LINIE, D(1), "Sack", deklaration=GARANTIE)


@pytest.mark.parametrize("zahl", [0, -1, True, 1.5])
def test_kornzahl_muss_positive_ganze_zahl_sein(zahl):
    with pytest.raises(ValueError):
        SaatgutEH(zahl, Kornbezug.PHYSISCH)


def test_eh_gewicht_darf_nicht_am_artikel_stehen():
    falsch = ArtikelEinheiten("kg", gebinde=(Gebinde("EH", D(40)),))
    with pytest.raises(ValueError):
        saatgutmenge(falsch, D(1), "EH")


@pytest.mark.parametrize("bezug", ["unbekannt", "keimfaehig", None])
def test_keine_stillschweigende_annahme_zur_bezugsbasis(bezug):
    with pytest.raises(TypeError, match="Kornbezug"):
        SaatgutEH(900_000, bezug)


@pytest.mark.parametrize(
    "angaben",
    [
        {"keimfaehigkeit_prozent": D(101)},
        {"keimfaehigkeit_prozent": D("NaN")},
        {"tkg_gramm": D(-1)},
        {"tkg_gramm": D("Infinity")},
    ],
)
def test_gewichtsware_verwirft_keine_fehlerhaften_qualitaetsdaten(angaben):
    with pytest.raises(ValueError):
        saatgutmenge(LINIE, D(1), "Sack", **angaben)


def test_gewichtsware_akzeptiert_volle_keimfaehigkeit_ohne_gewichtszuschlag():
    assert saatgutmenge(LINIE, D(1), "Sack", keimfaehigkeit_prozent=D(100)).kg == D(25)
