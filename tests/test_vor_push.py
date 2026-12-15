"""Vertrag der Pruefkette vor dem Push (scripts/vor_push.py)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

WURZEL = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("vor_push", WURZEL / "scripts" / "vor_push.py")
vor_push = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vor_push)


@pytest.fixture(autouse=True)
def eigene_sperre(tmp_path, monkeypatch):
    """main() nimmt die Pruefstandssperre; laeuft dieser Test in vor_push selbst, haelt der aeussere Lauf sie
    (30.11.2026: nur rot, wenn ein Branch vor_push.py aendert - erst dann waehlt vor_push diesen Test aus)."""
    monkeypatch.setattr(vor_push, "SPERRE", tmp_path / "eigene-sperre.lock")
    monkeypatch.delenv("VALEO_PRUEFSTAND_SPERRE", raising=False)


@pytest.mark.parametrize("zeile", [
    "SKIPPED [1] tests/test_x.py:12: TEST_DATABASE_URL (frischer Pruefstand) nicht gesetzt",
    "SKIPPED [5] tests/test_y.py:82: Datenbank nicht erreichbar: Could not parse SQLAlchemy URL from given URL string",
    "SKIPPED [1] tests/test_z.py:9: Existing shared PostgreSQL required",
])
def test_ein_skip_ohne_datenbank_gilt_als_fehler(zeile):
    """19.11.2026: leeres TEST_DATABASE_URL liess DB-Tests still ueberspringen; 'gruen' war nicht geprueft."""
    assert vor_push.STILLER_SKIP.search(zeile)


@pytest.mark.parametrize("zeile", [
    "SKIPPED [1] tests/test_a.py:3: keine Bestandszeile als Vorlage vorhanden",
    "SKIPPED [1] tests/test_b.py:7: Endpoint /api/v1/waagen-vorlagen antwortet mit 404",
])
def test_ein_fachlicher_skip_bleibt_ein_skip(zeile):
    assert not vor_push.STILLER_SKIP.search(zeile)


def test_der_pruefstand_ist_nie_die_entwicklungsdatenbank(monkeypatch):
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://u:p@127.0.0.1:5432/valeo_neuro_erp")
    with pytest.raises(SystemExit):
        vor_push._pruefstand_umgebung()


@pytest.mark.parametrize("url", ["", "not-a-url", "postgresql://u:secret@localhost/production"])
def test_ungueltige_test_url_scheitert_ohne_zugangsdaten(monkeypatch, url):
    monkeypatch.setenv("TEST_DATABASE_URL", url)
    monkeypatch.setenv("DATABASE_URL", "unveraendert")
    with pytest.raises(SystemExit) as fehler:
        vor_push._pruefstand_umgebung()
    assert "secret" not in str(fehler.value)
    assert __import__("os").environ["DATABASE_URL"] == "unveraendert"


def test_expliziter_pruefstand_wird_verwendet(monkeypatch):
    url = "postgresql://u:secret@localhost/valeo_probe"
    monkeypatch.setenv("TEST_DATABASE_URL", url)
    assert vor_push._pruefstand_umgebung() == url
    assert __import__("os").environ["DATABASE_URL"] == url


def test_fehlende_test_url_wird_nicht_ersetzt(monkeypatch):
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    with pytest.raises(SystemExit):
        vor_push._pruefstand_umgebung()


def test_pruefstand_status_ist_lesend(monkeypatch):
    monkeypatch.setattr(vor_push, "_alembic_koepfe", lambda: {"head"})
    monkeypatch.setattr(vor_push, "_db_revisionen", lambda url: {"head"})
    monkeypatch.setattr(vor_push, "_wie_ci", lambda url: True)
    monkeypatch.setattr(vor_push.subprocess, "run", lambda *a, **k: pytest.fail("kein Prozess erwartet"))
    assert vor_push.pruefe_pruefstand("probe", "main")


@pytest.mark.parametrize("funktion", ["_db_revisionen", "_wie_ci"])
@pytest.mark.parametrize("fehler", [False, True])
def test_leseabfragen_schliessen_engine_auch_bei_fehler(monkeypatch, funktion, fehler):
    import sqlalchemy

    class Ergebnis:
        def __iter__(self):
            return iter([("head",)])

        def scalar(self):
            return True

    class Verbindung:
        def execution_options(self, **optionen):
            assert optionen == {"postgresql_readonly": True}
            return self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query):
            if fehler:
                raise RuntimeError("ohne Zugangsdaten")
            return Ergebnis()

    class Engine:
        geschlossen = False

        def connect(self):
            return Verbindung()

        def dispose(self):
            self.geschlossen = True

    engine = Engine()
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *a, **k: engine)
    result = getattr(vor_push, funktion)("unused")
    assert engine.geschlossen
    if fehler:
        assert not result
    elif funktion == "_db_revisionen":
        assert result == {"head"}
    else:
        assert result is True


@pytest.mark.parametrize("ohne_tests", [False, True])
def test_nicht_bereiter_pruefstand_stoppt_vor_register_und_tests(monkeypatch, ohne_tests):
    import sys
    monkeypatch.setattr(sys, "argv", ["vor_push"] + (["--ohne-tests"] if ohne_tests else []))
    monkeypatch.setattr(vor_push, "_base_gueltig", lambda base: True)
    monkeypatch.setattr(vor_push, "konfliktdateien", lambda base: [])
    monkeypatch.setattr(vor_push, "_pruefstand_umgebung", lambda: "probe")
    monkeypatch.setattr(vor_push, "pruefe_pruefstand", lambda url, base: False)
    monkeypatch.setattr(vor_push, "pruefe_register", lambda base: pytest.fail("Register gestartet"))
    monkeypatch.setattr(vor_push, "betroffene_tests", lambda base: pytest.fail("Tests gestartet"))
    assert vor_push.main() == 1


def test_konfliktmarker_stoppt_vor_datenbank(monkeypatch):
    import sys
    monkeypatch.setattr(sys, "argv", ["vor_push"])
    monkeypatch.setattr(vor_push, "_base_gueltig", lambda base: True)
    monkeypatch.setattr(vor_push, "konfliktdateien", lambda base: ["datei"])
    monkeypatch.setattr(vor_push, "_pruefstand_umgebung", lambda: pytest.fail("Datenbank gestartet"))
    assert vor_push.main() == 1


def test_konfliktmarker_und_literal_unterscheiden(monkeypatch, tmp_path):
    monkeypatch.setattr(vor_push, "REPO", tmp_path)
    (tmp_path / "real.py").write_text("<<<<<<< branch\ncode\n=======\ncode\n>>>>>>> main\n")
    (tmp_path / "literal.py").write_text('x = "<<<<<<< branch"\ny = "======="\n')
    (tmp_path / "readme.md").write_text("Eine Ueberschrift\n=======\n")
    monkeypatch.setattr(vor_push, "_git", lambda *a: "" if "--diff-filter=U" in a else "real.py\nliteral.py\nreadme.md\n")
    assert vor_push.konfliktdateien("main") == ["real.py"]


def test_migration_erfasst_entfernte_tabelle_und_schemavertraege(monkeypatch, tmp_path):
    monkeypatch.setattr(vor_push, "REPO", tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "alembic" / "versions").mkdir(parents=True)
    (tmp_path / "alembic" / "versions" / "new.py").write_text("op.drop_table('bestellungen', schema='domain_einkauf')")
    (tmp_path / "tests" / "test_leser.py").write_text("TABLE = 'domain_einkauf.bestellungen'")
    (tmp_path / "tests" / "test_schema.py").write_text("")
    (tmp_path / "tests" / "test_frontend.py").write_text("")
    monkeypatch.setattr(vor_push, "_geaenderte_dateien", lambda base: ({"alembic/versions/new.py"}, set()))
    monkeypatch.setattr(vor_push, "_git", lambda *a: "")
    ausgewaehlt = vor_push.betroffene_tests("main")
    assert "tests/test_leser.py" in ausgewaehlt
    assert "tests/test_schema.py" in ausgewaehlt
    assert "tests/test_frontend.py" not in ausgewaehlt
    assert vor_push.BLOCK == 6


def test_dynamisches_ddl_verlangt_manuelle_vollpruefung(monkeypatch, tmp_path):
    monkeypatch.setattr(vor_push, "REPO", tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "alembic" / "versions").mkdir(parents=True)
    (tmp_path / "alembic" / "versions" / "new.py").write_text("op.drop_table(tabellenname)")
    monkeypatch.setattr(vor_push, "_geaenderte_dateien", lambda base: ({"alembic/versions/new.py"}, set()))
    monkeypatch.setattr(vor_push, "_git", lambda *a: "")
    with pytest.raises(RuntimeError, match="--volle-tests"):
        vor_push.betroffene_tests("main")


def test_ungueltige_base_stoppt_vor_datenbank(monkeypatch):
    import sys
    monkeypatch.setattr(sys, "argv", ["vor_push", "--base", "missing"])
    monkeypatch.setattr(vor_push, "_base_gueltig", lambda base: False)
    monkeypatch.setattr(vor_push, "_pruefstand_umgebung", lambda: pytest.fail("Datenbank gestartet"))
    assert vor_push.main() == 1


def test_unmerged_datei_ohne_marker_wird_gemeldet(monkeypatch, tmp_path):
    monkeypatch.setattr(vor_push, "REPO", tmp_path)
    (tmp_path / "konflikt.txt").write_text("bereits bereinigt, aber nicht vorgemerkt")
    monkeypatch.setattr(vor_push, "_git", lambda *a: "konflikt.txt\n")
    assert vor_push.konfliktdateien("main") == ["konflikt.txt"]


def test_vollmodus_prueft_alle_ausgewaehlten_tests_nach_sicherheitschecks(monkeypatch):
    import sys
    monkeypatch.setattr(sys, "argv", ["vor_push", "--volle-tests"])
    aufrufe = []
    monkeypatch.setattr(vor_push, "_base_gueltig", lambda base: aufrufe.append("base") or True)
    monkeypatch.setattr(vor_push, "konfliktdateien", lambda base: aufrufe.append("konflikte") or [])
    monkeypatch.setattr(vor_push, "_pruefstand_umgebung", lambda: aufrufe.append("url") or "probe")
    monkeypatch.setattr(vor_push, "pruefe_pruefstand", lambda url, base: aufrufe.append("stand") or True)
    monkeypatch.setattr(vor_push, "betroffene_tests", lambda base: pytest.fail("gezielte Auswahl im Vollmodus"))
    monkeypatch.setattr(vor_push, "alle_testdateien", lambda: ["tests/test_a.py", "tests/test_b.py"])
    monkeypatch.setattr(vor_push, "pruefe_register", lambda base: aufrufe.append("register") or [])
    monkeypatch.setattr(vor_push, "pruefe_tests", lambda dateien: aufrufe.append(dateien) or [])
    assert vor_push.main() == 0
    assert aufrufe == ["base", "konflikte", "url", "stand", "register", ["tests/test_a.py", "tests/test_b.py"]]


def test_vollmodus_ermittelt_nur_verfolgte_testdateien(monkeypatch, tmp_path):
    import subprocess
    monkeypatch.setattr(vor_push, "REPO", tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("")
    (tmp_path / "tests" / "test_untracked.py").write_text("")
    monkeypatch.setattr(vor_push.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, b"tests/test_a.py\0tests/helper.py\0"))
    assert vor_push.alle_testdateien() == ["tests/test_a.py"]


def test_die_register_aus_den_ci_befunden_sind_dabei():
    """Jeder Eintrag steht fuer eine CI-Runde, die schon einmal rot war."""
    namen = " ".join(name for name, _, _ in vor_push.REGISTER)
    for pflicht in ("Tabellenkatalog", "RLS-Inventar", "Pflichtstruktur", "Doc-Generatoren", "Improvement-Pipelines",
                    "Belegmasken-Versionen", "Maskenfamilien-Versionen", "Studio-Screen-Katalog"):
        assert pflicht in namen
    assert "tests/test_mask_endpoint_inventory.py" in vor_push.IMMER


def test_sperre_haelt_den_pruefstand_und_gibt_ihn_frei(tmp_path, monkeypatch):
    """24.11.2026: vor_push direkt aufgerufen baute den Pruefstand mitten in fremden Laeufen neu - jetzt gesperrt."""
    monkeypatch.setattr(vor_push, "SPERRE", tmp_path / "sperre.lock")
    monkeypatch.delenv("VALEO_PRUEFSTAND_SPERRE", raising=False)
    with vor_push._Sperre():
        assert vor_push.SPERRE.exists()
    assert not vor_push.SPERRE.exists()


def test_verwaiste_sperre_wird_uebernommen(tmp_path, monkeypatch):
    monkeypatch.setattr(vor_push, "SPERRE", tmp_path / "sperre.lock")
    monkeypatch.delenv("VALEO_PRUEFSTAND_SPERRE", raising=False)
    vor_push.SPERRE.write_text("999999999 anderswo")
    monkeypatch.setattr(vor_push, "_lebt", lambda pid: False)
    with vor_push._Sperre():
        assert vor_push.SPERRE.read_text().split()[0] != "999999999"


def test_vom_hook_gehaltene_sperre_wird_nicht_doppelt_genommen(tmp_path, monkeypatch):
    monkeypatch.setattr(vor_push, "SPERRE", tmp_path / "sperre.lock")
    monkeypatch.setenv("VALEO_PRUEFSTAND_SPERRE", "gehalten")
    vor_push.SPERRE.write_text("1 hook")
    with vor_push._Sperre():
        assert vor_push.SPERRE.read_text() == "1 hook"
    assert vor_push.SPERRE.exists()  # gehoert dem Hook


class _OhneSperre:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def _ruhige_kette(monkeypatch, argv):
    """main bis zum Ergebnis, ohne echte Datenbank, Sperre oder Register-Prozesse."""
    import sys
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setattr(vor_push, "_base_gueltig", lambda base: True)
    monkeypatch.setattr(vor_push, "konfliktdateien", lambda base: [])
    monkeypatch.setattr(vor_push, "_Sperre", _OhneSperre)
    monkeypatch.setattr(vor_push, "stelle_pruefstand_zurueck", lambda: None)


def test_preflight_laeuft_vor_register(monkeypatch):
    """Print-Preflight sitzt vor Pruefstand und Register-Schleife."""
    folge = []
    _ruhige_kette(monkeypatch, ["vor_push", "--ohne-tests"])
    monkeypatch.setattr(vor_push, "drucke_impact_preflight", lambda base: folge.append("preflight") or None)
    monkeypatch.setattr(vor_push, "_pruefstand_umgebung", lambda: folge.append("db") or "probe")
    monkeypatch.setattr(vor_push, "pruefe_pruefstand", lambda url, base: folge.append("stand") or True)
    monkeypatch.setattr(vor_push, "pruefe_register", lambda base: folge.append("register") or [])
    monkeypatch.setattr(vor_push, "pruefe_tests", lambda dateien: pytest.fail("Tests gestartet"))
    assert vor_push.main() == 0
    assert folge == ["preflight", "db", "stand", "register"]


def test_konflikt_ueberspringt_preflight(monkeypatch):
    import sys
    monkeypatch.setattr(sys, "argv", ["vor_push"])
    monkeypatch.setattr(vor_push, "_base_gueltig", lambda base: True)
    monkeypatch.setattr(vor_push, "konfliktdateien", lambda base: ["datei"])
    monkeypatch.setattr(vor_push, "drucke_impact_preflight", lambda base: pytest.fail("Preflight gestartet"))
    monkeypatch.setattr(vor_push, "_pruefstand_umgebung", lambda: pytest.fail("Datenbank gestartet"))
    assert vor_push.main() == 1


def test_preflight_ohne_db_sichtbar(monkeypatch, capsys):
    """Ohne TEST_DATABASE_URL bleibt die Impact-Liste sichtbar; Exit wie bisher."""
    _ruhige_kette(monkeypatch, ["vor_push"])
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.delenv("VOR_PUSH_SELECTIVE_REGISTERS", raising=False)
    monkeypatch.setattr(
        vor_push, "_geaenderte_dateien",
        lambda base: ({"app/api/v1/endpoints/self_billing.py"}, set()),
    )
    monkeypatch.setattr(vor_push, "pruefe_register", lambda base: pytest.fail("Register gestartet"))
    with pytest.raises(SystemExit) as fehler:
        vor_push.main()
    assert "TEST_DATABASE_URL" in str(fehler.value)
    assert "secret" not in str(fehler.value)
    ausgabe = capsys.readouterr().out
    assert "Architecture Impact Preflight" in ausgabe
    assert "api-router" in ausgabe
    assert "requires_db" in ausgabe


def test_fail_safe_unmapped(monkeypatch, capsys):
    """Unmapped structural bleibt bei gesetztem Flag die volle Registerliste."""
    import subprocess
    monkeypatch.setenv("VOR_PUSH_SELECTIVE_REGISTERS", "1")
    monkeypatch.setattr(
        vor_push, "_geaenderte_dateien",
        lambda base: ({"packages/frontend-web/src/lib/obscure_util.ts"}, set()),
    )
    assert vor_push.drucke_impact_preflight("origin/main") is None
    ausgabe = capsys.readouterr().out
    assert "unmapped_structural" in ausgabe
    assert "alle Register" in ausgabe
    monkeypatch.setattr(vor_push, "_REGISTER_FILTER", None)
    laeufe = []

    def fake_run(befehl, **_kwargs):
        if befehl[:1] != ["git"]:  # _bash fragt unter Windows git --exec-path - kein Register
            laeufe.append(befehl)
        return subprocess.CompletedProcess(befehl, 0, "", "")

    monkeypatch.setattr(vor_push, "_ausfuehren", lambda befehl, zeitgrenze: fake_run(befehl))
    assert vor_push.pruefe_register("origin/main") == []
    assert len(laeufe) == len(vor_push.REGISTER)


def test_map_fehler_ist_fail_safe(monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(vor_push.HIER))
    import architecture_impact_map as impact_map

    def kaputt(path=None):
        raise impact_map.ImpactMapError("Schema kaputt")

    monkeypatch.setattr(impact_map, "load_map", kaputt)
    monkeypatch.setenv("VOR_PUSH_SELECTIVE_REGISTERS", "1")
    assert vor_push.drucke_impact_preflight("origin/main") is None
    ausgabe = capsys.readouterr().out
    assert "Schema kaputt" in ausgabe
    assert "Fail-safe: alle Register." in ausgabe


def test_selective_standard_aus(monkeypatch, capsys):
    monkeypatch.delenv("VOR_PUSH_SELECTIVE_REGISTERS", raising=False)
    monkeypatch.setattr(
        vor_push, "_geaenderte_dateien",
        lambda base: ({"app/api/v1/endpoints/self_billing.py"}, set()),
    )
    assert vor_push.drucke_impact_preflight("origin/main") is None
    ausgabe = capsys.readouterr().out
    assert "api-router" in ausgabe
    assert "Selektive Register: aus (Standard). Alle Register." in ausgabe


@pytest.mark.parametrize("wert", ["", "0", "true", "yes", "on"])
def test_selective_nur_exakt_eins(monkeypatch, wert):
    monkeypatch.setenv("VOR_PUSH_SELECTIVE_REGISTERS", wert)
    monkeypatch.setattr(vor_push, "_geaenderte_dateien", lambda base: (set(), set()))
    assert vor_push.drucke_impact_preflight("origin/main") is None


def test_selective_flag_nur_gemappte_register(monkeypatch, capsys):
    """Mit Flag nur die Union der Map-Register, in REGISTER-Reihenfolge."""
    import subprocess
    monkeypatch.syspath_prepend(str(vor_push.HIER))
    from architecture_impact_map import match_paths

    pfad = "app/api/v1/endpoints/self_billing.py"
    monkeypatch.setenv("VOR_PUSH_SELECTIVE_REGISTERS", "1")
    monkeypatch.setattr(vor_push, "_geaenderte_dateien", lambda base: ({pfad}, set()))
    auswahl = vor_push.drucke_impact_preflight("origin/main")
    capsys.readouterr()
    bericht = match_paths([pfad])
    assert bericht.unmapped_structural is False
    erwartet = [name for name, _, _ in vor_push.REGISTER if name in set(bericht.register_ids)]
    assert auswahl == erwartet
    assert auswahl
    assert len(auswahl) < len(vor_push.REGISTER)
    assert "Docs-Governance" not in auswahl
    monkeypatch.setattr(vor_push, "_REGISTER_FILTER", auswahl)
    laeufe = []

    def fake_run(befehl, **_kwargs):
        if list(befehl)[:1] != ["git"]:  # _bash fragt unter Windows git --exec-path - kein Register
            laeufe.append(list(befehl))
        return subprocess.CompletedProcess(befehl, 0, "", "")

    monkeypatch.setattr(vor_push, "_ausfuehren", lambda befehl, zeitgrenze: fake_run(befehl))
    assert vor_push.pruefe_register("origin/main") == []
    assert len(laeufe) == len(auswahl)


def test_selective_leere_union(monkeypatch):
    monkeypatch.setenv("VOR_PUSH_SELECTIVE_REGISTERS", "1")
    monkeypatch.setattr(vor_push, "_geaenderte_dateien", lambda base: (set(), set()))
    assert vor_push.drucke_impact_preflight("origin/main") == []


def test_unbekanntes_register_ist_fail_safe(monkeypatch):
    monkeypatch.setenv("VOR_PUSH_SELECTIVE_REGISTERS", "1")
    assert vor_push._register_auswahl(["Gibt es nicht"], False) is None
    name = "Doc-Generatoren (OpenAPI, C4, Architektur-Index, MCP, Aktionsmatrix)"
    assert vor_push._register_auswahl([name], False) == [name]


def test_main_reicht_filter_an_register(monkeypatch):
    gesehen = {}

    def register(base):
        gesehen["filter"] = None if vor_push._REGISTER_FILTER is None else list(vor_push._REGISTER_FILTER)
        return ["Docs-Governance"]

    _ruhige_kette(monkeypatch, ["vor_push", "--ohne-tests"])
    monkeypatch.setattr(vor_push, "drucke_impact_preflight", lambda base: ["Docs-Governance"])
    monkeypatch.setattr(vor_push, "_pruefstand_umgebung", lambda: "probe")
    monkeypatch.setattr(vor_push, "pruefe_pruefstand", lambda url, base: True)
    monkeypatch.setattr(vor_push, "pruefe_register", register)
    assert vor_push.main() == 1
    assert gesehen["filter"] == ["Docs-Governance"]
    assert vor_push._REGISTER_FILTER == ["Docs-Governance"]


def test_ein_haengender_testblock_ist_rot_und_benannt(monkeypatch, capsys):
    """08.12.2026: ein Lauf hing ueber 80 Minuten ohne Ausgabe - ein haengender Block bricht ab und wird ROT."""
    import subprocess

    def haengt(befehl, zeitgrenze):
        assert zeitgrenze == vor_push.BLOCK_ZEITGRENZE
        raise subprocess.TimeoutExpired(befehl, zeitgrenze, output=b"tests/test_a.py .")

    monkeypatch.setattr(vor_push, "_ausfuehren", haengt)
    rot = vor_push.pruefe_tests(["tests/test_a.py"])
    assert len(rot) == 1 and "HAENGT" in rot[0] and "tests/test_a.py" in rot[0]
    assert "HAENGT" in capsys.readouterr().out


def test_zeitgrenzen_sind_gesetzt_und_nicht_abschaltbar():
    assert vor_push.BLOCK_ZEITGRENZE > 0 and vor_push.PRUEFUNG_ZEITGRENZE > 0


def test_zeitgrenze_beendet_den_ganzen_prozessbaum(tmp_path):
    """08.12.2026: ein Kindprozess hielt die Ausgabe offen - die Zeitgrenze griff nicht, der Lauf hing zwei Stunden.
    Jetzt endet der Aufruf nach der Grenze, und auch der Enkelprozess ist beendet."""
    import subprocess
    import sys
    import time

    pid_datei = tmp_path / "enkel.pid"
    skript = tmp_path / "haengt.py"
    skript.write_text(
        "import subprocess, sys, time\n"
        "enkel = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
        f"open(r'{pid_datei}', 'w').write(str(enkel.pid))\n"
        "print('laeuft', flush=True)\n"
        "time.sleep(120)\n")
    beginn = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired) as abbruch:
        vor_push._ausfuehren([sys.executable, str(skript)], 4)
    assert time.monotonic() - beginn < 60
    assert b"laeuft" in (abbruch.value.output or b"")
    time.sleep(1)
    assert not vor_push._lebt(int(pid_datei.read_text()))


def test_verlauf_schreibt_jede_zeile_sofort(tmp_path, monkeypatch):
    import io

    monkeypatch.setattr(vor_push, "VERLAUF", tmp_path / "verlauf.log")
    verlauf = vor_push._Verlauf(io.StringIO())
    verlauf.write("  [1] 5 passed\n")
    assert "[1] 5 passed" in (tmp_path / "verlauf.log").read_text(encoding="utf-8")
