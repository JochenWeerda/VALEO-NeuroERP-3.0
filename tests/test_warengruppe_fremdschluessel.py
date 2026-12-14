"""Artikel -> Warengruppe als mandantengebundener Fremdschluessel (warengruppe_fk_20261210), Pruefstand.

Prueft: eindeutige Bestandszuordnung (Nummer, sonst genau eine gleichnamige Gruppe), Klaerliste fuer den Rest,
Schreibwege der Artikelmaske (Nummer -> Fremdschluessel), Mandantengrenze, und dass der Freitext als
Kontierungsschluessel unberuehrt bleibt. Eigener Mandant, Rollback.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

pytestmark = pytest.mark.integration

# Stammdatenpflege mit Sicht auf den EK (Einkauf); die Sicht selbst prueft test_margenkontrolle.
_STAMM = {"sub": "stamm", "roles": ["EINKAUF_BEARBEITEN"]}

_PFAD = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "warengruppe_fk_20261210.py"
_spec = importlib.util.spec_from_file_location("warengruppe_fk", _PFAD)
migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migration)


@pytest.fixture
def db():
    from app.core.database import SessionLocal

    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _mandant(db) -> str:
    tenant = f"wg-{uuid4().hex[:12]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name) VALUES (:t, :t)"), {"t": tenant})
    db.execute(text("INSERT INTO domain_shared.hauptwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, aktiv, "
                    "created_at) VALUES (:h, :t, '100', 'Erzeugnisse', true, now())"), {"h": f"h-{tenant}", "t": tenant})
    db.execute(text("INSERT INTO domain_shared.oberwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, haupt_id, "
                    "aktiv, created_at) VALUES (:o, :t, '110', 'Getreide', :h, true, now())"),
               {"o": f"o-{tenant}", "h": f"h-{tenant}", "t": tenant})
    for nr, bez in (("111", "Weizen"), ("112", "Gerste"), ("113", "Saatgut"), ("114", "Saatgut")):
        db.execute(text("INSERT INTO domain_shared.warengruppen (id, tenant_id, gruppe_nr, bezeichnung, ober_id, aktiv, "
                        "created_at) VALUES (:id, :t, :nr, :bez, :o, true, now())"),
                   {"id": f"w{nr}-{tenant}", "t": tenant, "nr": nr, "bez": bez, "o": f"o-{tenant}"})
    return tenant


def _artikel(db, tenant, nr, warengruppe):
    db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, category, "
                    "warengruppe, is_active, sales_price) VALUES (:id, :t, :nr, :nr, 'dt', 'grain', :wg, true, 0)"),
               {"id": str(uuid4()), "t": tenant, "nr": nr, "wg": warengruppe})


def _wg(db, tenant, nr):
    return db.execute(text("SELECT warengruppe_id, warengruppe FROM domain_inventory.articles WHERE tenant_id = :t "
                           "AND article_number = :nr"), {"t": tenant, "nr": nr}).first()


def test_bestand_wird_nur_eindeutig_zugeordnet_und_der_rest_ist_klaerfall(db):
    from app.api.v1.endpoints.warengruppen import artikel_ohne_warengruppe

    tenant = _mandant(db)
    _artikel(db, tenant, "A-NR", " 111 ")      # ueber die Nummer
    _artikel(db, tenant, "A-NAME", "gerste")   # ueber genau eine gleichnamige Gruppe
    _artikel(db, tenant, "A-MEHRDEUTIG", "Saatgut")  # zwei Gruppen heissen so: kein Raten
    _artikel(db, tenant, "A-UNBEKANNT", "Getraenke")
    _artikel(db, tenant, "A-LEER", None)

    db.execute(text(migration.ZUORDNEN))

    assert _wg(db, tenant, "A-NR").warengruppe_id == f"w111-{tenant}"
    assert _wg(db, tenant, "A-NAME").warengruppe_id == f"w112-{tenant}"
    assert _wg(db, tenant, "A-MEHRDEUTIG").warengruppe_id is None
    assert _wg(db, tenant, "A-NAME").warengruppe == "gerste"  # Kontierungsschluessel bleibt, wie er war
    offen = {z.article_number: z.kontierungsgruppe for z in artikel_ohne_warengruppe(limit=500, db=db, tenant_id=tenant)}
    assert offen == {"A-MEHRDEUTIG": "Saatgut", "A-UNBEKANNT": "Getraenke", "A-LEER": None}


def test_fremdschluessel_haelt_die_mandantengrenze(db):
    tenant, fremd = _mandant(db), _mandant(db)
    _artikel(db, tenant, "A-1", None)
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text("UPDATE domain_inventory.articles SET warengruppe_id = :w WHERE tenant_id = :t "
                            "AND article_number = 'A-1'"), {"w": f"w111-{fremd}", "t": tenant})


@pytest.mark.asyncio
async def test_artikelmaske_schreibt_die_nummer_als_fremdschluessel(db, monkeypatch):
    from app.api.v1.endpoints.articles import get_article, update_article
    from app.api.v1.schemas.inventory import ArticleUpdate

    tenant = _mandant(db)
    _artikel(db, tenant, "A-1", "Getreide")
    aid = db.execute(text("SELECT id FROM domain_inventory.articles WHERE tenant_id = :t AND article_number = 'A-1'"),
                     {"t": tenant}).scalar()
    monkeypatch.setattr(db, "commit", db.flush)

    neu = await update_article(aid, ArticleUpdate(warengruppe_nr="112"), tenant_id=tenant, db=db, user=_STAMM)
    assert (neu.warengruppe_id, neu.warengruppe_nr, neu.warengruppe_bezeichnung) == (f"w112-{tenant}", "112", "Gerste")
    assert neu.warengruppe == "Getreide"  # Kontierungsgruppe unberuehrt
    assert (await get_article(aid, tenant_id=tenant, db=db, user=_STAMM)).warengruppe_nr == "112"

    with pytest.raises(HTTPException) as fehler:
        await update_article(aid, ArticleUpdate(warengruppe_nr="999"), tenant_id=tenant, db=db, user=_STAMM)
    assert fehler.value.status_code == 422 and "999" in fehler.value.detail

    db.execute(text("UPDATE domain_shared.warengruppen SET aktiv = false WHERE id = :w"), {"w": f"w111-{tenant}"})
    with pytest.raises(HTTPException):
        await update_article(aid, ArticleUpdate(warengruppe_nr="111"), tenant_id=tenant, db=db, user=_STAMM)

    leer = await update_article(aid, ArticleUpdate(warengruppe_nr=""), tenant_id=tenant, db=db, user=_STAMM)
    assert leer.warengruppe_id is None and leer.warengruppe_nr is None
