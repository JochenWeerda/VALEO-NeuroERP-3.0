"""Datenmigration standardrollen_umbenennen_20261210: Bestand aus #331 (z. B. ernte.fracht) auf #332 (fracht).

Prueft das Update eines schon eingerichteten Mandanten, nicht die Neueinrichtung: danach findet die Freigabe der
Ernteannahme den bisher zugeordneten Artikel; Konflikte ueberschreiben nichts; die Rueckrichtung stellt her.
Eigener Mandant, Rollback.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.services.ers_ernte import _leistungsartikel

pytestmark = pytest.mark.integration

_PFAD = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "standardrollen_umbenennen_20261210.py"
_spec = importlib.util.spec_from_file_location("standardrollen_umbenennen", _PFAD)
migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migration)


@pytest.fixture
def db():
    from app.core.database import SessionLocal

    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _artikel(db, tenant, nr, rolle, *, geloescht=False):
    db.execute(text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, category, lagerartikel, "
        "standardrolle, is_active, steuerschluessel_verkauf, deleted_at) VALUES (:id, :t, :nr, :nr, 'dt', 'service', "
        "false, :r, true, '3', CASE WHEN :g THEN now() END)"),
        {"id": str(uuid4()), "t": tenant, "nr": nr, "r": rolle, "g": geloescht})


def _rolle(db, tenant, nr):
    return db.execute(text("SELECT standardrolle FROM domain_inventory.articles WHERE tenant_id = :t "
                           "AND article_number = :nr"), {"t": tenant, "nr": nr}).scalar()


def _mandant(db):
    tenant = f"mig-{uuid4().hex[:12]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name) VALUES (:t, :t)"), {"t": tenant})
    return tenant


def test_eingerichteter_mandant_findet_seine_ernteleistungen_nach_dem_update(db):
    tenant = _mandant(db)
    for nr, rolle in (("TR-1", "ernte.trocknung"), ("LG-1", "ernte.lagergeld"), ("FR-1", "ernte.fracht"),
                      ("WG-1", "ernte.wiegen"), ("PF-1", "pfand.europalette")):
        _artikel(db, tenant, nr, rolle)
    rollen = ["trocknung", "lagergeld", "fracht", "verwiegung"]
    assert _leistungsartikel(db, tenant, rollen) == {}  # vor dem Update: nichts gefunden

    migration.benenne_um(db.connection(), migration.UMBENENNUNG)

    gefunden = _leistungsartikel(db, tenant, rollen)
    assert {r: nr for r, (nr, _c) in gefunden.items()} == {
        "trocknung": "TR-1", "lagergeld": "LG-1", "fracht": "FR-1", "verwiegung": "WG-1"}
    assert _rolle(db, tenant, "PF-1") == "pfand.europalette"  # ohne Gegenstueck: unveraendert


def test_vorhandene_neue_zuordnung_gewinnt_und_nichts_wird_ueberschrieben(db):
    tenant = _mandant(db)
    _artikel(db, tenant, "FR-ALT", "ernte.fracht")
    _artikel(db, tenant, "FR-NEU", "fracht")
    _artikel(db, tenant, "TR-WEG", "ernte.trocknung", geloescht=True)

    migration.benenne_um(db.connection(), migration.UMBENENNUNG)

    assert _rolle(db, tenant, "FR-NEU") == "fracht"
    assert _rolle(db, tenant, "FR-ALT") == "ernte.fracht"
    assert _rolle(db, tenant, "TR-WEG") == "trocknung"  # geloeschter Artikel: Verlauf lesbar


def test_rueckrichtung_stellt_die_alten_rollen_her(db):
    tenant = _mandant(db)
    _artikel(db, tenant, "WG-1", "ernte.wiegen")
    migration.benenne_um(db.connection(), migration.UMBENENNUNG)
    assert _rolle(db, tenant, "WG-1") == "verwiegung"
    migration.benenne_um(db.connection(), {n: a for a, n in migration.UMBENENNUNG.items()})
    assert _rolle(db, tenant, "WG-1") == "ernte.wiegen"
