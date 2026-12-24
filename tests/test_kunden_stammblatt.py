"""Kundenakte drucken: Kundenstammblatt als PDF (M4 CRM-Paritaet, 24.12.2026)."""
import base64
import zlib
import re
from datetime import date

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.api.v1.endpoints import customer_master_profile as api
from app.auth.deps import get_current_user
from app.core.screen_definitions import build_crm_customer_360_screen_definition
from app.services import kunden_stammblatt as blatt

PROFIL = {"id": "synthetic-customer", "customer_number": "K-4711", "company_name": "Musterhof eG",
          "address": "Feldweg 1", "postal_code": "26789", "city": "Musterdorf", "phone": "0491 000000",
          "ust_id": "DE000000000", "payment_terms": "14 Tage 2 %", "credit_limit": 5000,
          "iban": "DE02120300000000202051", "bic": "BYLADEM1001", "kontoinhaber": "Musterhof eG"}
KONTAKTE = [{"id": "a1", "firstName": "Erika", "name": "Muster", "position": "Einkauf", "phone1": "0491 1",
             "email": "einkauf@example.invalid"}]


def _seitentext(pdf: bytes) -> str:
    """Texte aller Inhaltsstroeme, ohne PDF-Bibliothek (reportlab kodiert ASCII85 + Flate)."""
    teile = []
    for strom in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.S):
        roh = strom.strip()
        if roh.endswith(b"~>"):  # reportlab: /ASCII85Decode vor /FlateDecode
            roh = base64.a85decode(roh.removeprefix(b"<~").removesuffix(b"~>"))
        try:
            teile.append(zlib.decompress(roh).decode("latin-1"))
        except zlib.error:
            teile.append(roh.decode("latin-1"))
    return "".join(teile)


def test_blatt_zeigt_akte_und_ansprechpartner_aber_keine_bankverbindung():
    text = _seitentext(blatt.stammblatt_pdf(PROFIL, KONTAKTE, date(2026, 12, 24)))
    for erwartet in ("Musterhof eG", "K-4711", "Feldweg 1", "DE000000000", "14 Tage 2 %", "Erika Muster", "Einkauf",
                     "Stand 24.12.2026"):
        assert erwartet in text, erwartet
    for verboten in ("DE02120300000000202051", "BYLADEM1001", "IBAN", "BIC"):
        assert verboten not in text, verboten


def test_leere_felder_und_abschnitte_fallen_weg():
    abschnitte = dict(blatt.zeilen({"customer_number": "K-1", "company_name": "X", "city": ""}))
    assert list(abschnitte) == ["Kunde"]
    assert abschnitte["Kunde"] == [("Kunden-Nr.", "K-1"), ("Firma", "X")]


def test_gleiche_daten_ergeben_dasselbe_pdf_und_einen_sicheren_dateinamen():
    erster = blatt.stammblatt_pdf(PROFIL, KONTAKTE, date(2026, 12, 24))
    zweiter = blatt.stammblatt_pdf(dict(PROFIL), list(KONTAKTE), date(2026, 12, 24))
    assert erster.startswith(b"%PDF") and erster == zweiter
    assert blatt.dateiname({"customer_number": "K/47 11"}) == "Kundenstammblatt_K_47_11.pdf"
    assert blatt.dateiname({}) == "Kundenstammblatt_kunde.pdf"


def test_akte_bietet_drucken_als_lesedownload_ohne_kommando():
    aktion = next(a for a in build_crm_customer_360_screen_definition()["actions"] if a["key"] == "drucken")
    assert (aktion["localEffect"], aktion["dangerLevel"], aktion["permission"]) == ("download", "safe", "crm.read")
    assert aktion["download"] == {"endpoint": "/api/v1/crm/customers/{entity_id}/stammblatt", "contentField": "pdf",
                                  "filenameField": "dateiname", "mediaType": "application/pdf",
                                  "contentEncoding": "base64"}
    assert "commandEndpoint" not in aktion


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(api.router)
    state = {"roles": ["CRM_LESEN"], "sub": "synthetic-verified-actor"}

    def user(request: Request):
        request.state.token_claims = dict(state)
        return dict(state)

    app.dependency_overrides[get_current_user] = user
    app.dependency_overrides[api.get_tenant_id] = lambda: "synthetic-tenant"
    app.dependency_overrides[api.get_db] = lambda: object()
    gelesen = []
    monkeypatch.setattr(api, "read_profile", lambda db, tenant, cid: gelesen.append((tenant, cid)) or dict(PROFIL))
    import app.api.v1.endpoints.crm_360_sql as sql
    import app.api.v1.endpoints.crm_360_reads as reads
    monkeypatch.setattr(sql, "_kunde_finden", lambda db, cid, tenant: {"id": cid, "kunden_nr": "K-4711"})
    monkeypatch.setattr(reads, "_fetch_customer_tab_items", lambda db, **kw: ("contacts", list(KONTAKTE)))
    return TestClient(app), state, gelesen


def test_endpunkt_liefert_pdf_fuer_den_mandanten_des_aufrufs(client):
    http, _, gelesen = client
    antwort = http.get("/crm/customers/synthetic-customer/stammblatt")
    assert antwort.status_code == 200, antwort.text
    daten = antwort.json()
    assert daten["dateiname"] == "Kundenstammblatt_K-4711.pdf"
    assert base64.b64decode(daten["pdf"]).startswith(b"%PDF")
    assert gelesen == [("synthetic-tenant", "synthetic-customer")]


@pytest.mark.parametrize("roles", [[], ["portal_customer"]])
def test_endpunkt_verlangt_ein_leserecht_der_akte(client, roles):
    http, state, gelesen = client
    state["roles"] = roles
    assert http.get("/crm/customers/synthetic-customer/stammblatt").status_code == 403
    assert not gelesen
