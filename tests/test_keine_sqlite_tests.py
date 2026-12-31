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


DIENSTE = TESTS.parent / "services"
# Noch auf SQLite (Finanz-Dienst, in ci.yml mit "|| true"); die Liste darf nur schrumpfen.
DIENST_ALTLAST = {
    "finance/tests/compliance/test_gobd.py",
    "finance/tests/unit/test_finance_api.py",
}


def test_dienst_tests_bauen_keine_neue_sqlite_datenbank():
    """Die Tests des Inventar-Dienstes liefen auf SQLite und konnten nie rot werden; seit 31.12.2026
    laufen seine Ablaeufe auf dem Pruefstand (tests/test_inventar_dienst_pruefstand.py)."""
    muster = re.compile(MUSTER.pattern + r"""|['"]sqlite\+aiosqlite""")
    treffer = {
        str(pfad.relative_to(DIENSTE)).replace("\\", "/")
        for pfad in sorted(DIENSTE.glob("*/tests/**/*.py"))
        if any(muster.search(z) for z in pfad.read_text(encoding="utf-8", errors="replace").splitlines())
    }
    assert treffer <= DIENST_ALTLAST, "SQLite statt Pruefstand: " + ", ".join(sorted(treffer - DIENST_ALTLAST))
    assert treffer == DIENST_ALTLAST, "Altlast erledigt - aus DIENST_ALTLAST streichen: " + ", ".join(
        sorted(DIENST_ALTLAST - treffer))
