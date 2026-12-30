"""Wache: kein Test prueft gegen SQLite.

SQLite kennt weder RLS noch die Vorgaben, Pruefbedingungen und Verbundschluessel der Migrationen;
Postgres bricht nach einem Fehler die ganze Transaktion ab, SQLite nicht. Bis 30.12.2026 liefen
fuenfzehn Testdateien so, einer schrieb dafuer die echten Abfragen per Regex um. Datenbanktests
laufen auf dem Pruefstand (TEST_DATABASE_URL, rls_domain_support.probe / savepoint_session).
"""
import re
from pathlib import Path

TESTS = Path(__file__).resolve().parent
MUSTER = re.compile(r"""create_engine\(\s*['"]sqlite|sqlite3\.connect\(|['"]sqlite\+?\w*://""")


def test_kein_test_baut_eine_sqlite_datenbank():
    treffer = [
        f"{pfad.relative_to(TESTS)}:{nr}"
        for pfad in sorted(TESTS.rglob("*.py"))
        if pfad.name != Path(__file__).name
        for nr, zeile in enumerate(pfad.read_text(encoding="utf-8", errors="replace").splitlines(), 1)
        if MUSTER.search(zeile)
    ]
    assert not treffer, "SQLite statt Pruefstand: " + ", ".join(treffer)


def test_muster_erkennt_die_alten_formen():
    for zeile in ('create_engine("sqlite://")', "create_engine('sqlite:///:memory:')",
                  'sqlite3.connect(":memory:")', 'url = "sqlite+pysqlite://"'):
        assert MUSTER.search(zeile), zeile
    assert not MUSTER.search('create_engine(os.environ["TEST_DATABASE_URL"])')
