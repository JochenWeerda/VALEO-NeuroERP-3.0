"""Artikelmerkmale je an einem Ort (Plan 15.12.2026, Paket 2.1; Coverage-Matrix Artikelmodell Abschnitt 6).

Chargenpflicht nur in ``chargenpflicht``, Bio nur in ``bio_kennzeichnung``, alternative EAN nur in ``alt_ean_code``.
Die Werteuebernahme der Migration (ODER) ist dort selbst beschrieben; DDL an echten Tabellen gehoert in keinen Test.
"""
from __future__ import annotations


def test_modell_fuehrt_jedes_merkmal_nur_einmal():
    from app.infrastructure import models
    from app.infrastructure.models import Article

    spalten = set(Article.__table__.columns.keys())
    assert {"chargenpflicht", "bio_kennzeichnung", "ean_code", "alt_ean_code"} <= spalten
    assert not {"chargen_nr_erforderlich", "bioware"} & spalten
    assert not hasattr(models, "ArticleAlternativeEan")
