"""Gemeinsamer Pruefstand (Nutzervorgabe 08.12.2026): Abgleich mit dem Branch, fremde Migrationen, Schutz, Sperre."""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

WURZEL = Path(__file__).resolve().parents[1]


def _modul(name):
    import sys

    sys.path.insert(0, str(WURZEL / "scripts"))
    spec = importlib.util.spec_from_file_location(name, WURZEL / "scripts" / f"{name}.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


pruefstand = _modul("pruefstand")
import pruefstand_sperre as sperre  # noqa: E402 - dasselbe Modul, das pruefstand.main importiert

GRAPH = {"a": (), "b": ("a",), "c": ("b",), "x": ("b",)}  # Branch: a -> b -> c; fremder Zweig b -> x


@pytest.mark.parametrize(("aktuell", "aktion"), [
    ("c", "keine"), ("b", "upgrade"), (None, "upgrade"), ("y", "fremd"), ("x", "seitwaerts")])
def test_plan_je_ausgangslage(monkeypatch, aktuell, aktion):
    monkeypatch.setattr(pruefstand, "_graph", lambda wurzel, zusatz=None: {k: v for k, v in GRAPH.items() if k != "x"}
                        if aktuell != "x" else GRAPH)
    if aktuell == "x":  # bekannte Abzweigung: x ist im Graphen, aber weder Vorfahr noch Nachfahr des Kopfes
        monkeypatch.setattr(pruefstand, "koepfe", lambda graph: ["c"])
    assert pruefstand.plan(WURZEL, aktuell)["aktion"] == aktion


def test_plan_ruecksprung_wenn_der_branch_hinter_dem_pruefstand_liegt(monkeypatch):
    monkeypatch.setattr(pruefstand, "_graph", lambda wurzel, zusatz=None: {"a": (), "b": ("a",)})
    monkeypatch.setattr(pruefstand, "koepfe", lambda graph: ["a"])
    assert pruefstand.plan(WURZEL, "b")["aktion"] == "downgrade"


def test_mehrere_koepfe_werden_nicht_geraten(monkeypatch):
    monkeypatch.setattr(pruefstand, "_graph", lambda wurzel, zusatz=None: {"a": (), "b": (), })
    with pytest.raises(pruefstand.PruefstandFehler, match="Koepfe"):
        pruefstand.plan(WURZEL, "a")


@pytest.mark.parametrize("datenbank", ["valeo_neuro_erp", "produktion", "valeo_probe_kopie", "test_irgendwas"])
def test_nur_der_benannte_pruefstand_wird_veraendert(datenbank):
    with pytest.raises(pruefstand.PruefstandFehler, match="valeo_probe"):
        pruefstand.pruefe_ziel(f"postgresql://u:p@127.0.0.1:5432/{datenbank}")
    with pytest.raises(pruefstand.PruefstandFehler):
        pruefstand.neu_aufbauen(WURZEL, f"postgresql://u:p@127.0.0.1:5432/{datenbank}")


def test_fremde_migration_kommt_aus_der_git_geschichte_auch_wenn_geloescht(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True, stderr=subprocess.PIPE)

    git("-c", "init.templateDir=", "init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    versionen = tmp_path / "alembic" / "versions"
    versionen.mkdir(parents=True)
    (versionen / "basis.py").write_text('revision = "basis"\ndown_revision = None\n')
    (versionen / "fremd_1.py").write_text('revision: str = "fremd_1"\ndown_revision = "basis"\n')
    (versionen / "fremd_2.py").write_text('revision = "fremd_2"\ndown_revision = ("fremd_1",)\n')
    git("add", ".")
    git("commit", "-qm", "fremder Zweig")
    (versionen / "fremd_1.py").unlink()  # spaeter verschoben/geloescht - der juengste Commit kennt sie nicht mehr
    (versionen / "fremd_2.py").unlink()
    git("add", "-A")
    git("commit", "-qm", "entfernt")
    ziel = tmp_path / "geholt"
    ziel.mkdir()
    geholt = pruefstand.fremde_migrationen(tmp_path, "fremd_2", {"basis"}, ziel)
    assert sorted(geholt) == ["fremd_1", "fremd_2"]
    assert sorted(p.name for p in ziel.iterdir()) == ["fremd_1.py", "fremd_2.py"]
    with pytest.raises(pruefstand.PruefstandFehler, match="kein sicherer Rueckweg"):
        pruefstand.fremde_migrationen(tmp_path, "gibt_es_nicht", {"basis"}, ziel)


def test_fremde_migration_in_aktueller_fassung_auch_wenn_nur_der_rueckweg_korrigiert_wurde(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True, stderr=subprocess.PIPE)

    git("-c", "init.templateDir=", "init", "-q", "-b", "haupt")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    versionen = tmp_path / "alembic" / "versions"
    versionen.mkdir(parents=True)
    (versionen / "basis.py").write_text('revision = "basis"\ndown_revision = None\n')
    git("add", ".")
    git("commit", "-qm", "basis")
    git("checkout", "-q", "-b", "fremd")
    datei = versionen / "fremd_1.py"
    datei.write_text('revision = "fremd_1"\ndown_revision = "basis"\n# rueckweg alt\n')
    git("add", ".")
    git("commit", "-qm", "fremde Migration")
    datei.write_text('revision = "fremd_1"\ndown_revision = "basis"\n# rueckweg korrigiert\n')
    git("commit", "-qam", "nur der Rueckweg")  # Kennung unveraendert: log -S findet diesen Commit nicht
    git("checkout", "-q", "haupt")
    ziel = tmp_path / "geholt"
    ziel.mkdir()
    assert pruefstand.fremde_migrationen(tmp_path, "fremd_1", {"basis"}, ziel) == ["fremd_1"]
    assert "rueckweg korrigiert" in (ziel / "fremd_1.py").read_text()


def test_run_haelt_die_sperre_und_gibt_sie_frei(tmp_path, monkeypatch):
    datei = tmp_path / "sperre.lock"
    monkeypatch.setattr(sperre, "SPERRE", datei)
    monkeypatch.delenv("VALEO_PRUEFSTAND_SPERRE", raising=False)
    gesehen = {}

    def lauf(befehl, cwd, env, check):
        gesehen.update(sperre=datei.exists(), env=env.get("VALEO_PRUEFSTAND_SPERRE"), befehl=befehl)
        return subprocess.CompletedProcess(befehl, 0)

    monkeypatch.setattr(pruefstand, "sync", lambda *a, **k: "kopf")
    monkeypatch.setattr(pruefstand.subprocess, "run", lauf)
    original = sperre.Sperre

    class TestSperre(original):
        def __init__(self, wer, **k):
            super().__init__(wer, datei=datei, **k)

    monkeypatch.setattr(sperre, "Sperre", TestSperre)
    assert pruefstand.main(["run", "--", "python", "-V"]) == 0
    assert gesehen == {"sperre": True, "env": "gehalten", "befehl": ["python", "-V"]}
    assert not datei.exists()  # freigegeben


def test_verwaiste_sperre_wird_uebernommen_und_freigegeben(tmp_path, monkeypatch):
    monkeypatch.delenv("VALEO_PRUEFSTAND_SPERRE", raising=False)  # auch wenn der Hook die Sperre schon haelt
    datei = tmp_path / "sperre.lock"
    datei.write_text("999999999 abgestuerzt")
    with sperre.Sperre("test", datei=datei, pruefe=lambda pid: False):
        assert datei.read_text().split()[1] == "test"
    assert not datei.exists()


def test_innere_aufrufe_sperren_nicht_doppelt(tmp_path, monkeypatch):
    datei = tmp_path / "sperre.lock"
    monkeypatch.setenv("VALEO_PRUEFSTAND_SPERRE", "gehalten")
    with sperre.Sperre("innen", datei=datei):
        assert not datei.exists()
