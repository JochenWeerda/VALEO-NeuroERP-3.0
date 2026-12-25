"""LO-09: Frachttabellen, Staffel und Zuordnung gegen die echte DB.

Bis 25.12.2026: Die Zeilenaktion Loeschen schickte die Zeilen-ID und ``DELETE /{tabelle_nr}`` verglich sie mit der
Nummer (204 ohne Wirkung); eine Zuordnung durfte auf jede Nummer zeigen; der Lookup fand Staffeln geloeschter Tabellen
und rechnete in Fliesskomma. Jetzt: Nummer oder ID, aktive Tabelle des Mandanten, Betrag auf Cent.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.core.database import SessionLocal

pytestmark = pytest.mark.integration


@pytest.fixture
def mandant():
    t, fremd = (f"ft-{uuid.uuid4().hex[:6]}" for _ in range(2))
    yield {"t": t, "fremd": fremd}
    with SessionLocal() as db:
        for tabelle in ("logistik_frachttabellen_zuordnung", "logistik_frachttabellen_positionen",
                        "logistik_frachttabellen"):
            db.execute(text(f"DELETE FROM domain_shared.{tabelle} WHERE tenant_id IN (:a, :b)"),  # nosec B608
                       {"a": t, "b": fremd})
        db.commit()


def _tabelle(db, tenant: str, nummer: str = "FT1") -> str:
    db.execute(text("INSERT INTO domain_shared.logistik_frachttabellen (id, tenant_id, tabelle_nr, bezeichnung, "
                    "einheit, waehrung, aktiv) VALUES (:id, :t, :nr, 'Getreide Nah', 't', 'EUR', true)"),
               {"id": (tid := str(uuid.uuid4())), "t": tenant, "nr": nummer})
    db.commit()
    return tid


def test_staffel_zuordnung_und_lookup_ueber_die_zeilen_id(mandant):
    from app.api.v1.endpoints import logistik_frachttabellen as ft

    t = mandant["t"]
    with SessionLocal() as db:
        zeilen_id = _tabelle(db, t)
        for ab, satz, mind in (("0", "8.40", "50"), ("10", "7.155", None)):  # Zeilenaktion: ID statt Nummer
            ft.create_position(zeilen_id, ft.FrachttabellePositionCreate(
                ab_menge=D(ab), frachtsatz_eur=D(satz), mindestfracht_eur=D(mind) if mind else None), db=db,
                tenant_id=t)
        assert [p.ab_menge for p in ft.list_positionen(zeilen_id, db=db, tenant_id=t)] == [D("0"), D("10")]
        zuordnung = ft.create_zuordnung(ft.FrachttabelleZuordnungCreate(
            frachtklasse="A", frachtgruppe="GETREIDE", tabelle_nr=zeilen_id), db=db, tenant_id=t)
        assert zuordnung.tabelle_nr == "FT1"  # gespeichert wird die Nummer

        klein = ft.lookup_frachttabelle("A", "GETREIDE", versandart=None, menge=D("3"), stichtag=date(2026, 12, 25), db=db,
                                        tenant_id=t)
        gross = ft.lookup_frachttabelle("A", "GETREIDE", versandart=None, menge=D("12.5"), stichtag=date(2026, 12, 25), db=db,
                                        tenant_id=t)
        assert klein["frachtkosten_gesamt_eur"] == 50.0  # 3 x 8,40 = 25,20 -> Mindestfracht
        assert gross["frachtkosten_gesamt_eur"] == 89.44  # 12,5 x 7,155 = 89,4375 -> Cent

        ft.delete_frachttabelle(zeilen_id, db=db, tenant_id=t)  # Loeschen ueber die Zeilen-ID wirkt
        aktiv = db.execute(text("SELECT aktiv FROM domain_shared.logistik_frachttabellen WHERE id = :id"),
                           {"id": zeilen_id}).scalar()
        assert aktiv is False
        nachher = ft.lookup_frachttabelle("A", "GETREIDE", versandart=None, menge=D("3"), stichtag=date(2026, 12, 25), db=db,
                                          tenant_id=t)
        assert nachher["gefunden"] is False  # geloeschte Tabelle liefert keinen Satz mehr


def test_zuordnung_nur_auf_eigene_aktive_tabelle_mit_gueltiger_spanne(mandant):
    from app.api.v1.endpoints import logistik_frachttabellen as ft

    with SessionLocal() as db:
        _tabelle(db, mandant["fremd"], "FREMD")
        _tabelle(db, mandant["t"], "FT2")
        for nummer, ab, bis, code in (("FREMD", None, None, 404), ("GIBTSNICHT", None, None, 404),
                                      ("FT2", date(2027, 1, 31), date(2027, 1, 1), 422)):
            with pytest.raises(HTTPException) as fehler:
                ft.create_zuordnung(ft.FrachttabelleZuordnungCreate(
                    frachtklasse="A", frachtgruppe="G", tabelle_nr=nummer, gueltig_ab=ab, gueltig_bis=bis),
                    db=db, tenant_id=mandant["t"])
            assert fehler.value.status_code == code
        with pytest.raises(HTTPException) as fehler:  # fremde Staffel nicht lesbar
            ft.list_positionen("FREMD", db=db, tenant_id=mandant["t"])
        assert fehler.value.status_code == 404


def test_zuordnungsliste_ist_eine_studio_maske():
    from app.core.screen_definitions import get_screen_definition

    maske = get_screen_definition("logistik/frachttabellen-zuordnungen")
    anlegen = next(a for a in maske["actions"] if a["key"] == "anlegen")
    assert anlegen["commandEndpoint"] == "/api/v1/logistik/frachttabellen/zuordnungen"
    assert next(f for f in anlegen["inputFields"] if f["key"] == "tabelle_nr")["optionsSource"]["valueKey"] == \
        "tabelle_nr"
    assert maske["tables"][0]["rowActions"][0]["method"] == "DELETE"


def test_frachttarif_maske_und_plausible_staffel():
    from pydantic import ValidationError

    from app.api.v1.endpoints.logistics_freight import FreightTariffIn
    from app.core.screen_definitions import get_screen_definition

    assert FreightTariffIn(carrier_id="70001", weight_from_kg=0, weight_to_kg=25000, price_per_100kg=1.8)
    for falsch in ({"weight_from_kg": 5000, "weight_to_kg": 1000, "price_per_100kg": 1.8},
                   {"price_per_100kg": 0}, {"price_per_100kg": 1.8, "min_charge": -1}):
        with pytest.raises(ValidationError):
            FreightTariffIn(carrier_id="70001", **falsch)
    maske = get_screen_definition("logistik/frachttarife")
    assert next(a for a in maske["actions"] if a["key"] == "anlegen")["commandEndpoint"] == \
        "/api/v1/logistik/freight-tariffs"
    assert maske["tables"][0]["rowActions"][0]["commandEndpoint"].endswith("/{entity_id}/cancel")
