"""Z2d-3b: die Folgemigration entfernt nur buchungslose Strecken-OPs und die Sondertabelle - und nie bei Produktivmarke.

Laeuft die Migration (upgrade) in einer zurueckgerollten Transaktion gegen den Pruefstand: die Sondertabelle wird dafuer
voruebergehend wieder angelegt (dort existiert sie nach der Migration nicht mehr; keine DDL an bestehenden Tabellen).
"""
from __future__ import annotations

import importlib.util
import os
import uuid
from pathlib import Path

import pytest

DATEI = Path(__file__).resolve().parents[1] / "alembic/versions/strecke_altstruktur_entfernen_20261208.py"


def _migration():
    spec = importlib.util.spec_from_file_location("strecke_altstruktur", DATEI)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


@pytest.fixture()
def verbindung():
    from sqlalchemy import create_engine, text

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            conn.execute(text("SET LOCAL lock_timeout = '5s'"))
            if conn.execute(text("SELECT to_regclass('public.streckengeschaefte')")).scalar():
                pytest.skip("Sondertabelle existiert noch - Migration nicht eingespielt")
            from alembic.migration import MigrationContext
            from alembic.operations import Operations

            with Operations.context(MigrationContext.configure(conn)):
                _migration().downgrade()  # leere Sondertabelle wie vor der Migration
            t = f"sa-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            for nr, rechnung in (("S-1", "RE-OHNE-BUCHUNG"), ("S-2", "RE-GEBUCHT")):
                conn.execute(text("INSERT INTO public.streckengeschaefte (id, tenant_id, strecke_nr, datum, rechnungsnr) "
                                  "VALUES (:id, :t, :nr, CURRENT_DATE, :r)"),
                             {"id": str(uuid.uuid4()), "t": t, "nr": nr, "r": rechnung})
                conn.execute(text("INSERT INTO domain_erp.offene_posten (id, tenant_id, rechnungsnr, konto_typ, betrag, "
                                  "offen, op_status) VALUES (:id, :t, :r, 'kreditoren', 100, 100, 'offen')"),
                             {"id": f"{t}-{nr}", "t": t, "r": rechnung})
            conn.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, "
                              "posting_date, description, reference, status, total_debit, total_credit, period) VALUES (:id, :t, "
                              "'J-1', CURRENT_DATE, CURRENT_DATE, 'Rechnung', 'RE-GEBUCHT', 'draft', 0, 0, to_char(CURRENT_DATE, "
                              "'YYYY-MM'))"), {"id": str(uuid.uuid4()), "t": t})
            yield conn, t
        finally:
            tx.rollback()


def _upgrade(conn):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    with Operations.context(MigrationContext.configure(conn)):
        _migration().upgrade()


def test_entfernt_nur_buchungslose_strecken_ops_und_die_sondertabelle(verbindung):
    from sqlalchemy import text

    conn, t = verbindung
    with conn.begin_nested():
        _upgrade(conn)
        assert conn.execute(text("SELECT to_regclass('public.streckengeschaefte')")).scalar() is None
        bleibt = conn.execute(text("SELECT rechnungsnr FROM domain_erp.offene_posten WHERE tenant_id = :t"),
                              {"t": t}).scalars().all()
        assert bleibt == ["RE-GEBUCHT"]


def test_bricht_bei_produktivmarke_ab(verbindung):
    from sqlalchemy import text

    conn, t = verbindung
    conn.execute(text("INSERT INTO domain_shared.system_properties (id, tenant_id, property_key, property_value) "
                      "VALUES (:id, :t, 'produktivstart', '2027-01-01')"), {"id": str(uuid.uuid4()), "t": t})
    with pytest.raises(Exception, match="Produktivbetrieb"):
        with conn.begin_nested():
            _upgrade(conn)
    assert conn.execute(text("SELECT count(*) FROM domain_erp.offene_posten WHERE tenant_id = :t"),
                        {"t": t}).scalar() == 2
