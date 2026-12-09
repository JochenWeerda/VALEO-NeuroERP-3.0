#!/usr/bin/env python3
"""Gemeinsamer Pruefstand ``valeo_probe``: Status, Schema-Abgleich mit dem Branch und gesperrte Testlaeufe.

Architekturentscheidung (Nutzer 08.12.2026, CLAUDE.md „Pruefstand-Datenbank“): **eine** Pruefstanddatenbank fuer alle
Arbeitsbaeume, Branches und Agenten - keine Datenbank, kein Container, kein Volume je Branch. Konflikte unterschiedlicher
Alembic-Staende loest dieses Werkzeug innerhalb dieser Architektur:

* ``status``  - Revision des Pruefstands, Kopf des Branches, Halter der Sperre (nur lesend, ohne Sperre).
* ``sync``    - unter der gemeinsamen Sperre (``pruefstand_sperre.py``) auf den Kopf des Branches bringen:
  Revision bekannt -> ``upgrade``/``downgrade``; Revision **fremd** (Migration eines anderen Branches) -> deren Dateien
  aus Git (alle lokalen und entfernten Refs) in ein Temp-Verzeichnis, ueber ``version_locations`` bis zum gemeinsamen
  Vorfahren zurueck, dann auf den Kopf. Geht das nicht, mit ``--neuaufbau`` kontrollierter Neuaufbau - nur fuer die
  eindeutig benannte Datenbank ``valeo_probe``.
* ``run -- <befehl>`` - Sperre halten, abgleichen, Befehl ausfuehren (z. B. ``python -m pytest tests/...``), Sperre
  freigeben - auch bei Fehler oder Abbruch (verwaiste Sperren uebernimmt der naechste Halter).

Datenbankunabhaengige Tests brauchen weder Sperre noch Abgleich und laufen parallel. Produktive Datenbanken sind
ausgeschlossen: jede schreibende Aktion verlangt den Datenbanknamen ``valeo_probe``.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

HIER = Path(__file__).resolve().parent
WURZEL = Path(os.environ.get("VOR_PUSH_REPO") or HIER.parent).resolve()
STANDARD_URL = "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe"
NAME = "valeo_probe"
VORGAENGER = re.compile(r"""^down_revision\s*(?::[^=]+)?=\s*(.+)$""", re.M)

sys.path.insert(0, str(HIER))


class PruefstandFehler(RuntimeError):
    pass


def url() -> str:
    return os.environ.get("TEST_DATABASE_URL") or STANDARD_URL


def pruefe_ziel(adresse: str) -> None:
    """Nur der eindeutig benannte Pruefstand - nie Entwicklungs- oder Produktivdatenbank."""
    from sqlalchemy.engine import make_url

    if (make_url(adresse).database or "") != NAME:
        raise PruefstandFehler(f"Nur die Pruefstanddatenbank {NAME} wird veraendert - nicht "
                               f"{make_url(adresse).database!r}.")


def revision(adresse: str) -> Optional[str]:
    from sqlalchemy import create_engine, text

    engine = create_engine(adresse, connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as c:
            zeilen = c.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
    finally:
        engine.dispose()
    if len(zeilen) > 1:
        raise PruefstandFehler(f"Pruefstand hat mehrere Revisionen: {zeilen}")
    return zeilen[0] if zeilen else None


def _versionen(wurzel: Path) -> Path:
    return wurzel / "alembic" / "versions"


def _graph(wurzel: Path, zusatz: Optional[Path] = None) -> dict[str, tuple[str, ...]]:
    """Revision -> Vorgaenger ueber Alembics eigenes ``ScriptDirectory`` (alle Schreibweisen der Dateien)."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    konfig = Config(str(wurzel / "alembic.ini"))
    konfig.set_main_option("script_location", str(wurzel / "alembic"))
    konfig.set_main_option("version_path_separator", "os")
    konfig.set_main_option("version_locations",
                           str(_versionen(wurzel)) + (os.pathsep + str(zusatz) if zusatz else ""))
    graph: dict[str, tuple[str, ...]] = {}
    for skript in ScriptDirectory.from_config(konfig).walk_revisions():
        vor = skript.down_revision
        graph[skript.revision] = tuple(vor) if isinstance(vor, (tuple, list)) else ((vor,) if vor else ())
    return graph


def koepfe(graph: dict[str, tuple[str, ...]]) -> list[str]:
    vorgaenger = {v for vs in graph.values() for v in vs}
    return sorted(r for r in graph if r not in vorgaenger)


def vorfahren(graph: dict[str, tuple[str, ...]], rev: str) -> set[str]:
    gesehen, offen = set(), [rev]
    while offen:
        r = offen.pop()
        if r in gesehen:
            continue
        gesehen.add(r)
        offen.extend(graph.get(r, ()))
    return gesehen


def _git(wurzel: Path, *argumente: str) -> str:
    return subprocess.run(["git", *argumente], cwd=wurzel, capture_output=True, text=True, errors="replace",
                          check=False).stdout


def fremde_migrationen(wurzel: Path, rev: str, bekannt: set[str], ziel: Path) -> list[str]:
    """Holt die Migrationsdateien der fremden Revision ``rev`` und ihrer fremden Vorgaenger aus Git nach ``ziel``."""
    geholt: list[str] = []
    offen = [rev]
    while offen:
        r = offen.pop()
        if r in bekannt or r in geholt:
            continue
        # Zuerst die Spitzen aller Branches (juengste zuerst): dort steht die aktuelle Fassung - auch wenn ein spaeterer
        # Commit nur den Rueckweg korrigiert hat. ``log -S`` findet nur Commits, die die Anzahl der Kennung aendern, und
        # lieferte am 08.12.2026 die alte Fassung mit fehlerhaftem downgrade (Tabelle ohne RLS zurueck). Danach die
        # Geschichte: der juengste Commit kann die Datei geloescht haben (verschobene Migration).
        spitzen = _git(wurzel, "for-each-ref", "--sort=-committerdate", "--format=%(objectname)",
                       "refs/heads", "refs/remotes").split()
        geschichte = _git(wurzel, "log", "--all", "--format=%H", "-S", r, "--", "alembic/versions").split()
        commit, treffer = "", []
        for kandidat in dict.fromkeys(spitzen + geschichte):
            treffer = [z for z in _git(wurzel, "grep", "-l", "-E",
                                       f"""^revision\s*(:[^=]*)?=\s*['"]{re.escape(r)}['"]""",
                                       kandidat, "--", "alembic/versions").splitlines() if z.strip()]
            if treffer:
                commit = kandidat
                break
        if not treffer:
            raise PruefstandFehler(f"Migration {r} ist in keinem Git-Ref zu finden - kein sicherer Rueckweg.")
        pfad = treffer[0].split(":", 1)[1]
        quelle = _git(wurzel, "show", f"{commit}:{pfad}")
        (ziel / Path(pfad).name).write_text(quelle, encoding="utf-8")
        geholt.append(r)
        vor = VORGAENGER.search(quelle)
        offen.extend(re.findall(r"""['"]([^'"]+)['"]""", vor.group(1)) if vor else [])
    return geholt


def _alembic(wurzel: Path, adresse: str, befehl: str, ziel: str, zusatz: Optional[Path] = None) -> None:
    """``alembic upgrade|downgrade <ziel>`` im Arbeitsbaum, optional mit zusaetzlichem Migrationsverzeichnis."""
    orte = str(_versionen(wurzel)) + (os.pathsep + str(zusatz) if zusatz else "")
    code = ("from alembic.config import Config\nfrom alembic import command\n"
            "c = Config('alembic.ini')\n"
            f"c.set_main_option('version_path_separator', 'os')\nc.set_main_option('version_locations', {orte!r})\n"
            f"command.{befehl}(c, {ziel!r})\n")
    env = dict(os.environ, DATABASE_URL=adresse, TEST_DATABASE_URL=adresse,
               PGAPPNAME=os.environ.get("PGAPPNAME", "agent:pruefstand"))
    lauf = subprocess.run([sys.executable, "-c", code], cwd=wurzel, env=env, capture_output=True, text=True,
                          errors="replace", check=False)
    if lauf.returncode != 0:
        letzte = [z for z in (lauf.stdout + lauf.stderr).splitlines() if z.strip()][-3:]
        raise PruefstandFehler(f"alembic {befehl} {ziel} gescheitert: {' | '.join(letzte)}")


def plan(wurzel: Path, aktuell: Optional[str]) -> dict:
    graph = _graph(wurzel)
    kopf = koepfe(graph)
    if len(kopf) != 1:
        raise PruefstandFehler(f"Branch hat {len(kopf)} Alembic-Koepfe: {kopf}")
    kopf_rev = kopf[0]
    if aktuell == kopf_rev:
        return {"aktion": "keine", "kopf": kopf_rev}
    if aktuell is None:
        return {"aktion": "upgrade", "kopf": kopf_rev}
    if aktuell in graph:
        if aktuell in vorfahren(graph, kopf_rev):
            return {"aktion": "upgrade", "kopf": kopf_rev}
        if kopf_rev in vorfahren(graph, aktuell):
            return {"aktion": "downgrade", "kopf": kopf_rev}
        return {"aktion": "seitwaerts", "kopf": kopf_rev}  # bekannte, aber abzweigende Revision
    return {"aktion": "fremd", "kopf": kopf_rev}


def sync(wurzel: Path = WURZEL, adresse: Optional[str] = None, *, neuaufbau: bool = False, melden=print) -> str:
    """Bringt den Pruefstand auf den Kopf des Branches (Sperre haelt der Aufrufer). Liefert die neue Revision."""
    adresse = adresse or url()
    pruefe_ziel(adresse)
    aktuell = revision(adresse)
    schritt = plan(wurzel, aktuell)
    kopf = schritt["kopf"]
    try:
        if schritt["aktion"] == "upgrade":
            _alembic(wurzel, adresse, "upgrade", kopf)
        elif schritt["aktion"] == "downgrade":
            _alembic(wurzel, adresse, "downgrade", kopf)
        elif schritt["aktion"] in ("fremd", "seitwaerts"):
            graph = _graph(wurzel)
            with tempfile.TemporaryDirectory(prefix="pruefstand-") as tmp:
                zusatz = Path(tmp)
                if schritt["aktion"] == "fremd":
                    geholt = fremde_migrationen(wurzel, aktuell, set(graph), zusatz)
                    melden(f"  fremde Migration(en) aus Git: {', '.join(geholt)}")
                gesamt = _graph(wurzel, zusatz)
                gemeinsam = vorfahren(gesamt, aktuell) & vorfahren(graph, kopf)
                basis = next((r for r in _topologisch(gesamt, aktuell) if r in gemeinsam), None)
                if basis is None:
                    raise PruefstandFehler("Kein gemeinsamer Vorfahr - kein sicherer Rueckweg.")
                _alembic(wurzel, adresse, "downgrade", basis, zusatz)
            _alembic(wurzel, adresse, "upgrade", kopf)
    except PruefstandFehler as fehler:
        if not neuaufbau:
            raise PruefstandFehler(f"{fehler} - mit --neuaufbau wird {NAME} kontrolliert neu aufgebaut.") from fehler
        melden(f"  {fehler}\n  Neuaufbau von {NAME} ...")
        neu_aufbauen(wurzel, adresse)
    neu = revision(adresse)
    if neu != kopf:
        raise PruefstandFehler(f"Pruefstand steht auf {neu}, erwartet {kopf}.")
    return neu


def _topologisch(graph: dict[str, tuple[str, ...]], start: str) -> list[str]:
    """Vorfahren von ``start`` in Abstiegsreihenfolge (naechster zuerst)."""
    reihenfolge, offen, gesehen = [], [start], set()
    while offen:
        r = offen.pop(0)
        if r in gesehen:
            continue
        gesehen.add(r)
        reihenfolge.append(r)
        offen.extend(graph.get(r, ()))
    return reihenfolge


def neu_aufbauen(wurzel: Path, adresse: str) -> None:
    """Kontrollierter Neuaufbau nur von ``valeo_probe`` mit den vorhandenen Werkzeugen (Schema, Rollen, Grunddaten)."""
    pruefe_ziel(adresse)
    env = dict(os.environ, TEST_DATABASE_URL=adresse, DATABASE_URL=adresse)
    for skript in ("pruefstand_db.py", "provision_db_roles.py", "inventory_seed.py"):
        pfad = wurzel / "scripts" / skript
        if not pfad.exists():
            continue
        lauf = subprocess.run([sys.executable, str(pfad)], cwd=wurzel, env=env, capture_output=True, text=True,
                              errors="replace", check=False)
        if lauf.returncode != 0:
            raise PruefstandFehler(f"Neuaufbau: {skript} gescheitert: {(lauf.stdout + lauf.stderr)[-400:]}")


def main(argv: Optional[list[str]] = None) -> int:
    from pruefstand_sperre import GEHALTEN, Sperre, halter

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    unter = parser.add_subparsers(dest="befehl", required=True)
    unter.add_parser("status")
    s = unter.add_parser("sync")
    s.add_argument("--neuaufbau", action="store_true")
    r = unter.add_parser("run")
    r.add_argument("--neuaufbau", action="store_true")
    r.add_argument("befehl_argv", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    adresse = url()
    try:
        if args.befehl == "status":
            aktuell = revision(adresse)
            schritt = plan(WURZEL, aktuell)
            print(f"Pruefstand: {aktuell}\nBranch-Kopf: {schritt['kopf']}\nAbgleich: {schritt['aktion']}\n"
                  f"Sperre: {halter() or 'frei'}")
            return 0
        with Sperre(f"pruefstand {args.befehl} {WURZEL}"):
            neu = sync(WURZEL, adresse, neuaufbau=args.neuaufbau)
            print(f"Pruefstand auf {neu}")
            if args.befehl == "sync":
                return 0
            befehl = [a for a in args.befehl_argv if a != "--"]
            if not befehl:
                parser.error("run braucht einen Befehl nach --")
            env = dict(os.environ, VALEO_PRUEFSTAND_SPERRE=GEHALTEN, TEST_DATABASE_URL=adresse, DATABASE_URL=adresse)
            return subprocess.run(befehl, cwd=WURZEL, env=env, check=False).returncode
    except PruefstandFehler as fehler:
        print(f"Pruefstand: {fehler}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
