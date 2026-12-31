"""Mandantenbindung der Dienste Inventar und Finanzen (auth_shared.tenant, RLS seit 31.12.2026).

Geprueft wird das Verhalten der Dienstmodule selbst: der Mandant kommt aus dem geprueften Token
in die Sitzung, ein NATS-Ereignis ohne Mandant oeffnet keine Sitzung, und der Mandant einer
Anfrage bleibt nicht an der wiederverwendeten Sitzung haengen. Die Wirkung in der Datenbank
(RLS, Verbundschluessel) prueft ``tests/test_rls_dienst_tabellen.py``.

Der Inventar-Dienst heisst intern ``app`` wie das Backend; die Fixture ``inventar`` laedt ihn mit
zeitweise getauschtem ``sys.modules`` und stellt das Backend-Paket danach wieder her.
"""

from __future__ import annotations

import functools
import importlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
for _pfad in ("packages/auth-shared/src", "packages/finance-shared/src"):
    if str(ROOT / _pfad) not in sys.path:
        sys.path.insert(0, str(ROOT / _pfad))

from auth_shared.tenant import SITZUNGS_MANDANT  # noqa: E402


def _anfrage(claims=None):
    return SimpleNamespace(state=SimpleNamespace(auth_claims=claims) if claims is not None else SimpleNamespace())


# ── Finanz-Dienst ─────────────────────────────────────────────────────────────


@pytest.mark.unit
def test_finanzdienst_nimmt_den_mandanten_aus_dem_token():
    api = importlib.import_module("services.finance.app.domains.finance.api")
    assert api.get_tenant_id(_anfrage({"tenant_id": "t-a"}), None) == "t-a"
    assert api.get_tenant_id(_anfrage({"tenant_id": "t-a"}), "t-a") == "t-a"
    with pytest.raises(HTTPException) as fehler:
        api.get_tenant_id(_anfrage({"tenant_id": "t-a"}), "t-b")
    assert fehler.value.status_code == 403


@pytest.mark.unit
def test_finanzdienst_bindet_die_sitzung_und_loest_sie_nach_der_anfrage():
    api = importlib.import_module("services.finance.app.domains.finance.api")
    database = importlib.import_module("services.finance.app.core.database")
    anfrage = database.get_db()
    db = next(anfrage)
    service = api.get_finance_service(db=db, tenant_id="t-a")
    assert db.info[SITZUNGS_MANDANT] == "t-a"
    assert service is not None
    anfrage.close()
    # scoped_session: derselbe Thread bekommt dieselbe Sitzung - ohne Mandant der Vorgaenger-Anfrage.
    assert SITZUNGS_MANDANT not in database.SessionLocal().info
    database.SessionLocal.remove()


# ── Inventar-Dienst ───────────────────────────────────────────────────────────


@functools.lru_cache(maxsize=1)
def _lade_inventar() -> SimpleNamespace:
    """Inventar-Module laden und das Backend-Paket ``app`` sofort zurueckstellen.

    Die Module behalten ihre eigenen Referenzen (keines laedt spaeter nach); waehrend der Tests
    ist ``app`` wieder das Backend, das die Fixtures aus ``conftest`` brauchen. Einmal je Prozess: ein zweiter
    Import meldete die Prometheus-Metriken der Endpunkte doppelt an (ValueError im CI-Gesamtlauf).
    """
    backend = {k: sys.modules.pop(k) for k in list(sys.modules) if k == "app" or k.startswith("app.")}
    pfad = str(ROOT / "services" / "inventory")
    sys.path.insert(0, pfad)
    try:
        return SimpleNamespace(**{
            name: importlib.import_module(f"app.{modul}")
            for name, modul in (("tenant", "tenant"), ("session", "db.session"),
                                ("subscribers", "integration.subscribers"),
                                ("service", "services.inventory_service"), ("dependencies", "dependencies"),
                                ("models", "db.models"), ("schemas", "schemas"), ("api", "api.v1.api"))
        })
    finally:
        sys.path.remove(pfad)
        for k in [k for k in sys.modules if k == "app" or k.startswith("app.")]:
            del sys.modules[k]
        sys.modules.update(backend)


@pytest.fixture(scope="module")
def inventar():
    return _lade_inventar()


@pytest.mark.unit
def test_inventardienst_nimmt_den_mandanten_aus_dem_token(inventar):
    assert inventar.dependencies.resolve_tenant_id is inventar.tenant.resolve_tenant_id
    assert inventar.tenant.resolve_tenant_id(_anfrage({"tenant_id": "t-a"}), None) == "t-a"
    with pytest.raises(HTTPException) as fehler:
        inventar.tenant.resolve_tenant_id(_anfrage({"tenant_id": "t-a"}), "t-b")
    assert fehler.value.status_code == 403


@pytest.mark.unit
@pytest.mark.asyncio
async def test_inventarsitzung_traegt_den_mandanten(inventar, monkeypatch):
    modul = inventar.session
    monkeypatch.setattr(modul, "_session_factory", None)
    monkeypatch.setattr(modul, "get_engine", lambda: None)
    fabrik = modul.get_session_factory()
    assert fabrik.kw["sync_session_class"] is modul.MandantenSession
    sitzungen = modul.get_session("t-a")
    sitzung = await sitzungen.__anext__()
    assert sitzung.info[SITZUNGS_MANDANT] == "t-a"
    assert isinstance(sitzung.sync_session, modul.MandantenSession)
    await sitzungen.aclose()


class _Sitzung:
    def __init__(self):
        self.info: dict = {}
        self.added: list = []
        self.committed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def add(self, objekt):
        self.added.append(objekt)

    def begin_nested(self):
        return self

    async def commit(self):
        self.committed = True

    async def flush(self):
        # Was die Datenbank beim INSERT vergibt: Schluessel und Zeitstempel.
        for objekt in self.added:
            for feld, wert in (("id", uuid4()), ("created_at", datetime.now(timezone.utc)),
                               ("updated_at", datetime.now(timezone.utc))):
                if hasattr(type(objekt), feld) and getattr(objekt, feld, None) is None:
                    setattr(objekt, feld, wert)


class _Fabrik:
    def __init__(self):
        self.sitzungen: list[_Sitzung] = []

    def __call__(self):
        sitzung = _Sitzung()
        self.sitzungen.append(sitzung)
        return sitzung


class _Dienst:
    aufrufe: list = []

    def __init__(self, session, *, tenant_id=None, event_bus=None):
        _Dienst.aufrufe.append(("init", tenant_id, session.info.get(SITZUNGS_MANDANT)))

    async def receive_stock(self, receipt):
        _Dienst.aufrufe.append(("receive", receipt.sku))

    async def issue_stock(self, **kw):
        _Dienst.aufrufe.append(("issue", kw["sku"]))


def _abonnenten(inventar, monkeypatch):
    _Dienst.aufrufe = []
    monkeypatch.setattr(inventar.subscribers, "InventoryService", _Dienst)
    fabrik = _Fabrik()
    return inventar.subscribers.InventoryEventSubscribers(bus=None, session_factory=fabrik), fabrik


@pytest.mark.unit
@pytest.mark.asyncio
async def test_ereignis_ohne_mandant_oeffnet_keine_sitzung(inventar, monkeypatch):
    abo, fabrik = _abonnenten(inventar, monkeypatch)
    daten = {"warehouseId": str(uuid4()), "locationId": str(uuid4()), "lines": [{"sku": "A", "quantity": 1}]}
    await abo._handle_purchase_receipt({"data": daten})
    await abo._handle_sales_shipment({"data": daten, "tenant": "  "})
    assert fabrik.sitzungen == [] and _Dienst.aufrufe == []


@pytest.mark.unit
@pytest.mark.asyncio
async def test_wareneingang_aus_ereignis_laeuft_im_mandanten_des_umschlags(inventar, monkeypatch):
    abo, fabrik = _abonnenten(inventar, monkeypatch)
    daten = {"warehouseId": str(uuid4()), "locationId": str(uuid4()), "lines": [{"sku": "A", "quantity": 2}]}
    await abo._handle_purchase_receipt({"data": daten, "tenant": " t-a "})
    assert fabrik.sitzungen[0].info[SITZUNGS_MANDANT] == "t-a"
    assert _Dienst.aufrufe[:2] == [("init", "t-a", "t-a"), ("receive", "A")]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_warenausgang_schreibt_das_epcis_ereignis_im_mandanten(inventar, monkeypatch):
    abo, fabrik = _abonnenten(inventar, monkeypatch)
    daten = {"warehouseId": str(uuid4()), "lines": [{"sku": "B", "quantity": 1}]}
    await abo._handle_sales_shipment({"data": daten, "tenant": "t-b"})
    sitzung = fabrik.sitzungen[0]
    assert _Dienst.aufrufe == [("init", "t-b", "t-b"), ("issue", "B")]
    ereignisse = [o for o in sitzung.added if isinstance(o, inventar.models.EpcisEvent)]
    assert [e.tenant_id for e in ereignisse] == ["t-b"]
    assert sitzung.committed


@pytest.mark.unit
@pytest.mark.asyncio
async def test_inventardienst_uebernimmt_den_mandanten_der_sitzung(inventar):
    sitzung = _Sitzung()
    sitzung.info[SITZUNGS_MANDANT] = "t-a"
    dienst = inventar.service.InventoryService(sitzung)
    assert dienst._tenant_id == "t-a"
    assert inventar.service.InventoryService(sitzung, tenant_id="t-x")._tenant_id == "t-x"
    schemas = inventar.schemas
    await dienst.add_location(uuid4(), schemas.LocationCreate(code="L1", location_type="bin"))
    plaetze = [o for o in sitzung.added if isinstance(o, inventar.models.Location)]
    assert [p.tenant_id for p in plaetze] == ["t-a"]
