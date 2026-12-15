"""CLI-Tests fuer Architecture Impact Preflight (ohne Postgres, Checks gemockt)."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "architecture_impact"

sys.path.insert(0, str(SCRIPTS))

import vor_push as _vor_push  # noqa: E402

_REGISTER_BEFORE_CLI = tuple(_vor_push.REGISTER)

import architecture_impact_preflight as cli  # noqa: E402
from architecture_impact_map import ImpactMapError, match_paths  # noqa: E402

_REGISTER_AFTER_CLI = tuple(_vor_push.REGISTER)

JSON_KEYS = ("classes", "generators", "register_ids", "requires_db", "unmapped_structural")
FIXTURE_NAMES = (
    "api_only.json",
    "service_stem.json",
    "migration.json",
    "rls_consumer.json",
    "rls_finance_steuerschluessel.json",
    "baseline_touch.json",
    "baseline_api_endpoint.json",
    "domain_prefixes_only.json",
    "multi_class.json",
    "unmapped_structural.json",
)


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _bind_diff(monkeypatch: pytest.MonkeyPatch, paths: list[str], *, deleted: list[str] | None = None) -> None:
    monkeypatch.setattr(cli, "_geaenderte_dateien", lambda base: (set(paths), set(deleted or [])))
    monkeypatch.setattr(cli, "_base_gueltig", lambda base: True)


def _ok_run(argv, **kwargs):
    return SimpleNamespace(returncode=0, stdout="ok", stderr="")


def test_cli_import_leaves_vor_push_register_unchanged():
    """Import der CLI darf REGISTER nicht veraendern. Der Wire bleibt ein Lazy-Import."""
    assert _REGISTER_BEFORE_CLI == _REGISTER_AFTER_CLI
    assert len(_vor_push.REGISTER) == len(_REGISTER_BEFORE_CLI)
    assert tuple(_vor_push.REGISTER) == _REGISTER_BEFORE_CLI
    quelle = Path(_vor_push.__file__).read_text(encoding="utf-8")
    for knoten in ast.parse(quelle).body:
        if isinstance(knoten, ast.Import):
            assert all(alias.name != "architecture_impact_preflight" for alias in knoten.names)
        if isinstance(knoten, ast.ImportFrom):
            assert knoten.module != "architecture_impact_preflight"


@pytest.mark.parametrize("fixture_name", FIXTURE_NAMES)
def test_monkeypatched_diff_matches_map(fixture_name: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    data = _fixture(fixture_name)
    _bind_diff(monkeypatch, data["paths"])
    code = cli.main(["--base", "origin/main", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    report = match_paths(data["paths"])
    assert [item["id"] for item in payload["classes"]] == report.class_ids
    assert payload["generators"] == report.generators
    assert payload["register_ids"] == report.register_ids
    assert payload["requires_db"] is report.requires_db
    assert payload["unmapped_structural"] is report.unmapped_structural
    for key in JSON_KEYS:
        assert key in payload


def test_print_lists_class_ids_and_generators(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    data = _fixture("api_only.json")
    _bind_diff(monkeypatch, data["paths"])
    code = cli.main(["--base", "origin/main", "--print"])
    assert code == 0
    out = capsys.readouterr().out
    assert "api-router" in out
    assert "python scripts/generate_openapi.py" in out
    assert "requires_db: nein" in out


def test_json_schema_keys(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    data = _fixture("service_stem.json")
    _bind_diff(monkeypatch, data["paths"])
    code = cli.main(["--base", "origin/main", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    for key in JSON_KEYS:
        assert key in payload
    assert isinstance(payload["classes"], list)
    assert isinstance(payload["generators"], list)
    assert isinstance(payload["register_ids"], list)
    assert isinstance(payload["requires_db"], bool)
    assert isinstance(payload["unmapped_structural"], bool)


def test_empty_diff_exits_zero_with_minimal_output(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    _bind_diff(monkeypatch, [])
    code = cli.main(["--base", "origin/main"])
    assert code == 0
    out = capsys.readouterr().out
    assert "Keine geaenderten Pfade" in out
    assert "Keine Impact-Klassen." in out
    assert "DB-Pflichten: keine." in out
    assert "unmapped_structural: nein" in out


def test_deleted_paths_are_matched(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    path = "app/api/v1/endpoints/self_billing.py"
    _bind_diff(monkeypatch, [], deleted=[path])
    code = cli.main(["--base", "origin/main", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert "api-router" in [item["id"] for item in payload["classes"]]
    assert payload["deleted_paths"] == [path]


def test_check_dbfree_green(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    data = _fixture("api_only.json")
    _bind_diff(monkeypatch, data["paths"])
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(cli, "_run_check", _ok_run)
    code = cli.main(["--base", "origin/main", "--check-dbfree", "--print"])
    assert code == 0
    out = capsys.readouterr().out
    assert "OK" in out
    assert "DB-freie Checks: gruen." in out


def test_check_dbfree_red_exits_1(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    data = _fixture("api_only.json")
    _bind_diff(monkeypatch, data["paths"])

    def fake_run(argv, **kwargs):
        return SimpleNamespace(returncode=1, stdout="", stderr="drift")

    monkeypatch.setattr(cli, "_run_check", fake_run)
    code = cli.main(["--base", "origin/main", "--check-dbfree", "--json"])
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["checks_green"] is False
    assert any(item["returncode"] == 1 for item in payload["checks"])


def test_invalid_base_exits_before_checks(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    def boom(*args, **kwargs):
        raise AssertionError(f"Check gestartet: {args}")

    monkeypatch.setattr(cli, "_run_check", boom)
    code = cli.main(["--base", "origin/no-such-preflight-base", "--check-dbfree", "--json"])
    assert code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "ungueltige Vergleichsbasis" in captured.err


def test_broken_map_exits_2_before_checks(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    def boom(*args, **kwargs):
        raise AssertionError("Check gestartet")

    monkeypatch.setattr(cli, "_base_gueltig", lambda base: True)
    monkeypatch.setattr(cli, "_run_check", boom)

    def bad(*args, **kwargs):
        raise ImpactMapError("kaputt")

    monkeypatch.setattr(cli, "load_map", bad)
    code = cli.main(["--base", "origin/main", "--check-dbfree"])
    assert code == 2
    assert "kaputt" in capsys.readouterr().err


def test_migration_requires_db_without_table_catalog(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    data = _fixture("migration.json")
    _bind_diff(monkeypatch, data["paths"])
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    called: list[list[str]] = []

    def fake_run(argv, **kwargs):
        called.append(list(argv))
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(cli, "_run_check", fake_run)
    code = cli.main(["--base", "origin/main", "--json", "--check-dbfree"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["requires_db"] is True
    duty = next(item for item in payload["db_obligations"] if item["class_id"] == "migration-schema")
    assert duty["green"] is False
    assert duty["executed"] is False
    assert any("generate_table_catalog.py" in cmd for cmd in duty["commands"])
    joined = " ".join(" ".join(argv) for argv in called)
    assert "generate_table_catalog" not in joined
    assert "rls_inventory.py" not in joined
    assert "generate_code_inventories.py" in joined


def test_check_output_redacts_urls(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    _bind_diff(monkeypatch, ["alembic/versions/self_billing_m3.py"])

    def fake_run(argv, **kwargs):
        return SimpleNamespace(returncode=1, stdout="postgresql://user:secret@db.internal/valeo\n", stderr="")

    monkeypatch.setattr(cli, "_run_check", fake_run)
    code = cli.main(["--base", "origin/main", "--check-dbfree", "--print"])
    assert code == 1
    captured = capsys.readouterr()
    blob = captured.out + captured.err
    assert "secret" not in blob
    assert "postgresql://" not in blob
    assert "[redacted]" in captured.out


def test_check_timeout_exits_1(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    _bind_diff(monkeypatch, ["config/architecture-domain-prefixes.yaml"])

    def fake_run(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd=argv, timeout=kwargs.get("timeout", 1), output=b"", stderr=b"")

    monkeypatch.setattr(cli, "_run_check", fake_run)
    code = cli.main(["--base", "origin/main", "--check-dbfree", "--print"])
    assert code == 1
    out = capsys.readouterr().out
    assert "Timeout" in out
    assert "ROT" in out


def test_python_rewritten_and_timeout_passed(monkeypatch: pytest.MonkeyPatch):
    seen: dict = {}

    def fake_run(argv, **kwargs):
        seen["argv"] = list(argv)
        seen["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    results = cli.run_dbfree_checks(["python scripts/generate_openapi.py --check"])
    assert results[0].returncode == 0
    assert seen["argv"][0] == sys.executable
    assert seen["argv"][1:] == ["scripts/generate_openapi.py", "--check"]
    assert seen["kwargs"]["timeout"] == cli.CHECK_TIMEOUT_S
    assert seen["kwargs"]["cwd"] == cli.REPO
    assert seen["kwargs"].get("shell") is not True


def test_print_and_json_are_exclusive():
    with pytest.raises(SystemExit) as exc:
        cli.main(["--print", "--json"])
    assert exc.value.code == 2


def test_no_database_url_for_print_and_check(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    data = _fixture("rls_consumer.json")
    _bind_diff(monkeypatch, data["paths"])
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    code = cli.main(["--base", "origin/main", "--print"])
    assert code == 0
    capsys.readouterr()
    monkeypatch.setattr(cli, "_run_check", _ok_run)
    code = cli.main(["--base", "origin/main", "--check-dbfree", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert "checks" in payload


def test_live_print_against_origin_main_exits_zero(capsys: pytest.CaptureFixture[str]):
    """Echter Diff, ohne Checks. Leer nur bei sauberem Baum; Exit bleibt 0."""
    if not cli._base_gueltig("origin/main"):
        pytest.skip("origin/main nicht verfuegbar")
    code = cli.main(["--base", "origin/main", "--print"])
    assert code == 0
    out = capsys.readouterr().out
    assert "Architecture Impact Preflight" in out
    assert "DB-Pflichten" in out
