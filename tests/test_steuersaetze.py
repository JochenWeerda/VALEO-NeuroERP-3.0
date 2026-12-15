"""Versionierte Steuersaetze je Mandant (Vorgabe 03.12.2026, Wave A), gegen den Pruefstand."""
from __future__ import annotations

import importlib.util
import os
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]


def _migration():
    spec = importlib.util.spec_from_file_location("m", WURZEL / "alembic/versions/steuersaetze_20261203.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def test_saatwerte_von_migration_und_einrichtung_stimmen_ueberein():
    from app.finance.steuerfindung.saetze import SAAT

    assert _migration().SAAT == SAAT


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
            a, b = f"sa-{uuid.uuid4().hex[:8]}", f"sb-{uuid.uuid4().hex[:8]}"
            for t in (a, b):
                conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"),
                             {"t": t})
            if not conn.execute(text("SELECT to_regclass('domain_erp.steuersaetze')")).scalar():
                with Operations.context(MigrationContext.configure(conn)):
                    _migration().upgrade()
            yield Session(bind=conn, join_transaction_mode="create_savepoint"), a, b
        finally:
            tx.rollback()


def test_saetze_versioniert_und_mandantengetrennt(sitzung):
    from sqlalchemy import text

    from app.finance.steuerfindung import Steuerfall, bestimme
    from app.finance.steuerfindung.saetze import leser, richte_steuersaetze_ein, satz

    db, a, b = sitzung
    # Migration legte fuer bestehende Mandanten an; ein neuer Mandant bekommt die Saetze bei der Einrichtung.
    db.execute(text("DELETE FROM domain_erp.steuersaetze WHERE tenant_id IN (:a, :b)"), {"a": a, "b": b})
    assert richte_steuersaetze_ein(db, a) == 5 and richte_steuersaetze_ein(db, a) == 0
    assert satz(db, a, "pauschal_24", date(2026, 12, 3)) == Decimal("7.80")
    assert satz(db, a, "pauschal_24", date(2024, 12, 31)) is None  # nichts stillschweigend fuer 2024
    assert satz(db, b, "regel", date(2026, 12, 3)) is None  # Mandant b hat (noch) keine Saetze
    # Ein neuer Satz ab 2027 loest den alten zeitlich ab, ohne ihn zu ueberschreiben.
    db.execute(text("INSERT INTO domain_erp.steuersaetze (tenant_id, satzart, satz, gueltig_von, rechtsgrundlage, "
                    "quelle, freigabe) VALUES (:a, 'pauschal_24', 7.4, DATE '2027-01-01', '§ 24 (Test)', 'Test', "
                    "'entwurf')"), {"a": a})
    assert satz(db, a, "pauschal_24", date(2027, 3, 1)) == Decimal("7.80")  # Entwurf zaehlt nicht
    db.execute(text("UPDATE domain_erp.steuersaetze SET freigabe = 'freigegeben' WHERE tenant_id = :a "
                    "AND gueltig_von = DATE '2027-01-01'"), {"a": a})
    assert satz(db, a, "pauschal_24", date(2027, 3, 1)) == Decimal("7.40")
    e = bestimme(Steuerfall(richtung="einkauf", leistungsdatum=date(2026, 12, 3), warenklasse="ermaessigt",
                            partnerstatus="pauschal_24", eigenerzeugnis=True), leser(db, a))
    assert (e.kategorie, e.satz) == ("DE_AGRICULTURE_FLAT_RATE", Decimal("7.80"))
    leer = bestimme(Steuerfall(richtung="verkauf", leistungsdatum=date(2026, 12, 3), warenklasse="regel"), leser(db, b))
    assert leer.pruefung_noetig


def test_steuereinrichtung_legt_die_saetze_mit_an(sitzung):
    from app.finance.steuerfindung.saetze import satz
    from app.finance.steuerschluessel import richte_skr03_ein

    db, a, _b = sitzung
    richte_skr03_ein(db, a)
    assert satz(db, a, "regel", date(2026, 12, 3)) == Decimal("19.00")
