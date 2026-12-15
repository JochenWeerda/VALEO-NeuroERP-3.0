"""Verlustprüfung vor #338. Der PostgreSQL-Test verwendet ausschließlich VALUES."""

import os
import re
from pathlib import Path

import pytest
import sqlalchemy as sa

SQL = (Path(__file__).resolve().parents[1] / "scripts/sql/preiseinheit_vorpruefung.sql").read_text(encoding="utf-8")


@pytest.mark.unit
def test_ein_lesender_bericht_ohne_rohdaten():
    query = re.sub(r"--[^\n]*", "", SQL).strip()
    assert query.startswith("WITH ") and query.count(";") == 1
    assert not re.search(r"\b(insert|update|delete|merge|drop|create|alter|copy|truncate|into)\b", query, re.IGNORECASE)
    assert "current_setting('app.tenant_id', true)" in query
    assert "k.mandant = a.tenant_id" in query and "k.mandant = m.tenant_id" in query
    output = query.rsplit("SELECT ", 1)[1].split("FROM bewertung")[0]
    assert re.fullmatch(r"\s*count\(\*\) AS gesamt(?:,\s*count\(\*\) FILTER "
                        r"\(WHERE befund = '[a-z_]+'\) AS [a-z_]+){5}\s*", output)


def _synthetische_quellen():
    # Nur die Quellen ersetzen. Join, Aliasregeln und Aggregation bleiben unverändert.
    query = SQL.replace("domain_inventory.articles a", """(VALUES
        ('A', NULL), ('A', '  '), ('A', '100 kg'), ('A', 'DZ'), ('A', '1000 kg'),
        ('A', 'to'), ('A', 'ltr'), ('A', 'Stk'), ('A', ' EH '), ('A', 'kg'),
        ('A', 'Fremd'), ('A', 'Inaktiv'), ('A', 'E H'), ('B', 'Fremd'), (' ', 'x')
    ) a(tenant_id, einheit_preiseinheit)""")
    query = query.replace("domain_shared.artikel_mengeneinheiten m", """(VALUES
        ('A','dt',true), ('A','t',true), ('A','L',true), ('A','St',true),
        ('A','EH',true), ('A','kg',true), ('A','KG',true), ('A','Inaktiv',false),
        ('B','Fremd',true), ('B','dt',true)
    ) m(tenant_id, einheit_kuerzel, aktiv)""")
    assert "domain_" not in query
    return query


@pytest.fixture
def bericht(require_db):
    from testgrenze import pruefstand_erlaubt

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool, connect_args={
        "application_name": "agent:codex-preiseinheit", "connect_timeout": 5,
    })
    query = _synthetische_quellen()
    with engine.connect() as conn, conn.begin():
        conn.execute(sa.text("SET TRANSACTION READ ONLY"))

        def pruefen(mandant):
            conn.execute(sa.text("SELECT set_config('app.tenant_id', :tenant, true)"), {"tenant": mandant})
            return conn.execute(sa.text(query)).mappings().one_or_none()

        yield pruefen


@pytest.mark.integration
@pytest.mark.needs_live_db
def test_aliase_mehrdeutigkeit_und_mandantengrenze(bericht):
    assert bericht("A") == {
        "gesamt": 13, "ohne_angabe": 1, "leertext": 1, "eindeutig": 7, "unbekannt": 3, "mehrdeutig": 1,
    }
    assert bericht("B") == {
        "gesamt": 1, "ohne_angabe": 0, "leertext": 0, "eindeutig": 1, "unbekannt": 0, "mehrdeutig": 0,
    }
    for mandant in ("", " ", "ohne-bestand"):
        assert bericht(mandant) is None
