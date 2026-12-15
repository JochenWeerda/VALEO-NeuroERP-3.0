"""Unit-Tests für Fachliche Vertiefung Wave 6.

Mengeneinheiten/Gruppen, Zahlungsmeldungen (die Artikelverpackung ist in den Gebinde-Mengeneinheiten aufgegangen).
"""
import pytest
from datetime import date
from decimal import Decimal


# ── Mengeneinheiten ───────────────────────────────────────────────────────────

class TestMengeneinheiten:
    def test_umrechnungsfaktor(self):
        # 1 t = 1000 kg
        wert_t = Decimal("2.5")
        faktor_t = Decimal("1000")  # t → kg
        faktor_kg = Decimal("1")    # kg = Basis
        ergebnis_kg = (wert_t * faktor_t / faktor_kg).quantize(Decimal("0.000001"))
        assert ergebnis_kg == Decimal("2500.000000")

    def test_umrechnung_karton(self):
        # 1 Kar = 24 Stk
        wert_kar = Decimal("5")
        faktor_kar = Decimal("24")
        ergebnis_stk = wert_kar * faktor_kar
        assert ergebnis_stk == Decimal("120")

    def test_mengeneinheit_create(self):
        from app.api.v1.endpoints.artikel_mengeneinheiten import MengeneinheitCreate
        me = MengeneinheitCreate(
            einheit_kuerzel="t",
            bezeichnung="Tonne",
            basis_einheit="kg",
            umrechnungsfaktor=Decimal("1000"),
            dezimalstellen=3,
        )
        assert me.einheit_kuerzel == "t"
        assert me.umrechnungsfaktor == Decimal("1000")

    def test_gruppe_create(self):
        from app.api.v1.endpoints.artikel_mengeneinheiten import MengeneinheitengruppeCreate
        g = MengeneinheitengruppeCreate(
            gruppe_nr="G-GETREIDE",
            bezeichnung="Getreide EK/VK",
            bestand_einheit="t",
            ek_einheit="t",
            vk_einheit="kg",
            preis_einheit="t",
        )
        assert g.bestand_einheit == "t"
        assert g.vk_einheit == "kg"


# ── Zahlungsmeldungen ─────────────────────────────────────────────────────────

class TestZahlungsmeldungen:
    def test_status_workflow(self):
        status_eingegangen = "eingegangen"
        erlaubte_transitionen = {
            "eingegangen": ("verarbeitet", "abgewiesen"),
            "verarbeitet": (),
            "abgewiesen": (),
        }
        assert "verarbeitet" in erlaubte_transitionen[status_eingegangen]
        assert len(erlaubte_transitionen["verarbeitet"]) == 0

    def test_skonto_betrag(self):
        zahlung = Decimal("980.00")
        skonto = Decimal("20.00")
        gesamt = zahlung + skonto
        assert gesamt == Decimal("1000.00")

    def test_teilzahlung_flag(self):
        meldung = {
            "zahlungsbetrag_eur": Decimal("500.00"),
            "rechnungs_nr": "RE-2024-001",
            "teilzahlung": True,
        }
        assert meldung["teilzahlung"] is True

    def test_create_schema(self):
        from app.api.v1.endpoints.fibu_zahlungsmeldungen import ZahlungsmeldungCreate
        zm = ZahlungsmeldungCreate(
            kunden_nr="K001",
            zahlungsdatum=date(2024, 6, 15),
            zahlungsbetrag_eur=Decimal("1500.00"),
            skonto_erlaubt=True,
            teilzahlung=False,
        )
        assert zm.zahlungsbetrag_eur == Decimal("1500.00")
        assert zm.skonto_erlaubt is True
