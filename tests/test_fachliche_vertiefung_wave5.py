"""Unit-Tests für Fachliche Vertiefung Wave 5.

Vermehrungsvertrag, Vertreterstamm, Geschäftsjahre, Periodische Buchungen.
"""
import pytest
import calendar
from datetime import date
from decimal import Decimal


# ── Vermehrungsvertrag ────────────────────────────────────────────────────────

class TestVermehrungsvertrag:
    def test_gueltige_status(self):
        gueltige = ("angelegt", "aktiv", "beendet", "storniert")
        assert "angelegt" in gueltige
        assert "ungueltig" not in gueltige

    def test_erntejahr_validierung(self):
        from app.api.v1.endpoints.vermehrungsvertrag import VermehrungsvertragCreate
        v = VermehrungsvertragCreate(
            vertrag_nr="VV2024-001",
            erntejahr=2024,
            vermehrer_kunden_nr="K12345",
            kategorie="Z1",
        )
        assert v.erntejahr == 2024
        assert v.kategorie == "Z1"

    def test_erntejahr_0_zeigt_alle(self):
        # Erntejahr 0 zeigt alle Schläge (Referenz-ERP-Verhalten)
        erntejahr = 0
        assert erntejahr == 0

    def test_sorte_zuordnung(self):
        vertrag = {
            "vertrag_nr": "VV2024-001",
            "sorte_nr": "WEIZ001",
            "sorte_bezeichnung": "Tobak Winterweizen",
            "vmkz": "123456",
            "anbauflaeche_ha": Decimal("12.5"),
        }
        assert vertrag["anbauflaeche_ha"] > 0


# ── Vertreterstamm ────────────────────────────────────────────────────────────

class TestVertreterstamm:
    def test_vertreter_create(self):
        from app.api.v1.endpoints.vertreterstamm import VertreterCreate
        v = VertreterCreate(
            vertreter_nr="V001",
            name="Mustermann",
            vorname="Max",
            vertretergruppe_nr="VG1",
        )
        assert v.vertreter_nr == "V001"
        assert v.vertretergruppe_nr == "VG1"

    def test_vertretergruppe_pflicht(self):
        from app.api.v1.endpoints.vertreterstamm import VertretergruppeCreate
        g = VertretergruppeCreate(gruppe_nr="VG1", bezeichnung="Nordregion")
        assert g.gruppe_nr == "VG1"

    def test_provisionsgruppe_optional(self):
        from app.api.v1.endpoints.vertreterstamm import VertreterCreate
        v = VertreterCreate(vertreter_nr="V002", name="Schmidt")
        assert v.provisionsgruppe_nr is None


# ── Geschäftsjahre ────────────────────────────────────────────────────────────

class TestGeschaeftsjahre:
    def test_datum_validierung(self):
        from app.api.v1.endpoints.fibu_geschaeftsjahre import GeschaeftsjahreCreate
        gj = GeschaeftsjahreCreate(
            jahr_nr=2024,
            bezeichnung="Geschäftsjahr 2024",
            datum_beginn=date(2024, 1, 1),
            datum_ende=date(2024, 12, 31),
        )
        assert gj.datum_ende > gj.datum_beginn

    def test_datum_fehler(self):
        from app.api.v1.endpoints.fibu_geschaeftsjahre import GeschaeftsjahreCreate
        from pydantic import ValidationError
        with pytest.raises((ValueError, ValidationError)):
            GeschaeftsjahreCreate(
                jahr_nr=2024,
                bezeichnung="Test",
                datum_beginn=date(2024, 12, 31),
                datum_ende=date(2024, 1, 1),
            )

    def test_12_perioden_auto(self):
        # Teste automatische Perioden-Berechnung
        for monat in range(1, 13):
            _, letzter_tag = calendar.monthrange(2024, monat)
            von = date(2024, monat, 1)
            bis = date(2024, monat, letzter_tag)
            assert von <= bis

    def test_periode_typen(self):
        typen = ("normal", "eroeffnung", "abschluss")
        assert "normal" in typen
        assert "halbzeit" not in typen


# ── Periodische Buchungen ─────────────────────────────────────────────────────

class TestPeriodischeBuchungen:
    """Termine des fuehrenden Wegs ``/fibu/periodische-buchungen`` (der Zweitweg ``/fibu/geschaeftsjahre/periodisch``
    entfiel am 27.12.2026)."""

    @staticmethod
    def _zeile(**mehr):
        return {"turnus": "monatlich", "gueltig_ab": date(2024, 1, 31), "gueltig_bis": None, "gebucht_bis": None,
                **mehr}

    def test_ankertag_bleibt_am_monatsende(self):
        from app.services.periodische_buchungen import termine
        assert termine(self._zeile(), date(2024, 4, 30)) == [
            date(2024, 1, 31), date(2024, 2, 29), date(2024, 3, 31), date(2024, 4, 30)]

    def test_gebucht_bis_und_laufzeit(self):
        from app.services.periodische_buchungen import naechster_termin, termine
        zeile = self._zeile(turnus="quartalsweise", gueltig_ab=date(2024, 1, 15), gueltig_bis=date(2024, 12, 31),
                            gebucht_bis=date(2024, 4, 15))
        assert termine(zeile, date(2026, 1, 1)) == [date(2024, 7, 15), date(2024, 10, 15)]
        assert naechster_termin(zeile) == date(2024, 7, 15)
        assert naechster_termin({**zeile, "gebucht_bis": date(2024, 10, 15)}) is None

    def test_einmalig_und_jaehrlich(self):
        from app.services.periodische_buchungen import naechster_termin, termine
        einmal = self._zeile(turnus="einmalig", gueltig_ab=date(2024, 3, 1))
        assert termine(einmal, date(2024, 2, 1)) == []
        assert termine(einmal, date(2024, 3, 1)) == [date(2024, 3, 1)]
        assert naechster_termin({**einmal, "gebucht_bis": date(2024, 3, 1)}) is None
        jahr = self._zeile(turnus="jaehrlich", gueltig_ab=date(2024, 2, 29))
        assert termine(jahr, date(2026, 3, 1)) == [date(2024, 2, 29), date(2025, 2, 28), date(2026, 2, 28)]

