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

#: Altlasten ohne Mandantenspalte - bewusst NICHT migriert: eine Migration truege mandantenlose Kundendaten in jede
#: Neuinstallation. Entscheidung offen (Lueckenregister). Die Liste darf nur schrumpfen.
_ALT_KUNDEN = "an public.kunden (app/verkauf/models.py), Router eingebunden, ueberall 0 Zeilen"
_ALT_CRM = ("paralleler Kundenspeicher (app/domains/crm/models.py); gefuehrt wird domain_crm.customers, "
            "die DSGVO-Auskunft rechnet schon mit seinem Fehlen")
ALTLAST_OHNE_MANDANT: dict[str, str] = {
    **{name: _ALT_KUNDEN for name in (
        "kunden_betriebsgemeinschaften", "kunden_cpd_konto", "kunden_datenschutz", "kunden_email_verteiler",
        "kunden_freitext", "kunden_genossenschaft", "kunden_lieferung_zahlung", "kunden_preise_detail",
        "kunden_profil", "kunden_rabatte_detail", "kunden_versand")},
    "domain_crm.crm_customers": _ALT_CRM,
    "domain_crm.crm_visit_reports": _ALT_CRM,
}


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


def angelegt(text: str, schema: str | None, name: str) -> bool:
    """Eine Migration (ein Dateitext) legt die Tabelle an - auch ueber eine Namenskonstante (``TABLE = "x"``)."""
    n = re.escape(name)
    praefix = rf"(?:\"?{re.escape(schema)}\"?\.)?" if schema else r"(?:\"?public\"?\.)?"
    if re.search(rf"create_table\(\s*[\"']{n}[\"']", text) or re.search(
            rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?{praefix}\"?{n}\"?\s*\(", text, re.I):
        return True
    konstanten = re.findall(rf"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*[\"']{praefix}{n}[\"']\s*$", text, re.M)
    return any(re.search(rf"create_table\(\s*{k}\b", text) or re.search(
        rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:\w+\.)?\{{{k}\}}\s*\(", text, re.I) for k in konstanten)


def test_jede_modelltabelle_hat_eine_anlegende_migration():
    migrationen = _migrationen()
    fehlend = sorted(voll for voll, (schema, name) in _modelltabellen().items()
                     if voll not in ALTLAST_OHNE_MANDANT and not any(angelegt(m, schema, name) for m in migrationen))
    assert fehlend == [], f"Nur per create_all angelegt - Migration fehlt: {fehlend}"


def test_altlast_liste_ist_nicht_veraltet():
    """Bekommt eine Altlast-Tabelle ihre Migration oder entfaellt ihr Modell, muss sie aus der Liste."""
    migrationen, modelle = _migrationen(), _modelltabellen()
    erledigt = sorted(voll for voll in ALTLAST_OHNE_MANDANT if voll not in modelle
                      or any(angelegt(m, *modelle[voll]) for m in migrationen))
    assert erledigt == []


def test_wache_erkennt_beide_schreibweisen():
    assert angelegt('op.create_table(\n    "kasse", sa.Column("id"))', "domain_pos", "kasse")
    assert angelegt("CREATE TABLE IF NOT EXISTS domain_crm.contacts (", "domain_crm", "contacts")
    assert not angelegt("CREATE TABLE domain_crm.contacts_alt (", "domain_crm", "contacts")
    assert not angelegt("SELECT * FROM domain_crm.contacts", "domain_crm", "contacts")
    assert angelegt('TABLE = "belege"\n\nop.create_table(TABLE, sa.Column("id"))', "domain_ops", "belege")
    assert not angelegt('TABLE = "belege"\n\nop.drop_table(TABLE)', "domain_ops", "belege")
    assert angelegt('TABLE = "belege"\nop.execute(f"CREATE TABLE IF NOT EXISTS domain_ops.{TABLE} (id text)")',
                    "domain_ops", "belege")
    assert angelegt('TABELLE = "public.abstimmung"\nop.execute(f"CREATE TABLE IF NOT EXISTS {TABELLE} (id text)")',
                    None, "abstimmung")
