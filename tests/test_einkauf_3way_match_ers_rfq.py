"""
Tests für Einkauf-Features:
  - RFQ (Request for Quotation)
  - Einkaufs-KPIs
"""
from __future__ import annotations

import pytest
from unittest.mock import MagicMock


# ─────────────────────────────────────────────────────────────────────────────
# Hilfsfunktionen — direkt aus Modul importieren (keine DB nötig)
# ─────────────────────────────────────────────────────────────────────────────

# 3-Wege-Match: der Altweg /einkauf/invoice-verification (Kreditoren-OP ohne Buchung) ist entfernt (26.12.2026);
# der Drei-Wege-Abgleich laeuft ueber /procurement/match - tests/test_drei_wege_abgleich_docflow.py.

# ERS: der Altweg /einkauf/ers (Kreditoren-OP ohne Buchung, Wareneingang aus Alttabellen) ist entfernt
# (26.12.2026). Die Rueckforderung aus dem 3-Wege-Abgleich prueft tests/test_drei_wege_abgleich_docflow.py.

# RFQ-Persistenz: tests/test_rfq_integration.py (echte DB, keine Mocks)

# ─────────────────────────────────────────────────────────────────────────────
# KPIs — Unit Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestEinkaufKpis:
    @staticmethod
    def _leeres_docflow():
        db = MagicMock()
        ergebnis = db.execute.return_value
        ergebnis.one.return_value = (None, None)
        ergebnis.scalar.return_value = None
        ergebnis.fetchmany.return_value = []
        return db

    def test_kpis_returns_required_fields(self):
        """Ohne Bestellungen in DocFlow: alle Pflichtfelder, Kennzahlen leer."""
        from app.api.v1.endpoints.einkauf_kpis import get_kpis

        result = get_kpis(date_from="2026-01-01", date_to="2026-12-31", db=self._leeres_docflow(), tenant_id="tenant-1")
        assert result["on_time_delivery_rate"] is None and result["fill_rate"] is None
        assert result["avg_lead_time_days"] is None and result["price_variance"] is None
        assert result["top_5_suppliers_by_spend"] == [] and result["abc_analysis"] == {}

    def test_kpis_with_no_dates(self):
        """Ohne Datumsangaben gilt der ganze Zeitraum."""
        from app.api.v1.endpoints.einkauf_kpis import get_kpis

        db = self._leeres_docflow()
        get_kpis(date_from=None, date_to=None, db=db, tenant_id="t1")
        params = db.execute.call_args_list[0].args[1]
        assert (params["date_from"], params["date_to"]) == ("1900-01-01", "2999-12-31")

    def test_kpis_verschweigen_keinen_datenbankfehler(self):
        """Bis 16.11.2026 lieferte jeder Fehler still None - so blieben Abfragen auf nie vorhandene Spalten unbemerkt."""
        from app.api.v1.endpoints.einkauf_kpis import get_kpis

        db = MagicMock()
        db.execute.side_effect = RuntimeError("Spalte fehlt")
        with pytest.raises(RuntimeError):
            get_kpis(date_from=None, date_to=None, db=db, tenant_id="t1")
