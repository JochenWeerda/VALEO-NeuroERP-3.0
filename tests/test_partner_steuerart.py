"""Steuerart des Geschaeftspartners als Auswahl mit Pflegeweg (Nutzervorgabe 03.12.2026)."""
from __future__ import annotations

import asyncio
import os
import uuid

import pytest


def test_steuerarten_und_pruefung():
    from pydantic import ValidationError

    from app.api.v1.endpoints.stammdaten_bearbeiten import _Steuerangaben
    from app.core.steuerarten import STEUERARTEN, steuerart

    assert [k for k, _l in STEUERARTEN] == ["inland", "eu_unternehmer",
                                           "eu_privat", "drittland"]  # § 13b ist keine Partnerart
    assert steuerart(None) == steuerart("standard") == "inland" and steuerart("drittland") == "drittland"
    assert _Steuerangaben(tax_type="eu_unternehmer", vat_id="nl 1234 56789 b01").vat_id == "NL123456789B01"
    assert _Steuerangaben(tax_type="drittland").tax_type == "drittland"
    for falsch in ({"tax_type": "eu_unternehmer"}, {"tax_type": "frei"}, {"vat_id": "123"},
                   {"tax_type": "landwirt_pauschal"},  # Steuerstatus steht jetzt in der Statushistorie
                   {"tax_type": "reverse_charge", "vat_id": "NL123456789B01"}):
        with pytest.raises(ValidationError):
            _Steuerangaben(**falsch)


def test_kundenakte_fuehrt_die_aktion_steuerangaben():
    from app.core.screen_definitions import get_screen_definition

    definition = get_screen_definition("crm/customer-360")
    aktion = next(a for a in definition["actions"] if a["key"] == "steuern")
    assert aktion["commandEndpoint"] == "/api/v1/crm/customers/{entity_id}/actions/steuern"
    assert [f["key"] for f in aktion["inputFields"]] == ["steuerart", "ust_id", "steuernummer"]
    assert aktion["inputFields"][0]["options"][1] == {"value": "eu_unternehmer",
                                                      "label": "EU-Unternehmer mit USt-IdNr. (innergemeinschaftlich)"}


@pytest.fixture()
def sitzung():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            s = Session(bind=conn, join_transaction_mode="create_savepoint")
            t = "00000000-0000-0000-0000-000000000001"
            bp, kd = f"bp-{uuid.uuid4().hex[:8]}", f"kd-{uuid.uuid4().hex[:8]}"
            s.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                           "status, tax_type, created_at, updated_at) VALUES (:bp, :t, :bp, 'Hof', 'active', "
                           "'standard', now(), now())"), {"bp": bp, "t": t})
            s.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, "
                           "business_partner_id, is_active, created_at, updated_at) VALUES (:kd, :t, :kd, 'Hof', :bp, "
                           "true, now(), now())"), {"kd": kd, "bp": bp, "t": t})
            s.commit()
            yield s, t, kd, bp
        finally:
            tx.rollback()


def test_steuerangaben_werden_am_geschaeftspartner_gespeichert(sitzung, monkeypatch):
    from sqlalchemy import text

    from app.api.v1.endpoints.stammdaten_bearbeiten import kunde_steuern
    from app.finance.steuerfindung import ust_id_pruefung

    db, t, kd, bp = sitzung
    geprueft = []

    async def pruefen(session, tid, nummer, partner_id=None, **_):
        geprueft.append((nummer, partner_id))

    monkeypatch.setattr(ust_id_pruefung, "pruefen", pruefen)  # kein Netz im Test
    ergebnis = asyncio.run(kunde_steuern(kd, body={"_mode": "execute", "_idempotencyKey": f"st-{uuid.uuid4().hex}",
                                                   "steuerart": "eu_unternehmer", "ust_id": "NL123456789B01"},
                                         db=db, tenant_id=t))
    assert ergebnis.success, ergebnis
    zeile = db.execute(text("SELECT tax_type, vat_id FROM domain_crm.business_partners WHERE partner_id = :bp"),
                       {"bp": bp}).one()
    assert tuple(zeile) == ("eu_unternehmer", "NL123456789B01")
    assert geprueft == [("NL123456789B01", bp)]  # geaenderte EU-Nummer wird ueber VIES geprueft
    abgelehnt = asyncio.run(kunde_steuern(kd, body={"_mode": "execute", "_idempotencyKey": f"st-{uuid.uuid4().hex}",
                                                    "steuerart": "eu_unternehmer", "ust_id": ""}, db=db, tenant_id=t))
    assert not abgelehnt.success
