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
