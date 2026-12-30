from io import BytesIO

import pdfplumber

from app.services.logistics_fahrzeugakte_pdf import fahrzeugakte_pdf


def test_fahrzeugakte_enforces_field_allowlist():
    stammdaten = {
        "kennzeichen": "TEST-01",
        "marke": "Muster",
        "kilometerstand": 0,
        "fahrer_name": "VERTRAULICH",
        "tenant_id": "INTERN",
    }
    pdf = fahrzeugakte_pdf(stammdaten)

    assert pdf == fahrzeugakte_pdf(stammdaten)
    with pdfplumber.open(BytesIO(pdf)) as reader:
        assert len(reader.pages) == 1
        text = reader.pages[0].extract_text()
    assert "TEST-01" in text
    assert "Muster" in text
    assert "Kilometerstand 0" in " ".join(text.split())
    assert "VERTRAULICH" not in text
    assert "INTERN" not in text


def test_fahrzeugakte_download_and_tenant_lookup(monkeypatch):
    import asyncio

    import pytest
    from fastapi import HTTPException

    from app.api.v1.endpoints.fuhrpark import FahrzeugRepository, print_fahrzeugakte
    from app.domains.operations.models import Fahrzeug

    def lookup(self, tenant_id, fahrzeug_id):
        assert fahrzeug_id == "F-1"
        if tenant_id == "tenant-a":
            return Fahrzeug(id="F-1", tenant_id=tenant_id, kennzeichen="TEST-42")
        return None

    monkeypatch.setattr(FahrzeugRepository, "get_by_id", lookup)
    response = asyncio.run(print_fahrzeugakte("F-1", None, "tenant-a"))
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == 'attachment; filename="Fahrzeugakte.pdf"'
    assert response.headers["cache-control"] == "no-store"
    with pdfplumber.open(BytesIO(response.body)) as reader:
        text = reader.pages[0].extract_text()
    assert "TEST-42" in text
    assert "tenant-a" not in text

    with pytest.raises(HTTPException) as error:
        asyncio.run(print_fahrzeugakte("F-1", None, "tenant-b"))
    assert error.value.status_code == 404


def test_fahrzeugakte_openapi_binary_only():
    from fastapi import FastAPI

    from app.api.v1.endpoints.fuhrpark import router

    app = FastAPI()
    app.include_router(router)
    paths = app.openapi()["paths"]
    route = paths[f"{router.prefix}/fahrzeuge/{{fahrzeug_id}}/drucken"]
    assert route["post"]["responses"]["200"]["content"] == {
        "application/pdf": {"schema": {"type": "string", "format": "binary"}}
    }


def test_fahrzeugakte_repository_filters_by_tenant_and_vehicle(monkeypatch):
    from sqlalchemy import and_
    from sqlalchemy.orm import Query, Session

    from app.domains.operations.models import Fahrzeug
    from app.domains.operations.repository import FahrzeugRepository

    # Inspect the real SQLAlchemy query before it reaches a database.
    vehicle = Fahrzeug(id="F-1", tenant_id="tenant-a", kennzeichen="TEST-42")

    def inspect_query(query):
        expected = and_(Fahrzeug.tenant_id == "tenant-a", Fahrzeug.id == "F-1")
        assert query.whereclause.compare(expected)
        return vehicle

    monkeypatch.setattr(Query, "first", inspect_query)
    with Session() as session:
        assert FahrzeugRepository(session).get_by_id("tenant-a", "F-1") is vehicle


def test_fahrzeugakte_wraps_wide_model_values_inside_print_area():
    model = "W" * 50
    pdf = fahrzeugakte_pdf({"modell": model, "baujahr": 2026})
    with pdfplumber.open(BytesIO(pdf)) as reader:
        page = reader.pages[0]
        assert max(char["x1"] for char in page.chars) <= page.width - 48
        assert model in "".join(page.extract_text().split())
        rows = [char for char in page.chars if char["text"] == "W"]
        year = next(char for char in page.chars if char["text"] == "2")
        assert max(char["bottom"] for char in rows) < year["top"]
