from app.services.procurement_match_service import rueckforderung_berechnen


def test_gemischte_mengeneinheiten_erfordern_manuelle_pruefung():
    def zeile(position, menge, einheit, rechnung):
        return {
            "bestellposition": position, "rechnungsposition": 1,
            "rechnung_id": rechnung, "rechnung": rechnung, "rechnungsposition_id": rechnung,
            "rechnungsmenge": menge, "rechnungseinheit": einheit, "bestelleinheit": "t",
            "rechnungspreis": 100, "bestellpreis": 100,
        }

    eingang = [{"pos_nr": 1, "geliefert": 2}, {"pos_nr": 2, "geliefert": 1}]
    gemischt = [zeile(1, 5, "dt", "R1"), zeile(1, 1, "t", "R2")]
    for rechnungen in (gemischt, list(reversed(gemischt))):
        result = rueckforderung_berechnen(eingang, [*rechnungen, zeile(2, 2, "t", "R3")])
        assert [p["bestellposition"] for p in result["positionen"]] == [2]
        assert result["betrag_netto"] == 100
        assert any("Bestellposition 1" in h for h in result["hinweise"])
