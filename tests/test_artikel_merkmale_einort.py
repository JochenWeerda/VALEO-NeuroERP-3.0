"""Artikelmerkmale je an einem Ort (Plan 15.12.2026, Paket 2.1; Coverage-Matrix Artikelmodell Abschnitt 6).

Chargenpflicht nur in ``chargenpflicht``, Bio nur in ``bio_kennzeichnung``, alternative EAN nur in ``alt_ean_code``.
Die Werteuebernahme der Migration (ODER) ist dort selbst beschrieben; DDL an echten Tabellen gehoert in keinen Test.
"""
from __future__ import annotations

from test_beleg_artikel import TID, _bestand, verbindung  # noqa: F401 - Fixture und Bestand wiederverwenden


def test_modell_fuehrt_jedes_merkmal_nur_einmal():
    from app.infrastructure import models
    from app.infrastructure.models import Article

    spalten = set(Article.__table__.columns.keys())
    assert {"chargenpflicht", "bio_kennzeichnung", "ean_code", "alt_ean_code"} <= spalten
    assert not {"chargen_nr_erforderlich", "bioware"} & spalten
    assert not hasattr(models, "ArticleAlternativeEan")


def test_modell_traegt_keinen_lieferanten_mehr():
    from app.infrastructure.models import Article

    assert not {"supplier_number", "lieferantennummer", "lieferanten_artikelnummer"} & set(Article.__table__.columns.keys())


def test_bevorzugter_lieferant_und_volltext_der_alternativen_ean(verbindung):  # noqa: F811
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.services.articles_service import bevorzugte_lieferanten

    _bestand(verbindung)
    for pid, name in (("bp-lf-a", "Lieferant A"), ("bp-lf-b", "Lieferant B")):
        verbindung.execute(text(
            "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, status, "
            "created_at, updated_at) VALUES (:p, :t, :p, :n, 'active', now(), now())"), {"p": pid, "t": TID, "n": name})
    verbindung.execute(text(
        "INSERT INTO domain_inventory.article_suppliers (id, tenant_id, article_id, partner_id, is_preferred, "
        "letzter_bezug) VALUES ('as-1', :t, 'art-t1', 'bp-lf-a', FALSE, '2026-12-01'), "
        "('as-2', :t, 'art-t1', 'bp-lf-b', TRUE, '2026-01-01'), ('as-3', :t, 'art-t2', 'bp-lf-a', FALSE, NULL)"),
        {"t": TID})
    sitzung = Session(bind=verbindung)
    assert bevorzugte_lieferanten(sitzung, TID, ["art-t1", "art-t2", "art-fehlt"]) == {"art-t1": "bp-lf-b",
                                                                                       "art-t2": "bp-lf-a"}
    assert bevorzugte_lieferanten(sitzung, TID, []) == {}

    verbindung.execute(text("UPDATE domain_inventory.articles SET alt_ean_code = '4006381333931' WHERE id = 'art-t2'"))
    treffer = verbindung.execute(text(
        "SELECT id FROM domain_inventory.articles WHERE tenant_id = :t "
        "AND search_vector @@ plainto_tsquery('german', '4006381333931')"), {"t": TID}).scalars().all()
    assert treffer == ["art-t2"]
