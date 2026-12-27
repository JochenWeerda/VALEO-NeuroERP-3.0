"""Wache: Jede ORM-Modelltabelle wird von einer Alembic-Migration angelegt, nicht nur von ``create_all``.

``scripts/init_db.py`` ruft nach den Migrationen ``Base.metadata.create_all`` - was keine Migration kennt, entsteht dort
still und fehlt jeder Datenbank, die nur ``alembic upgrade head`` faehrt (Pruefstand, Neuinstallation). Bis 27.12.2026
betraf das acht Tabellen, darunter die Kontakte, die DSGVO-Auskunft und -Loeschung lesen. Statisch geprueft, weil die CI
ihre Datenbank selbst mit init_db baut und ein Laufzeittest dort nie rot wuerde.
"""
from __future__ import annotations

import importlib
import pkgutil
import re
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]


def _modelltabellen() -> dict[str, tuple[str | None, str]]:
    import app.infrastructure.models as modelle
    from app.core.database import Base

    for modul in pkgutil.walk_packages(modelle.__path__, modelle.__name__ + "."):
        importlib.import_module(modul.name)
    return {t.fullname: (t.schema, t.name) for t in Base.metadata.tables.values()}


def _migrationstext() -> str:
    teile = [p.read_text(encoding="utf-8", errors="replace") for p in (WURZEL / "alembic" / "versions").glob("*.py")]
    teile += [p.read_text(encoding="utf-8", errors="replace") for p in (WURZEL / "alembic" / "versions").glob("*.sql")]
    return "\n".join(teile)


def angelegt(text: str, schema: str | None, name: str) -> bool:
    n = re.escape(name)
    praefix = rf"(?:\"?{re.escape(schema)}\"?\.)?" if schema else r"(?:\"?public\"?\.)?"
    return bool(re.search(rf"create_table\(\s*[\"']{n}[\"']", text)
                or re.search(rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?{praefix}\"?{n}\"?\s*\(", text, re.I))


def test_jede_modelltabelle_hat_eine_anlegende_migration():
    text = _migrationstext()
    fehlend = sorted(voll for voll, (schema, name) in _modelltabellen().items() if not angelegt(text, schema, name))
    assert fehlend == [], f"Nur per create_all angelegt - Migration fehlt: {fehlend}"


def test_wache_erkennt_beide_schreibweisen():
    assert angelegt('op.create_table(\n    "kasse", sa.Column("id"))', "domain_pos", "kasse")
    assert angelegt("CREATE TABLE IF NOT EXISTS domain_crm.contacts (", "domain_crm", "contacts")
    assert not angelegt("CREATE TABLE domain_crm.contacts_alt (", "domain_crm", "contacts")
    assert not angelegt("SELECT * FROM domain_crm.contacts", "domain_crm", "contacts")
