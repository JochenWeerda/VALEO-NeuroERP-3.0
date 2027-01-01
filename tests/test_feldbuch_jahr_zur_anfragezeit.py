"""Feldbuch-Berichte ohne ``jahr`` nehmen das laufende Geschaeftsjahr zur Anfragezeit.

Bis 01.01.2027 stand ``Query(default=datetime.now().year)`` in der Signatur: ausgewertet beim Serverstart, ein 2026
gestartetes Backend rechnete im Januar weiter fuer 2026. Hier steht der Geschaeftstag auf einem anderen Jahr als die
Uhr beim Import - die Antwort muss ihm folgen.
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

import pytest

from app.api.v1.endpoints import agrar_feldbuch as fb

pytestmark = pytest.mark.unit

JAHR = 2031


def _db() -> MagicMock:
    db = MagicMock()
    query = db.query.return_value
    for name in ("filter", "options", "order_by", "offset", "limit", "join", "outerjoin", "group_by"):
        getattr(query, name).return_value = query
    query.all.return_value = []
    query.count.return_value = 0
    query.first.return_value = None
    query.with_entities.return_value.one.return_value = (0, 0, 0, 0)
    return db


@pytest.fixture(autouse=True)
def _geschaeftsjahr(monkeypatch):
    monkeypatch.setattr(fb, "business_today", lambda: date(JAHR, 5, 1))


@pytest.mark.asyncio
async def test_duengebilanz():
    antwort = await fb.get_duengebilanz(customer_id=None, schlag_id=None, jahr=None, db=_db(), tenant_id="t1")
    assert antwort["jahr"] == JAHR


@pytest.mark.asyncio
async def test_duengemittelmengen():
    antwort = await fb.get_duengemittelmengen(jahr=None, customer_id=None, schlag_id=None, q=None, page=1,
                                              page_size=50, db=_db(), tenant_id="t1")
    assert antwort["jahr"] == JAHR


@pytest.mark.asyncio
async def test_cross_compliance():
    antwort = await fb.get_cross_compliance_report(customer_id=None, jahr=None, db=_db(), tenant_id="t1")
    assert antwort["jahr"] == JAHR


@pytest.mark.asyncio
async def test_qs_und_lea_export():
    assert (await fb.qs_export(jahr=None, format="json", db=_db(), tenant_id="t1"))["jahr"] == JAHR
    assert (await fb.lea_export(jahr=None, db=_db(), tenant_id="t1"))["jahr"] == JAHR


@pytest.mark.asyncio
async def test_ausdrueckliches_jahr_bleibt():
    assert (await fb.lea_export(jahr=2024, db=_db(), tenant_id="t1"))["jahr"] == 2024
