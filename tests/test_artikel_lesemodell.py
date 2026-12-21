"""Lesemodell der Artikel: ein unvollstaendiger Artikel darf die Artikelliste nicht scheitern lassen (Abnahme ST-04)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.api.v1.schemas.inventory import Article, ArticleCreate

BASIS = {"id": "a", "tenant_id": "t", "article_number": "WW-1", "name": "Winterweizen",
         "created_at": datetime(2026, 12, 21), "updated_at": datetime(2026, 12, 21)}


@pytest.mark.unit
def test_variante_ohne_preis_kategorie_und_einheit_ist_lesbar():
    artikel = Article.model_validate({**BASIS, "name": "x" * 200, "unit": None, "category": None, "sales_price": None})
    assert (artikel.unit, artikel.category, artikel.sales_price) == (None, None, None)


@pytest.mark.unit
@pytest.mark.parametrize("als_objekt", [False, True])
def test_altbestand_mit_leeren_feldern_und_negativem_bestand_ist_lesbar(als_objekt):
    """81 von 132 Artikeln der gewachsenen Datenbank liessen die Liste scheitern (21.12.2026)."""
    from types import SimpleNamespace

    zeile = {**BASIS, "lager_zentral": None, "skontofaehig": None, "currency": None, "reserved_stock": None,
             "current_stock": Decimal("-12.5"), "is_active": None}
    artikel = Article.model_validate(SimpleNamespace(**zeile) if als_objekt else zeile)
    assert (artikel.lager_zentral, artikel.skontofaehig, artikel.currency) == (False, True, "EUR")
    assert (artikel.reserved_stock, artikel.current_stock, artikel.is_active) == (0, Decimal("-12.5"), False)


@pytest.mark.unit
def test_artikelroute_zeigt_negativen_bestand_statt_null():
    """Die Route schnitt ein Minus auf 0 ab und verdeckte fehlende Wareneingaenge (40 Artikel am 21.12.2026)."""
    from app.infrastructure.models import Article as ArticleModel
    from app.services.articles_service import to_article_schema

    zeile = ArticleModel(**BASIS, current_stock=Decimal("-3"), available_stock=Decimal("-3"))
    artikel = to_article_schema(zeile)
    assert (artikel.current_stock, artikel.available_stock, artikel.reserved_stock) == (-3, -3, 0)


@pytest.mark.unit
def test_anlage_verlangt_die_angaben_weiter():
    with pytest.raises(ValidationError) as fehler:
        ArticleCreate.model_validate({"article_number": "WW-1", "name": "Winterweizen"})
    assert {f["loc"][0] for f in fehler.value.errors()} == {"unit", "category", "sales_price"}
    assert ArticleCreate(article_number="WW-1", name="W", unit="dt", category="getreide",
                         sales_price=Decimal("1")).sales_price == 1


@pytest.mark.unit
def test_maskenfelder_kennen_keinen_typ_checkbox():
    """Der Feldtyp heisst ``boolean``; ``checkbox`` zeichnet die Oberflaeche als Textfeld (Abnahme ST-05)."""
    from pathlib import Path

    quellen = Path(__file__).resolve().parents[1].joinpath("app", "core").glob("screen_definitions*.py")
    assert [q.name for q in quellen if '"type": "checkbox"' in q.read_text(encoding="utf-8")] == []
