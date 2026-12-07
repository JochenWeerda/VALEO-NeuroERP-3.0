"""Migrations- und Schema-Drift-Gate (06.12.2026): destruktive Schritte, Roundtrip, Regel-Schnappschuss."""
from __future__ import annotations

import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "scripts"))

import check_migration_roundtrip as rt  # noqa: E402
import check_migration_safety as ms  # noqa: E402
import generate_schema_constraints as sc  # noqa: E402

KOPF = 'revision = "neu_20261206"\ndown_revision = "alt_20261205"\n\n'


def _migration(upgrade: str, downgrade: str = '    op.execute("DROP TABLE x")', kommentar: str = "") -> str:
    return f"{kommentar}{KOPF}def upgrade() -> None:\n{upgrade}\n\n\ndef downgrade() -> None:\n{downgrade}\n"


def test_additive_migration_ist_gruen():
    befund = ms.pruefe_neu("a.py", _migration('    op.execute("CREATE TABLE s.t (id int)")\n'
                                              '    op.execute("ALTER TABLE s.t ADD COLUMN x int")'))
    assert befund.fehler == [] and befund.hinweise == []


def test_destruktive_schritte_brauchen_begruendung():
    for upgrade, art in (('    op.execute("DROP TABLE s.alt")', "DROP TABLE"),
                         ('    op.drop_column("t", "x", schema="s")', "DROP COLUMN"),
                         ('    op.execute("ALTER TABLE s.t ALTER COLUMN x TYPE text")', "Spaltentyp aendern"),
                         ('    op.execute("ALTER TABLE s.t ALTER COLUMN x SET NOT NULL")', "SET NOT NULL"),
                         ('    op.execute("DELETE FROM s.t WHERE 1=1")', "DELETE"),
                         ('    op.execute("TRUNCATE s.t")', "TRUNCATE"),
                         ('    op.execute("ALTER TABLE s.t RENAME TO u")', "RENAME")):
        befund = ms.pruefe_neu("a.py", _migration(upgrade))
        assert befund.fehler and art in befund.fehler[0], (art, befund.fehler)
        begruendet = ms.pruefe_neu("a.py", _migration(upgrade, kommentar="# destruktiv: Altspeicher ohne Leser, "
                                                                         "Sicherung im Runbook\n"))
        assert begruendet.fehler == [] and art in begruendet.hinweise[0]
    zu_kurz = ms.pruefe_neu("a.py", _migration('    op.execute("DROP TABLE s.alt")', kommentar="# destruktiv: weg\n"))
    assert zu_kurz.fehler  # Begruendung braucht Inhalt
    # Nur upgrade() zaehlt: DROP im downgrade() ist der normale Rueckweg.
    assert ms.pruefe_neu("a.py", _migration('    op.execute("CREATE TABLE s.t (id int)")')).fehler == []


def test_downgrade_ohne_rueckweg_und_gemergte_migration():
    leer = ms.pruefe_neu("a.py", _migration('    op.execute("CREATE TABLE s.t (id int)")', downgrade="    pass"))
    assert any("downgrade" in f for f in leer.fehler)
    ok = ms.pruefe_neu("a.py", _migration('    op.execute("CREATE TABLE s.t (id int)")', downgrade="    pass",
                                          kommentar="# irreversibel: Datenmigration, Rueckweg ueber Sicherung\n"))
    assert ok.fehler == []
    assert ms.pruefe_geaendert("b.py", KOPF).fehler
    assert ms.pruefe_geaendert("b.py", "# nachtrag-erlaubt: Kommentar korrigiert, keine Wirkung\n" + KOPF).fehler == []


def test_pruefe_liest_dateien(tmp_path):
    (tmp_path / "alembic/versions").mkdir(parents=True)
    (tmp_path / "alembic/versions/a.py").write_text(_migration('    op.execute("DROP TABLE s.x")'), encoding="utf-8")
    (tmp_path / "alembic/versions/b.py").write_text(KOPF, encoding="utf-8")
    befunde = ms.pruefe([("A", "alembic/versions/a.py"), ("M", "alembic/versions/b.py")], tmp_path)
    assert [bool(b.fehler) for b in befunde] == [True, True]


def test_gate_auf_dem_eigenen_zweig_ist_gruen(capsys):
    """Auf diesem Zweig gibt es keine neue Migration - das Gate laeuft gegen origin/main durch."""
    assert ms.main(["--base", "HEAD"]) == 0
    assert "0 neue/geaenderte" in capsys.readouterr().out
    assert ms.main(["--base", "gibt-es-nicht-zweig"]) == 2


def test_roundtrip_ziel():
    kette = [("c", "b"), ("b", "a"), ("a", None)]  # Kopf zuerst
    assert rt.rueckweg({"c", "b"}, kette) == "a"
    assert rt.rueckweg({"c"}, kette) == "b"
    assert rt.rueckweg(set(), kette) is None
    assert rt.rueckweg({"b"}, kette) is None  # neu, aber nicht am Kopf: nicht zurueckrollen
    assert rt.main(["--base", "HEAD"]) == 0  # keine neuen Migrationen


def test_regel_unterschiede():
    alt = {"tabellen": {"s.t": {"regeln": [["eindeutig", "uq_t", "UNIQUE (a)"], ["check", "ck_t", "CHECK (a > 0)"]],
                                "indizes": [["ix_t", "CREATE INDEX ix_t ON s.t (a)"]]}}}
    neu = {"tabellen": {"s.t": {"regeln": [["check", "ck_t", "CHECK (a >= 0)"], ["fremdschluessel", "fk_t", "FK"]],
                                "indizes": []}}}
    diff = sc.unterschiede(alt, neu)
    assert any(z.startswith("weg") and "uq_t" in z for z in diff)
    assert any(z.startswith("neu") and "fk_t" in z for z in diff)
    assert any(z.startswith("anders") and "ck_t" in z for z in diff)
    assert any("index ix_t" in z and z.startswith("weg") for z in diff)
    assert sc.unterschiede(alt, alt) == []


def test_schnappschuss_ist_aktuell_auf_dem_pruefstand():
    """Keine Regel des Schnappschusses fehlt oder weicht ab.

    Zusaetzliche Regeln ("neu") zaehlen hier nicht: die Test-Datenbank der CI traegt auch Tabellen aus dem
    Test-Setup (``create_all``). Den strengen Abgleich gegen das rein migrierte Schema macht der CI-Schritt
    ``generate_schema_constraints.py --check`` nach ``init_db.py --nur-migrationen``.
    """
    import os

    import pytest

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or ""
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    befunde = sc.unterschiede(sc.json.loads(sc.ZIEL.read_text(encoding="utf-8")), sc.lesen(url))
    assert [z for z in befunde if not z.startswith("neu ")] == []
