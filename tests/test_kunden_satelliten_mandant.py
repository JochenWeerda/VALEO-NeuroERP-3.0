"""CR-01 (26.12.2026): die Satelliten von public.kunden tragen den Mandanten und stehen unter Zeilensicherheit.

Als valeo_app auf dem Pruefstand (zurueckgerollt, tests/rls_domain_support.py). Je Satellit: der Mandant kommt aus dem
Kontext oder - ohne Kontext - vom Kunden; ein fremder Mandant sieht und aendert nichts; ein Satellit unter dem Kunden
eines anderen Mandanten scheitert am Schluessel (kunden_nr, tenant_id).
"""
from __future__ import annotations

import uuid

import pytest

import rls_domain_support as support
from app.core.tenant_context import tenant_scope
from rls_domain_support import A, B

KUNDEN = "public.kunden"
SATELLITEN = tuple(f"public.kunden_{name}" for name in (
    "adressen", "aggregates", "allgemein_erweitert", "ansprechpartner", "crm360", "external_refs", "geo",
    "milchvieh_profil", "zahlung",
))


def _kunde(conn, tenant: str) -> str:
    return str(support.seed_row(conn, KUNDEN, tenant, kunden_nr=f"CR01-{uuid.uuid4().hex[:8]}")["kunden_nr"])


@pytest.fixture(scope="module")
def probe():
    with support.probe((KUNDEN, *SATELLITEN, "domain_shared.tenants")) as conn:
        support.ensure_tenants(conn, A, B)
        kunden = {A: _kunde(conn, A), B: _kunde(conn, B), "zweiter": _kunde(conn, A), "frei_b": _kunde(conn, B)}
        zeilen = {}
        for tabelle in SATELLITEN:
            for tenant in (A, B):
                # Eigentuemer ohne Kontext und ohne tenant_id: der Trigger setzt den Mandanten des Kunden.
                zeile = support.seed_row(conn, tabelle, None, _parents=False, kunden_nr=kunden[tenant])
                assert zeile["tenant_id"] == tenant, tabelle
                zeilen[tabelle, tenant] = str(zeile[support.primary_key(conn, tabelle)])
        support.as_app(conn)
        yield conn, kunden, zeilen


@pytest.fixture
def db(probe):
    conn, kunden, zeilen = probe
    savepoint = conn.begin_nested()
    yield conn, kunden, zeilen
    if savepoint.is_active:
        savepoint.rollback()


@pytest.mark.parametrize("tabelle", SATELLITEN, ids=[t.split(".")[1] for t in SATELLITEN])
def test_satellit_nur_im_eigenen_mandanten(db, tabelle):
    conn, kunden, zeilen = db
    key = support.primary_key(conn, tabelle)
    with tenant_scope(A, "test"):
        sichtbar = support.keys(conn, tabelle, key)
        assert zeilen[tabelle, A] in sichtbar and zeilen[tabelle, B] not in sichtbar
        assert support.affected(conn, f"UPDATE {tabelle} SET tenant_id = tenant_id WHERE {key}::text = :k",
                                {"k": zeilen[tabelle, B]}) == 0
        assert support.affected(conn, f"DELETE FROM {tabelle} WHERE {key}::text = :k",
                                {"k": zeilen[tabelle, B]}) == 0
        # neu angelegt ohne tenant_id: der Mandant kommt aus dem Kontext
        neu = support.seed_row(conn, tabelle, None, _parents=False, kunden_nr=kunden["zweiter"])
        assert neu["tenant_id"] == A
        # unter dem Kunden des anderen Mandanten: der Schluessel (kunden_nr, tenant_id) weist ab
        meldung = support.rejected(
            conn, f"UPDATE {tabelle} SET kunden_nr = :fremd WHERE {key}::text = :k",
            {"fremd": kunden["frei_b"], "k": str(neu[key])})
        assert f"fk_{tabelle.split('.')[1]}_kunden_nr_tenant" in meldung, meldung
        # Wechsel zum fremden Mandanten: Zeilensicherheit
        assert "row-level security" in support.rejected(
            conn, f"UPDATE {tabelle} SET tenant_id = :t WHERE {key}::text = :k", {"t": B, "k": zeilen[tabelle, A]})
    # ohne Kontext sieht valeo_app nichts
    assert support.keys(conn, tabelle, key) == set()
