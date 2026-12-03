"""Niederlassungen mit festen Nummernbereichen je Art (Nutzervorgabe 03.12.2026)."""
from __future__ import annotations

import importlib.util
import os
import uuid
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]


def test_nummer_bestimmt_die_art():
    from app.core.niederlassungen import art, vorschlagsname

    assert art(0) == ("hauptgeschaeftsstelle", "Hauptgeschäftsstelle")
    assert [art(n)[0] for n in (1, 9, 10, 11, 12, 15, 16, 19)] == [
        "geschaeftsstelle", "geschaeftsstelle", "strecke", "vorkauf", "lieferantenlager", "lieferantenlager",
        "bank_wtb", "bank_wtb"]
    assert art(20) is None and art(-1) is None
    assert [vorschlagsname(n) for n in (0, 9, 10, 11, 13, 19)] == [
        "Hauptgeschäftsstelle", "Geschäftsstelle_09", "Strecke", "Vorkäufe", "Lieferantenlager_02",
        "Bank/Warenterminbörse_04"]
    with pytest.raises(ValueError):
        vorschlagsname(20)


def test_schnittstelle_kennt_nur_0_bis_19_und_zeigt_art_und_ort():
    from datetime import datetime, timezone

    from pydantic import ValidationError

    from app.api.v1.endpoints.branches import Branch, BranchCreate

    assert BranchCreate(branch_number=19, name="Bank/Warenterminbörse_04", ort="Hamburg").ort == "Hamburg"
    with pytest.raises(ValidationError):
        BranchCreate(branch_number=20, name="zu hoch")
    jetzt = datetime.now(timezone.utc)
    zeile = Branch(id="b", tenant_id="t", branch_number=12, name="Lieferantenlager_01", address={"city": "Emden"},
                   created_at=jetzt, updated_at=jetzt)
    assert (zeile.art, zeile.ort) == ("Lieferantenlager", "Emden")
    assert Branch(id="b", tenant_id="t", branch_number=42, name="Alt", created_at=jetzt, updated_at=jetzt).art is None


def test_maske_zeigt_art_und_ort_und_legt_an():
    from app.core.screen_definitions_stamm_batch13 import build_admin_branch_detail, build_admin_branches

    liste = build_admin_branches()
    assert [c["key"] for c in liste["tables"][0]["columns"]] == ["branch_number", "art", "name", "ort", "is_active"]
    anlegen = liste["actions"][0]
    assert (anlegen["commandEndpoint"], anlegen["method"]) == ("/api/v1/admin/branches", "POST")
    assert [f["key"] for f in anlegen["inputFields"]] == ["branch_number", "name", "ort"]
    felder = [f["key"] for f in build_admin_branch_detail()["tabs"][0]["fields"]]
    assert {"art", "ort"} <= set(felder)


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
            mandant = f"nl-{uuid.uuid4().hex[:8]}"
            s.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": mandant})
            yield s, mandant
        finally:
            tx.rollback()


def _nummern(db, mandant):
    from sqlalchemy import text

    return [r[0] for r in db.execute(text("SELECT branch_number FROM domain_shared.branches WHERE tenant_id = :t "
                                          "ORDER BY 1"), {"t": mandant})]


def test_migration_legt_systemniederlassungen_an_und_laesst_belegte_nummern(sitzung):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import text

    db, mandant = sitzung
    db.execute(text("INSERT INTO domain_shared.branches (id, tenant_id, branch_number, name, is_active, created_at, "
                    "updated_at) VALUES ('nl-eigen', :t, 0, 'Zentrale Aurich', true, now(), now())"), {"t": mandant})
    spec = importlib.util.spec_from_file_location("m", WURZEL / "alembic/versions/niederlassungen_standard_20261203.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    with Operations.context(MigrationContext.configure(db.connection())):
        modul.upgrade()
        assert _nummern(db, mandant) == [0, 10, 11]
        name = db.execute(text("SELECT name FROM domain_shared.branches WHERE tenant_id = :t AND branch_number = 0"),
                          {"t": mandant}).scalar()
        assert name == "Zentrale Aurich"  # belegte Nummer bleibt
        modul.downgrade()
        assert _nummern(db, mandant) == [0]


def test_beleg_ohne_angabe_gehoert_zur_hauptgeschaeftsstelle(sitzung):
    from app.services.beleg_kopfauswahl import kopfauswahl, niederlassung_vorgeben

    db, mandant = sitzung
    assert niederlassung_vorgeben(db, mandant, {"texte": {"betreff": "x"}}) == {
        "texte": {"betreff": "x"}, "organisation": {"niederlassung": "0"}}
    assert _nummern(db, mandant) == [0, 10, 11]
    assert niederlassung_vorgeben(db, mandant, {"organisation": {"niederlassung": "10"}}) == {
        "organisation": {"niederlassung": "10"}}
    treffer = kopfauswahl(db, mandant, "organisation", "niederlassung")
    assert [t["value"] for t in treffer] == ["0", "10", "11"]  # nach Nummer, nicht nach Text
    assert treffer[0]["label"] == "0 · Hauptgeschäftsstelle"
