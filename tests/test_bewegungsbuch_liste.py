"""LG-02: das Bewegungsbuch zeigt Artikel, Lager, Menge, Richtung, Charge und Beleg und springt in die Bewegung.

Vorher war ``lager/lagerbewegungen-liste`` eine Platzhalterliste (id/name/status/datum) mit einem Zeilenweg ohne Seite.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.api.v1.schemas.inventory import StockMovement
from app.core.screen_definitions import get_screen_definition
from app.domains.inventory.api import stock_movements


def _liste() -> dict:
    return get_screen_definition("lager/lagerbewegungen-liste")["tables"][0]


def test_spalten_stehen_in_der_antwortzeile():
    spalten = {c["key"] for c in _liste()["columns"]}
    assert {"article_number", "article_name", "warehouse_name", "quantity", "richtung", "charge",
            "reference_number"} <= spalten
    assert spalten <= set(StockMovement.model_fields), spalten - set(StockMovement.model_fields)


def test_zeile_oeffnet_die_native_bewegung():
    assert _liste()["rowRouteTemplate"] == "/lager/stock-movement/{id}"
    assert get_screen_definition("lager/stock-movement")["dataSources"][0]["endpoint"].startswith(
        "/api/v1/inventory/stock-movements/")


def test_richtung_kommt_aus_dem_bewegungsregister():
    assert stock_movements._RICHTUNG[stock_movements.direction_of("wareneingang")] == "Zugang"
    assert stock_movements._RICHTUNG[stock_movements.direction_of("ABGANG")] == "Abgang"
    assert stock_movements._RICHTUNG[stock_movements.direction_of("unbekannt")] == "Zaehlwert"


def test_beschriftung_loest_jede_kennung_je_seite_einmal_auf(monkeypatch):
    aufrufe: list[tuple[str, str]] = []

    def aufloesen(_db, _tenant, art, ref):
        aufrufe.append((art, str(ref)))
        return SimpleNamespace(name=f"{art}-{ref}", number=f"N-{ref}")

    monkeypatch.setattr(stock_movements, "resolve_reference", aufloesen)
    monkeypatch.setattr(stock_movements, "_to_schema", lambda row: StockMovement.model_construct(
        id=row.id, article_id=row.article_id, warehouse_id=row.warehouse_id))
    zeilen = [SimpleNamespace(id=str(i), article_id="A1", warehouse_id="L1") for i in range(3)]
    ergebnis = stock_movements._beschriftet(None, "t1", zeilen)
    assert sorted(aufrufe) == [("article", "A1"), ("warehouse", "L1")]
    assert {(e.article_number, e.article_name, e.warehouse_name) for e in ergebnis} == {
        ("N-A1", "article-A1", "warehouse-L1")}
