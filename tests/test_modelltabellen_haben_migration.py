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

#: Ausnahmen: Modelltabellen, die bewusst keine Migration bekommen (mit Begruendung). Leer seit 28.12.2026 - die
#: Kundenstamm-Altlasten (kunden_*-Untertabellen, zweiter CRM-Kundenspeicher) sind samt Modell entfallen. Eine neue
#: Ausnahme braucht eine Nutzerentscheidung.
ALTLAST_OHNE_MANDANT: dict[str, str] = {}


def _modelltabellen() -> dict[str, tuple[str | None, str]]:
    import app.api.v1.api  # noqa: F401 - bindet alle Router und damit alle Modelle, unabhaengig vom conftest
    import main  # noqa: F401 - die Wurzel-App bindet weitere Router (CRM, Uebersetzungen) mit eigenen Modellen
    import app.infrastructure.models as modelle
    from app.core.database import Base

    for modul in pkgutil.walk_packages(modelle.__path__, modelle.__name__ + "."):
        importlib.import_module(modul.name)
    return {t.fullname: (t.schema, t.name) for t in Base.metadata.tables.values()}


def _migrationen() -> list[str]:
    ordner = WURZEL / "alembic" / "versions"
    return [p.read_text(encoding="utf-8", errors="replace") for muster in ("*.py", "*.sql") for p in ordner.glob(muster)]


def _create_table(text: str, schema: str | None, erstes: str, ohne_schema_ok: bool = False) -> bool:
    """``op.create_table(<erstes>, ...)`` im richtigen Schema: ohne ``schema=`` legt Alembic in ``public`` an."""
    for aufruf in re.finditer(rf"create_table\(\s*{erstes}(.*?)(?=create_table\(|\Z)", text, re.S):
        if re.search(r"\bschema\s*=\s*[A-Za-z_]", aufruf.group(1)):
            return True  # Schema aus einer Variablen - nicht statisch pruefbar, gilt als angelegt
        angabe = re.search(r"\bschema\s*=\s*[\"'](\w+)[\"']", aufruf.group(1))
        ziel = angabe.group(1) if angabe else None
        if (ziel or "public") == (schema or "public") or (ohne_schema_ok and ziel is None):
            return True
    return False


def angelegt(text: str, schema: str | None, name: str) -> bool:
    """Eine Migration (ein Dateitext) legt die Tabelle an - auch ueber eine Namenskonstante (``TABLE = "x"``)."""
    n = re.escape(name)
    praefix = rf"(?:\"?{re.escape(schema)}\"?\.)?" if schema else r"(?:\"?public\"?\.)?"
    if _create_table(text, schema, rf"[\"']{n}[\"']") or re.search(
            rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?{praefix}\"?{n}\"?\s*\(", text, re.I):
        return True
    konstanten = re.findall(rf"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*[\"']{praefix}{n}[\"']\s*$", text, re.M)
    return any(_create_table(text, schema, rf"{k}\b", ohne_schema_ok=True) or re.search(
        rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:\w+\.)?\{{{k}\}}\s*\(", text, re.I) for k in konstanten)


def angelegt_oder_verschoben(migrationen: list[str], schema: str | None, name: str) -> bool:
    """Angelegt - oder in einem anderen Schema angelegt und per ``ALTER TABLE ... SET SCHEMA`` hierher verschoben
    (``crm_leads`` zog am 28.12.2026 von ``public`` nach ``domain_crm``)."""
    if any(angelegt(m, schema, name) for m in migrationen):
        return True
    ziel = re.escape(schema or "public")
    for m in migrationen:
        for herkunft in re.findall(
                rf"ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?\"?(\w+)\"?\.\"?{re.escape(name)}\"?\s+SET\s+SCHEMA\s+\"?{ziel}\b",
                m, re.I):
            if herkunft != (schema or "public") and any(
                    angelegt(q, None if herkunft == "public" else herkunft, name) for q in migrationen):
                return True
    return False


def test_jede_modelltabelle_hat_eine_anlegende_migration():
    migrationen = _migrationen()
    fehlend = sorted(voll for voll, (schema, name) in _modelltabellen().items()
                     if voll not in ALTLAST_OHNE_MANDANT and not angelegt_oder_verschoben(migrationen, schema, name))
    assert fehlend == [], f"Nur per create_all angelegt - Migration fehlt: {fehlend}"


def test_altlast_liste_ist_nicht_veraltet():
    """Bekommt eine Altlast-Tabelle ihre Migration oder entfaellt ihr Modell, muss sie aus der Liste."""
    migrationen, modelle = _migrationen(), _modelltabellen()
    erledigt = sorted(voll for voll in ALTLAST_OHNE_MANDANT if voll not in modelle
                      or angelegt_oder_verschoben(migrationen, *modelle[voll]))
    assert erledigt == []


def test_wache_erkennt_beide_schreibweisen():
    assert angelegt('op.create_table(\n    "kasse", sa.Column("id"), schema="domain_pos")', "domain_pos", "kasse")
    assert angelegt('op.create_table("kasse", sa.Column("id"), schema=SCHEMA)', "domain_pos", "kasse")
    assert angelegt("CREATE TABLE IF NOT EXISTS domain_crm.contacts (", "domain_crm", "contacts")
    assert not angelegt("CREATE TABLE domain_crm.contacts_alt (", "domain_crm", "contacts")
    assert not angelegt("SELECT * FROM domain_crm.contacts", "domain_crm", "contacts")
    assert angelegt('TABLE = "belege"\n\nop.create_table(TABLE, sa.Column("id"))', "domain_ops", "belege")
    assert not angelegt('TABLE = "belege"\n\nop.drop_table(TABLE)', "domain_ops", "belege")
    assert angelegt('TABLE = "belege"\nop.execute(f"CREATE TABLE IF NOT EXISTS domain_ops.{TABLE} (id text)")',
                    "domain_ops", "belege")
    assert angelegt('TABELLE = "public.abstimmung"\nop.execute(f"CREATE TABLE IF NOT EXISTS {TABELLE} (id text)")',
                    None, "abstimmung")
    # ohne schema= landet create_table in public - das legt die Tabelle eines anderen Schemas nicht an
    assert not angelegt('op.create_table("kontakte", sa.Column("id"))', "domain_crm", "kontakte")
    assert angelegt('op.create_table("kontakte", sa.Column("id"), schema="domain_crm")', "domain_crm", "kontakte")
    assert angelegt('op.create_table("kontakte", sa.Column("id"))', None, "kontakte")


def test_wache_erkennt_verschobene_tabelle():
    anlage = 'op.create_table("leads_reg", sa.Column("id"))'
    umzug = 'op.execute("ALTER TABLE public.leads_reg SET SCHEMA domain_crm")'
    assert angelegt_oder_verschoben([anlage, umzug], "domain_crm", "leads_reg")
    # verschoben, aber nie angelegt - oder in ein anderes Schema verschoben
    assert not angelegt_oder_verschoben([umzug], "domain_crm", "leads_reg")
    assert not angelegt_oder_verschoben([anlage, umzug.replace("domain_crm", "domain_ops")], "domain_crm", "leads_reg")
    assert not angelegt_oder_verschoben([anlage, umzug], "domain_crm", "leads")
