"""Rollenmodell der Produktion (docker-compose.production.yml, 31.12.2026).

Bis zum 31.12.2026 verbanden sich Backend und Inventar-Dienst in der Produktion als Superuser ``valeo``.
Policies binden keinen Superuser: Die Mandantentrennung (RLS) war dort still aus, und jede Sitzung durfte
das Schema aendern. Jetzt richtet der Superuser nur noch ein (``db-einrichtung``), migriert wird als
``valeo_migrator``, und die Anwendungen laufen als ``valeo_app``. Die Startsperren
(``app/core/rls_guard.py``, ``services/inventory/app/db/session.py``) weisen einen Superuser zurueck.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "docker-compose.production.yml"
NUTZER = re.compile(r"postgresql(?:\+\w+)?://([^:@/]+)[:@]")


def _dienste() -> dict:
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))["services"]


def _umgebung(dienst: dict) -> dict[str, str]:
    env = dienst.get("environment") or {}
    if isinstance(env, list):
        return dict(eintrag.split("=", 1) for eintrag in env)
    return {k: str(v) for k, v in env.items()}


def _nutzer(url: str) -> str:
    treffer = NUTZER.search(url)
    assert treffer, url
    return treffer.group(1)


def test_nur_die_einrichtung_verbindet_als_superuser():
    superuser = _dienste()["postgres"]["environment"]["POSTGRES_USER"]
    fundstellen = [
        f"{name}.{schluessel}"
        for name, dienst in _dienste().items()
        if name not in ("db-einrichtung", "postgres-keycloak", "keycloak")
        for schluessel, wert in _umgebung(dienst).items()
        if "postgresql" in wert and _nutzer(wert) == superuser
    ]
    assert fundstellen == [], "Superuser-Verbindung ausserhalb der Einrichtung: " + ", ".join(fundstellen)


@pytest.mark.parametrize("dienst, schluessel", [("valeo-app", "DATABASE_URL"),
                                                ("inventory-service", "INVENTORY_DATABASE_URL")])
def test_anwendungen_laufen_als_valeo_app(dienst, schluessel):
    env = _umgebung(_dienste()[dienst])
    assert _nutzer(env[schluessel]) == "valeo_app"
    assert env.get("APP_ENV") == "production", "ohne APP_ENV=production protokolliert die Startsperre nur"


def test_nur_das_backend_migriert():
    """Der Inventar-Dienst hat keine eigene Kette (31.12.2026) und braucht die Migratorrolle nicht."""
    assert _nutzer(_umgebung(_dienste()["valeo-app"])["MIGRATION_DATABASE_URL"]) == "valeo_migrator"
    assert "MIGRATION_DATABASE_URL" not in _umgebung(_dienste()["inventory-service"])


def test_systemrolle_nur_fuer_freigegebene_worker():
    env = _umgebung(_dienste()["valeo-app"])
    assert _nutzer(env["SYSTEM_DATABASE_URL"]) == "valeo_system"
    for name, dienst in _dienste().items():
        if name in ("valeo-app", "db-einrichtung"):
            continue
        werte = [w for w in _umgebung(dienst).values() if "postgresql" in w]
        assert all(_nutzer(w) != "valeo_system" for w in werte), name


def test_anwendungen_warten_auf_die_einrichtung():
    for name in ("valeo-app", "inventory-service"):
        abhaengig = _dienste()[name]["depends_on"]
        assert abhaengig["db-einrichtung"]["condition"] == "service_completed_successfully", name


def test_einrichtung_legt_rollen_an_migriert_und_uebertraegt_eigentum():
    dienst = _dienste()["db-einrichtung"]
    befehl = " ".join(dienst["command"])
    schritte = [befehl.index(s) for s in ("provision_db_roles.py", "init_db.py", "--eigentum")]
    assert schritte == sorted(schritte), befehl
    assert "&&" in befehl, "ein fehlgeschlagener Schritt muss die Einrichtung abbrechen"
    env = _umgebung(dienst)
    assert _nutzer(env["MIGRATION_DATABASE_URL"]) == "valeo_migrator"
    for rolle in ("MIGRATOR", "APP", "AGENT", "AUDIT", "SYSTEM"):
        assert f"VALEO_DB_PASSWORD_{rolle}:?" in env[f"VALEO_DB_PASSWORD_{rolle}"], rolle


def test_kennwoerter_nur_aus_der_umgebung():
    for name, dienst in _dienste().items():
        for schluessel, wert in _umgebung(dienst).items():
            if re.search(r"postgresql(?:\+\w+)?://[^/@]+@", wert):  # URL mit Nutzer (Keycloak gibt es getrennt)
                assert re.search(r"://[^:]+:\$\{[A-Z_]+:\?", wert), f"{name}.{schluessel}: Kennwort nicht aus Variable"


def test_nutzer_muster_selbst():
    assert _nutzer("postgresql+asyncpg://valeo_app:${X:?y}@postgres:5432/db") == "valeo_app"
    assert _nutzer("postgresql://valeo:${P}@postgres/db") == "valeo"
