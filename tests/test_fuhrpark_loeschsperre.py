"""Fahrzeug und Fahrer mit Touren lassen sich nicht loeschen (Abnahme LO-01, 25.12.2026).

``Fahrzeug.tours`` und ``Fahrer.tours`` kaskadieren im ORM (``delete-orphan``): Ein Loeschen nahm die
Tourhistorie ohne Rueckfrage mit. Jetzt sperren die Repositories wie ``WaageRepository.delete`` - der
Endpunkt antwortet 409, die Tour bleibt. Gegen den gemeinsamen Pruefstand, eigene Zeilen werden
zurueckgerollt.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.v1.endpoints import fuhrpark, transporte
from app.core.database import get_db
from app.domains.operations import models
from app.domains.operations.repository import FahrerRepository, FahrzeugRepository
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def pruefstand():
    """Eine Verbindung je Modul in einer offenen Transaktion (wie test_fuhrpark_isolation_effects)."""
    from sqlalchemy.engine import make_url

    import rls_domain_support  # noqa: F401 - setzt den scripts-Pfad
    import rls_inventory

    is_github_job = os.environ.get("GITHUB_ACTIONS") == "true"
    raw = os.environ.get("TEST_DATABASE_URL") or (os.environ.get("DATABASE_URL") if is_github_job else None)
    if not raw:
        pytest.fail("Set TEST_DATABASE_URL to the existing shared probe; no local development fallback")
    url = make_url(raw)
    assert url.database and (
        any(k in url.database for k in ("test", "probe", "pruefstand"))
        or (is_github_job and url.database == "valeo_neuro_erp")
    ), "Use only the shared probe or the database already provided by the GitHub job"
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            rls_inventory._pending_upgrade(connection)
            yield connection
        finally:
            transaction.rollback()
    engine.dispose()


@pytest.fixture
def db(pruefstand):
    savepoint = pruefstand.begin_nested()
    with Session(bind=pruefstand, join_transaction_mode="create_savepoint") as session:
        yield session
    if savepoint.is_active:
        savepoint.rollback()


@pytest.fixture
def mandant():
    return "sperre-" + uuid4().hex[:12]


def _fahrzeug(db: Session, mandant: str) -> models.Fahrzeug:
    return FahrzeugRepository(db).create(
        mandant, {"kennzeichen": "LS-" + uuid4().hex[:6].upper(), "typ": "LKW"}, commit=False
    )


def _fahrer(db: Session, mandant: str) -> models.Fahrer:
    fahrer = models.Fahrer(id="DR-" + uuid4().hex[:8].upper(), tenant_id=mandant, name="Janssen", fuehrerschein="CE")
    db.add(fahrer)
    db.flush()
    return fahrer


def _tour(db: Session, mandant: str, *, fahrzeug_id: str | None = None, fahrer_id: str | None = None) -> str:
    tour = models.FahrzeugTour(
        id="TOUR-" + uuid4().hex[:8].upper(),
        tenant_id=mandant,
        fahrzeug_id=fahrzeug_id,
        fahrer_id=fahrer_id,
        start_zeit=datetime(2026, 12, 25, 7, tzinfo=timezone.utc),
    )
    db.add(tour)
    db.flush()
    return tour.id


def _client(db: Session, mandant: str) -> TestClient:
    app = FastAPI()
    app.include_router(fuhrpark.router, prefix="/api/v1")
    app.include_router(transporte.router, prefix="/api/v1")
    ersetze_nutzer(app, *ALLE_FACHROLLEN)
    ersetze_mandant(app, mandant)
    app.dependency_overrides[get_db] = lambda: db
    from app.auth.tenant import get_verified_tenant_id

    app.dependency_overrides[get_verified_tenant_id] = lambda: mandant
    return TestClient(app)


def test_fahrzeug_mit_tour_ist_gesperrt(db, mandant) -> None:
    fahrzeug = _fahrzeug(db, mandant)
    tour_id = _tour(db, mandant, fahrzeug_id=fahrzeug.id)
    with pytest.raises(ValueError, match="Touren"):
        FahrzeugRepository(db).delete(mandant, fahrzeug.id, commit=False)
    assert db.get(models.FahrzeugTour, tour_id) is not None


def test_fahrzeug_ohne_bezug_wird_geloescht(db, mandant) -> None:
    fahrzeug = _fahrzeug(db, mandant)
    assert FahrzeugRepository(db).delete(mandant, fahrzeug.id, commit=False) is True
    assert FahrzeugRepository(db).get_by_id(mandant, fahrzeug.id) is None


def test_fremde_tour_sperrt_nicht(db, mandant) -> None:
    """Die Pruefung zaehlt nur Touren des eigenen Mandanten."""
    fahrzeug = _fahrzeug(db, mandant)
    _tour(db, mandant + "-fremd", fahrzeug_id=None)
    assert FahrzeugRepository(db).delete(mandant, fahrzeug.id, commit=False) is True


def test_fahrer_mit_tour_ist_gesperrt(db, mandant) -> None:
    fahrer = _fahrer(db, mandant)
    tour_id = _tour(db, mandant, fahrer_id=fahrer.id)
    with pytest.raises(ValueError, match="Touren"):
        FahrerRepository(db, mandant).delete(fahrer.id)
    assert db.get(models.FahrzeugTour, tour_id) is not None


def test_endpunkte_antworten_409(db, mandant) -> None:
    fahrzeug = _fahrzeug(db, mandant)
    fahrer = _fahrer(db, mandant)
    _tour(db, mandant, fahrzeug_id=fahrzeug.id, fahrer_id=fahrer.id)
    client = _client(db, mandant)
    antwort = client.delete(f"/api/v1/fuhrpark/fahrzeuge/{fahrzeug.id}")
    assert antwort.status_code == 409, antwort.text
    assert "Touren" in antwort.json()["detail"]
    antwort = client.delete(f"/api/v1/transporte/fahrer/{fahrer.id}")
    assert antwort.status_code == 409, antwort.text
