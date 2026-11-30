#!/usr/bin/env python3
"""Architecture Impact Preflight — CLI (P2).

Diff gegen die Merge-Basis (``base...HEAD`` plus Working Tree, dieselbe
Semantik wie ``vor_push._geaenderte_dateien``) auf die Impact-Map abbilden.

    python scripts/architecture_impact_preflight.py --base origin/main
    python scripts/architecture_impact_preflight.py --base origin/main --json
    python scripts/architecture_impact_preflight.py --base origin/main --check-dbfree

``--check-dbfree`` fuehrt nur die ``checks_dbfree`` der getroffenen Klassen aus
(dedupliziert, Reihenfolge der Map). Kein ``check_all_doc_generators.sh``,
solange der Befehl nicht selbst in ``checks_dbfree`` steht. Timeout je Check:
``CHECK_TIMEOUT_S`` (600s). DB-pflichtige Generatoren (z. B.
``generate_table_catalog.py``) werden nur gelistet, nie ausgefuehrt und nie
als gruen gewertet.

Exit: 0 Druck/JSON bzw. alle DB-freien Checks gruen; 1 ein DB-freier Check rot
oder Timeout; 2 Basis oder Map ungueltig. Kein vor_push-Wire (P3).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import asdict, dataclass
from typing import Any, Sequence

from architecture_impact_map import ImpactMapError, load_map, match_paths
from vor_push import REPO, _base_gueltig, _geaenderte_dateien

# Je DB-freiem Check. Bewusst endlich, damit ein haengender Generator den
# Agenten nicht blockiert. Kein volles check_all bei schmalem Map-Treffer.
CHECK_TIMEOUT_S = 600

_SECRET = re.compile(
    r"(?ix)(?:[a-z][a-z0-9+.-]*://\S+|(?:password|passwd|pwd|secret|token|api[_-]?key)\s*[=:]\s*\S+)"
)


@dataclass
class CheckResult:
    command: str
    returncode: int
    timed_out: bool
    tail: str


def _normalize(path: str) -> str:
    return str(path).replace("\\", "/").lstrip("./")


def _redact(text: str) -> str:
    return _SECRET.sub("[redacted]", text)


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


def _tail(stdout: str, stderr: str, limit: int = 8) -> str:
    rows = [row for row in (stdout + "\n" + stderr).splitlines() if row.strip()]
    clipped = rows[-limit:]
    return "\n".join(row[:500] for row in clipped)


def _argv(command: str) -> list[str]:
    parts = shlex.split(command, posix=(os.name != "nt"))
    if not parts:
        raise ValueError("leerer Check")
    if parts[0] == "python":
        parts[0] = sys.executable
    elif parts[0] == "bash":
        from vor_push import _bash

        parts[0] = _bash()
    return parts


def db_obligations(report_classes: Sequence[Any]) -> list[dict[str, Any]]:
    """DB-Pflichten sichtbar machen, ohne sie auszufuehren oder als gruen zu markieren."""
    items: list[dict[str, Any]] = []
    for cls in report_classes:
        if not cls.requires_db:
            continue
        dbfree = set(cls.checks_dbfree)
        commands = [cmd for cmd in cls.generators if cmd not in dbfree]
        items.append(
            {
                "class_id": cls.id,
                "commands": commands,
                "register_ids": list(cls.register_ids),
                "hints": list(cls.hints),
                "executed": False,
                "green": False,
                "note": "DB-pflichtig: nicht ausgefuehrt und nicht als gruen gewertet",
            }
        )
    return items


def _run_check(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """Ein DB-freier Check. Git-Aufrufe von vor_push laufen nicht hier durch."""
    return subprocess.run(
        argv,
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
        errors="replace",
        timeout=CHECK_TIMEOUT_S,
    )


def run_dbfree_checks(commands: Sequence[str]) -> list[CheckResult]:
    """Nur die uebergebenen DB-freien Checks. Schreibt keine Generator-Artefakte."""
    results: list[CheckResult] = []
    for command in commands:
        try:
            argv = _argv(command)
        except ValueError as exc:
            results.append(CheckResult(command, 2, False, _redact(str(exc))))
            continue
        try:
            lauf = _run_check(argv)
        except subprocess.TimeoutExpired as exc:
            tail = _redact(_tail(_as_text(exc.stdout), _as_text(exc.stderr)))
            note = f"Timeout nach {CHECK_TIMEOUT_S}s"
            results.append(CheckResult(command, 124, True, note if not tail else f"{note}\n{tail}"))
            continue
        except OSError as exc:
            results.append(CheckResult(command, 127, False, _redact(f"{type(exc).__name__}: {exc}")))
            continue
        results.append(
            CheckResult(command, lauf.returncode, False, _redact(_tail(lauf.stdout or "", lauf.stderr or "")))
        )
    return results


def _changed(base: str) -> tuple[list[str], list[str]]:
    vorhanden, entfernt = _geaenderte_dateien(base)
    return sorted(_normalize(p) for p in vorhanden), sorted(_normalize(p) for p in entfernt)


def build_payload(
    base: str,
    vorhanden: Sequence[str],
    entfernt: Sequence[str],
    report: Any,
    checks: list[CheckResult] | None,
) -> dict[str, Any]:
    payload = report.to_dict()
    payload["base"] = base
    payload["present_paths"] = list(vorhanden)
    payload["deleted_paths"] = list(entfernt)
    payload["db_obligations"] = db_obligations(report.classes)
    if checks is not None:
        payload["checks"] = [asdict(item) for item in checks]
        payload["checks_green"] = all(item.returncode == 0 for item in checks)
    return payload


def render_print(payload: dict[str, Any]) -> str:
    lines = [
        "=== Architecture Impact Preflight",
        f"Basis: {payload['base']}",
        "Diff: base...HEAD plus Working Tree (vor_push._geaenderte_dateien)",
        f"Pfade: {len(payload['present_paths'])} vorhanden, {len(payload['deleted_paths'])} entfernt",
    ]
    if not payload["present_paths"] and not payload["deleted_paths"]:
        lines.append("Keine geaenderten Pfade (Working Tree + base...HEAD).")
    classes = payload["classes"]
    if not classes:
        lines.append("Keine Impact-Klassen.")
    else:
        lines.append(f"Klassen ({len(classes)}):")
        matched = payload.get("matched_paths") or {}
        for cls in classes:
            lines.append(f"- {cls['id']}")
            lines.append(f"    {cls['description']}")
            paths = matched.get(cls["id"]) or []
            if paths:
                lines.append("    Pfade: " + ", ".join(paths))
            if cls.get("register_ids"):
                lines.append("    Register: " + "; ".join(cls["register_ids"]))
            lines.append("    Generator-Abhilfe:")
            generators = list(cls.get("generators") or [])
            if generators:
                lines.extend(f"      {cmd}" for cmd in generators)
            else:
                lines.append("      (keine)")
            lines.append("    DB-freie Checks:")
            dbfree = list(cls.get("checks_dbfree") or [])
            if dbfree:
                lines.extend(f"      {cmd}" for cmd in dbfree)
            else:
                lines.append("      (keine)")
            lines.append("    requires_db: " + ("ja" if cls.get("requires_db") else "nein"))
            if cls.get("hints"):
                lines.append("    Hinweise: " + " | ".join(cls["hints"]))
    lines.append("requires_db: " + ("ja" if payload["requires_db"] else "nein"))
    obligations = payload["db_obligations"]
    if not obligations:
        lines.append("DB-Pflichten: keine.")
    else:
        lines.append("DB-Pflichten (nicht ausgefuehrt, nicht gruen):")
        for item in obligations:
            lines.append(f"- {item['class_id']}")
            for cmd in item["commands"]:
                lines.append(f"    {cmd}")
            if item.get("hints"):
                lines.append("    Hinweise: " + " | ".join(item["hints"]))
            lines.append(f"    {item['note']}")
    if payload["unmapped_structural"]:
        lines.append("WARNUNG unmapped_structural:")
        for path in payload.get("unmapped_paths") or []:
            lines.append(f"  - {path}")
    else:
        lines.append("unmapped_structural: nein")
    if "checks" in payload:
        lines.append("DB-freie Checks (Ausfuehrung):")
        if not payload["checks"]:
            lines.append("  (keine Checks fuer die getroffenen Klassen)")
        for check in payload["checks"]:
            mark = "OK" if check["returncode"] == 0 else "ROT"
            extra = " Timeout" if check["timed_out"] else ""
            lines.append(f"  {mark}  {check['command']} (Exit {check['returncode']}){extra}")
            if check.get("tail"):
                lines.extend(f"        {row}" for row in str(check["tail"]).splitlines())
        if payload.get("checks_green"):
            lines.append("DB-freie Checks: gruen.")
        else:
            lines.append("DB-freie Checks: rot.")
        if obligations:
            lines.append("DB-Pflichten bleiben unbestaetigt (nicht gruen).")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Architecture Impact Preflight: Diff auf Generatorpflichten abbilden (kein vor_push-Wire)."
    )
    parser.add_argument("--base", default="origin/main", help="Merge-Basis (Default: origin/main)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print", dest="print_mode", action="store_true", help="Menschenlesbare Ausgabe (Default)")
    mode.add_argument("--json", dest="json_mode", action="store_true", help="ImpactReport als JSON")
    parser.add_argument(
        "--check-dbfree",
        action="store_true",
        help="Nur checks_dbfree der getroffenen Klassen ausfuehren; DB-Pflichten nur listen",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(errors="replace")
            except (OSError, ValueError):
                pass

    if not _base_gueltig(args.base):
        print(f"FEHLER: ungueltige Vergleichsbasis {args.base!r}.", file=sys.stderr)
        return 2
    try:
        impact_map = load_map()
    except ImpactMapError as exc:
        print(f"FEHLER: {exc}", file=sys.stderr)
        return 2

    vorhanden, entfernt = _changed(args.base)
    seen: set[str] = set()
    paths: list[str] = []
    for path in [*vorhanden, *entfernt]:
        if path not in seen:
            seen.add(path)
            paths.append(path)
    report = match_paths(paths, impact_map)
    checks = run_dbfree_checks(report.checks_dbfree) if args.check_dbfree else None
    payload = build_payload(args.base, vorhanden, entfernt, report, checks)
    if args.json_mode:
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    else:
        sys.stdout.write(render_print(payload))
    if checks is not None and any(item.returncode != 0 for item in checks):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
