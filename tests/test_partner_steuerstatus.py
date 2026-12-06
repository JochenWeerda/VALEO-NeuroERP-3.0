"""Steuerstatus des Geschaeftspartners mit Gueltigkeit (Steuer-Wave B, Vorgabe 03.12.2026 Abschnitt 3)."""
from __future__ import annotations

import asyncio
import importlib.util
import os
import uuid
from datetime import date
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
TID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def sitzung():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            bp, kd = f"bp-{uuid.uuid4().hex[:8]}", f"kd-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                              "status, tax_type, created_at, updated_at) VALUES (:bp, :t, :bp, 'Hof', 'active', "
                              "'landwirt_pauschal', now(), now())"), {"bp": bp, "t": TID})
            conn.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, "
                              "business_partner_id, is_active, created_at, updated_at) VALUES (:kd, :t, :kd, 'Hof', "
                              ":bp, true, now(), now())"), {"kd": kd, "bp": bp, "t": TID})
            vorhanden = conn.execute(text(
                "SELECT 1 FROM information_schema.columns WHERE table_schema = 'domain_crm' "
                "AND table_name = 'supplier_tax_profiles' AND column_name = 'pruefstatus'")).scalar()
            if not vorhanden:
                spec = importlib.util.spec_from_file_location(
                    "m", WURZEL / "alembic/versions/partner_steuerstatus_20261203.py")
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
                with Operations.context(MigrationContext.configure(conn)):
                    modul.upgrade()
            s = Session(bind=conn, join_transaction_mode="create_savepoint")
            yield s, bp, kd, bool(vorhanden)
        finally:
            tx.rollback()


def test_migration_uebernimmt_landwirt_steuerart_als_status(sitzung):
    from sqlalchemy import text

    db, bp, _kd, _m = sitzung
    db.execute(text("DELETE FROM domain_crm.supplier_tax_profiles WHERE supplier_id = :bp"), {"bp": bp})
    # Ausgangslage vor der Migration (das Fixture kann sie bereits angewandt haben).
    db.execute(text("UPDATE domain_crm.business_partners SET tax_type = 'landwirt_pauschal' WHERE partner_id = :bp"),
               {"bp": bp})
    spec = importlib.util.spec_from_file_location("m", WURZEL / "alembic/versions/partner_steuerstatus_20261203.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    import inspect

    quelle = " ".join(inspect.getsource(modul.upgrade).split()).replace('" "', "")
    assert all(" ".join(a.split()) in quelle for a in modul.UEBERNAHME)  # upgrade fuehrt genau diese Anweisungen aus
    for anweisung in modul.UEBERNAHME:  # nur die Datenuebernahme (DML), keine DDL am echten Schema
        db.execute(text(anweisung))
    art = db.execute(text("SELECT tax_type FROM domain_crm.business_partners WHERE partner_id = :bp"), {"bp": bp}).scalar()
    status = db.execute(text("SELECT taxation_type, pruefstatus FROM domain_crm.supplier_tax_profiles "
                             "WHERE supplier_id = :bp"), {"bp": bp}).one()
    assert art == "inland" and tuple(status) == ("ustg24_flat_rate", "unbestaetigt")


def test_statuswechsel_zum_jahreswechsel_ohne_ueberschreiben(sitzung):
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung.partnerstatus import status_am, status_erfassen

    db, bp, _kd, _m = sitzung
    db.execute(text("DELETE FROM domain_crm.supplier_tax_profiles WHERE supplier_id = :bp"), {"bp": bp})
    assert status_am(db, TID, bp, date(2026, 6, 1)).status == "unbekannt"
    status_erfassen(db, TID, bp, status="ustg24_flat_rate", gueltig_ab=date(2025, 1, 1), quelle="Erklaerung",
                    bestaetigt_am=date(2025, 1, 10), umsatzgrenze_24_bestaetigt=True)
    status_erfassen(db, TID, bp, status="regular", gueltig_ab=date(2027, 1, 1), quelle="Optionserklaerung",
                    bestaetigt_am=date(2026, 12, 1))
    alt, neu = status_am(db, TID, bp, date(2026, 12, 31)), status_am(db, TID, bp, date(2027, 1, 2))
    assert (alt.status, alt.gueltig_bis, alt.pruefstatus, alt.hinweise) == (
        "pauschal_24", date(2026, 12, 31), "bestaetigt", ())
    assert (neu.status, neu.gueltig_von) == ("regel", date(2027, 1, 1))
    assert db.execute(text("SELECT count(*) FROM domain_crm.supplier_tax_profiles WHERE supplier_id = :bp"),
                      {"bp": bp}).scalar() == 2
    with pytest.raises(ValidationFailedError, match="Historie wird nicht ueberschrieben"):
        status_erfassen(db, TID, bp, status="small_business", gueltig_ab=date(2026, 7, 1))


def test_zweifel_und_umsatzgrenze(sitzung):
    from sqlalchemy import text

    from app.finance.steuerfindung.partnerstatus import status_am, status_erfassen

    db, bp, _kd, _m = sitzung
    db.execute(text("DELETE FROM domain_crm.supplier_tax_profiles WHERE supplier_id = :bp"), {"bp": bp})
    status_erfassen(db, TID, bp, status="ustg24_flat_rate", gueltig_ab=date(2026, 1, 1))
    stand = status_am(db, TID, bp, date(2026, 12, 3))
    assert stand.status == "pauschal_24" and any("600.000" in h for h in stand.hinweise)  # Hinweis, keine Sperre
    db.execute(text("UPDATE domain_crm.supplier_tax_profiles SET pruefstatus = 'zweifelhaft' WHERE supplier_id = :bp"),
               {"bp": bp})
    assert status_am(db, TID, bp, date(2026, 12, 3)).status == "unbekannt"


def test_pflegeweg_in_der_kundenakte(sitzung):
    from sqlalchemy import text

    from app.api.v1.endpoints.stammdaten_bearbeiten import kunde_steuerstatus
    from app.core.screen_definitions import get_screen_definition

    db, bp, kd, _m = sitzung
    db.execute(text("DELETE FROM domain_crm.supplier_tax_profiles WHERE supplier_id = :bp"), {"bp": bp})
    db.commit()
    ergebnis = asyncio.run(kunde_steuerstatus(kd, body={
        "_mode": "execute", "_idempotencyKey": f"ss-{uuid.uuid4().hex}", "status": "ustg24_flat_rate",
        "gueltig_ab": "2026-01-01", "quelle": "Erklaerung des Landwirts", "bestaetigt_am": "2026-01-05",
        "umsatzgrenze_24_bestaetigt": True}, db=db, tenant_id=TID))
    assert ergebnis.success, ergebnis
    zeile = db.execute(text("SELECT taxation_type, pruefstatus, umsatzgrenze_24_bestaetigt FROM "
                            "domain_crm.supplier_tax_profiles WHERE supplier_id = :bp"), {"bp": bp}).one()
    assert tuple(zeile) == ("ustg24_flat_rate", "bestaetigt", True)
    aktion = next(a for a in get_screen_definition("crm/customer-360")["actions"] if a["key"] == "steuerstatus")
    assert [f["key"] for f in aktion["inputFields"]][:2] == ["status", "gueltig_ab"]
