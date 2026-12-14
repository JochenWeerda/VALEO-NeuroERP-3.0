"""Mengeneinheitengruppe am Artikel, Vorschlag aus der Warengruppe (Spec preisbezug-saatguteinheiten-20261210, PR 1).

Prueft: Profil-Vorschlaege passen zu Hierarchie und Grundeinheiten (ohne DB); auf dem Pruefstand die Uebernahme des
Freitexts (temporaere Kopie, keine DDL an echten Tabellen), Branchenprofil mit Mengeneinheitengruppen (idempotent,
ueberschreibt nie Gepflegtes), Artikelanlage mit Vorschlag der Warengruppe, Kalkulationspreisbezug aus Gruppe oder
abweichend, Mandantengrenze. Eigener Mandant je Test, Rollback.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.services import branchenprofil_warengruppen as profil
from app.services.mengeneinheiten_grund import GRUNDEINHEITEN

# Stammdatenpflege mit Sicht auf den EK (Einkauf); die Sicht selbst prueft test_margenkontrolle.
_STAMM = {"sub": "stamm", "roles": ["EINKAUF_BEARBEITEN"]}

_PFAD = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "mengeneinheitengruppe_artikel_20261211.py"
_spec = importlib.util.spec_from_file_location("mengeneinheitengruppe_artikel", _PFAD)
migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migration)


def _warengruppen_des_profils() -> set[str]:
    return {w.nr for h in profil.HIERARCHIE for o in h.unter for w in o.unter}


@pytest.mark.unit
def test_vorschlaege_verweisen_auf_warengruppen_und_gruppen_des_profils():
    assert set(profil.WARENGRUPPE_ME) <= _warengruppen_des_profils()
    assert set(profil.WARENGRUPPE_ME.values()) <= {g.nr for g in profil.ME_GRUPPEN}
    kuerzel = {g.kuerzel for g in GRUNDEINHEITEN}
    for g in profil.ME_GRUPPEN:
        assert {g.bestand, g.ek, g.vk, g.preis} <= kuerzel, g.nr
        assert g.ek == g.vk, f"{g.nr}: EK- und VK-Menge im Profil gleich"


@pytest.mark.unit
def test_kalkulationspreisbezug_nach_spec_tabelle():
    preis = {wg: next(g.preis for g in profil.ME_GRUPPEN if g.nr == me) for wg, me in profil.WARENGRUPPE_ME.items()}
    assert preis["311"] == "dt"   # Duengemittel lose: EUR/dt
    assert preis["221"] == "dt"   # Mischfutter: EUR/dt
    assert preis["231"] == "dt"   # Mineralfutter: EUR/dt
    assert preis["111"] == "t"    # Getreide: EUR/t
    assert preis["411"] == "l"    # Pflanzenschutz fluessig: EUR/l
    assert preis["511"] == "dt"   # konventionelles Saatgetreide: EUR/dt
    assert preis["521"] == preis["531"] == "eh"  # Saatmais, Raps: EUR/EH


@pytest.mark.unit
def test_eh_hat_keinen_globalen_faktor():
    eh = next(g for g in GRUNDEINHEITEN if g.kuerzel == "eh")
    assert eh.faktor is None and eh.basis is None


# ---------------------------------------------------------------- Pruefstand

@pytest.fixture
def mandant():
    from app.core.database import SessionLocal
    from scripts.sichtpruefung_mandant_einrichten import richte_ein

    db = SessionLocal()
    tenant = str(uuid4())
    try:
        richte_ein(db, tenant, f"ME-Gruppe {tenant[:8]}")
        yield db, tenant
    finally:
        db.rollback()
        db.close()


def _gruppe(db, tenant, nr):
    return db.execute(text("SELECT id FROM domain_shared.artikel_mengeneinheitengruppen WHERE tenant_id = :t "
                           "AND gruppe_nr = :nr"), {"t": tenant, "nr": nr}).scalar()


def _vorschlag(db, tenant, wg_nr):
    return db.execute(text(
        "SELECT g.gruppe_nr FROM domain_shared.warengruppen w LEFT JOIN domain_shared.artikel_mengeneinheitengruppen g "
        "ON g.id = w.mengeneinheitengruppe_id WHERE w.tenant_id = :t AND w.gruppe_nr = :nr"),
        {"t": tenant, "nr": wg_nr}).scalar()


@pytest.mark.integration
def test_freitext_wird_nur_eindeutig_uebernommen(mandant):
    db, tenant = mandant
    from app.services.mengeneinheiten_grund import richte_grundeinheiten_ein

    richte_grundeinheiten_ein(db, tenant)
    db.execute(text("CREATE TEMP TABLE artikel_probe (id text, tenant_id text, einheit_preiseinheit varchar(20), "
                    "preiseinheit_abweichend varchar(10)) ON COMMIT DROP"))
    # "KG" neben "kg": der Index unterscheidet Gross-/Kleinschreibung, die Uebernahme darf nicht raten
    db.execute(text("INSERT INTO domain_shared.artikel_mengeneinheiten (id, tenant_id, einheit_kuerzel, bezeichnung, "
                    "langtext, basis_einheit, umrechnungsfaktor, dezimalstellen, un_code, aktiv) "
                    "SELECT :id, tenant_id, 'KG', bezeichnung, langtext, basis_einheit, umrechnungsfaktor, "
                    "dezimalstellen, un_code, true FROM domain_shared.artikel_mengeneinheiten "
                    "WHERE tenant_id = :t AND einheit_kuerzel = 'kg'"),
               {"id": str(uuid4()), "t": tenant})
    for aid, wert in (("a1", "100 kg"), ("a2", " DT "), ("a3", "to"), ("a4", "je Sack ab Werk"), ("a5", None),
                      ("a6", "Ltr"), ("a7", "kg"), ("a8", "  ")):
        db.execute(text("INSERT INTO artikel_probe VALUES (:i, :t, :w, NULL)"), {"i": aid, "t": tenant, "w": wert})

    def probe(sql):
        return sql.replace("domain_inventory.articles", "pg_temp.artikel_probe")

    db.execute(text(probe(migration.UEBERNEHMEN)))

    ergebnis = dict(db.execute(text("SELECT id, preiseinheit_abweichend FROM artikel_probe")).all())
    assert ergebnis == {"a1": "dt", "a2": "dt", "a3": "t", "a4": None, "a5": None, "a6": "l", "a7": None, "a8": None}
    # unbekannt (a4) und mehrdeutig (a7) halten die Migration auf; leer (a5, a8) nicht
    assert db.execute(text(probe(migration.RESTE))).scalar() == 2


@pytest.mark.integration
def test_profil_legt_gruppen_an_schlaegt_vor_und_ueberschreibt_nichts(mandant):
    db, tenant = mandant
    # Gepflegt vor dem Profil: eigene Gruppe gleicher Nummer mit anderen Einheiten
    db.execute(text("INSERT INTO domain_shared.artikel_mengeneinheitengruppen (id, tenant_id, gruppe_nr, bezeichnung, "
                    "bestand_einheit, ek_einheit, vk_einheit, preis_einheit, aktiv) "
                    "VALUES (:id, :t, 'KG-KG', 'Eigene', 'kg', 'kg', 'kg', 'g', true)"), {"id": str(uuid4()), "t": tenant})

    bericht = profil.installiere(db, tenant, ["300", "400", "500"])

    assert _gruppe(db, tenant, "EH-EH") and _gruppe(db, tenant, "LOSE-DT")
    assert any(a.startswith("ME-Gruppe KG-KG") for a in bericht["abweichend"])
    assert db.execute(text("SELECT preis_einheit FROM domain_shared.artikel_mengeneinheitengruppen "
                           "WHERE tenant_id = :t AND gruppe_nr = 'KG-KG'"), {"t": tenant}).scalar() == "g"
    assert (_vorschlag(db, tenant, "311"), _vorschlag(db, tenant, "521"), _vorschlag(db, tenant, "461")) == (
        "LOSE-DT", "EH-EH", "KG-KG")
    assert _vorschlag(db, tenant, "342") is None  # ohne Bezug in der Spec kein Vorschlag
    assert _vorschlag(db, tenant, "111") is None  # Hauptgruppe 100 nicht gewaehlt
    assert db.execute(text("SELECT 1 FROM domain_shared.artikel_mengeneinheiten WHERE tenant_id = :t "
                           "AND einheit_kuerzel = 'eh'"), {"t": tenant}).scalar() == 1

    # Gepflegter Vorschlag bleibt, Wiederholung legt nichts doppelt an
    db.execute(text("UPDATE domain_shared.warengruppen SET mengeneinheitengruppe_id = :g WHERE tenant_id = :t "
                    "AND gruppe_nr = '521'"), {"g": _gruppe(db, tenant, "KG-DT"), "t": tenant})
    wieder = profil.installiere(db, tenant, ["300", "400", "500"])
    assert _vorschlag(db, tenant, "521") == "KG-DT"
    assert "521" not in wieder["mengeneinheiten_vorgeschlagen"]
    assert db.execute(text("SELECT count(*) FROM domain_shared.artikel_mengeneinheitengruppen WHERE tenant_id = :t"),
                      {"t": tenant}).scalar() == len(profil.ME_GRUPPEN)


@pytest.fixture
def artikelmandant(mandant, monkeypatch):
    db, tenant = mandant
    profil.installiere(db, tenant, ["300", "500"])
    monkeypatch.setattr(db, "commit", db.flush)
    return db, tenant


def _neu(**werte):
    from app.api.v1.schemas.inventory import ArticleCreate

    basis = {"article_number": f"T-{uuid4().hex[:8]}", "name": "Probe", "unit": "kg", "category": "saatgut",
             "sales_price": 0}
    return ArticleCreate(**{**basis, **werte})


@pytest.mark.integration
@pytest.mark.asyncio
async def test_artikelanlage_uebernimmt_den_vorschlag_der_warengruppe(artikelmandant):
    from app.api.v1.endpoints.articles import create_article

    db, tenant = artikelmandant
    mais = await create_article(_neu(warengruppe_nr="521"), tenant_id=tenant, db=db, user=_STAMM)
    assert (mais.mengeneinheitengruppe_nr, mais.kalkulation_preiseinheit) == ("EH-EH", "eh")

    # Vorschlag ist anpassbar: andere Gruppe, bewusst keine, abweichender Preisbezug
    hybrid = await create_article(_neu(warengruppe_nr="511", mengeneinheitengruppe_nr="EH-EH"), tenant_id=tenant, db=db, user=_STAMM)
    assert hybrid.mengeneinheitengruppe_nr == "EH-EH"
    ohne = await create_article(_neu(warengruppe_nr="521", mengeneinheitengruppe_nr=""), tenant_id=tenant, db=db, user=_STAMM)
    assert ohne.mengeneinheitengruppe_id is None and ohne.kalkulation_preiseinheit is None
    duenger = await create_article(_neu(warengruppe_nr="311", preiseinheit_abweichend="T"), tenant_id=tenant, db=db, user=_STAMM)
    assert (duenger.mengeneinheitengruppe_nr, duenger.preiseinheit_abweichend, duenger.kalkulation_preiseinheit) == (
        "LOSE-DT", "t", "t")

    with pytest.raises(HTTPException) as fehler:
        await create_article(_neu(preiseinheit_abweichend="zentner"), tenant_id=tenant, db=db, user=_STAMM)
    assert fehler.value.status_code == 422
    with pytest.raises(HTTPException) as fehler:
        await create_article(_neu(mengeneinheitengruppe_nr="GIBT-ES-NICHT"), tenant_id=tenant, db=db, user=_STAMM)
    assert fehler.value.status_code == 422


@pytest.mark.integration
@pytest.mark.asyncio
async def test_aenderung_fuellt_nur_eine_leere_gruppe(artikelmandant):
    from app.api.v1.endpoints.articles import create_article, update_article
    from app.api.v1.schemas.inventory import ArticleUpdate

    db, tenant = artikelmandant
    leer = await create_article(_neu(), tenant_id=tenant, db=db, user=_STAMM)
    assert leer.mengeneinheitengruppe_id is None
    neu = await update_article(leer.id, ArticleUpdate(warengruppe_nr="531"), tenant_id=tenant, db=db, user=_STAMM)
    assert neu.mengeneinheitengruppe_nr == "EH-EH"

    gepflegt = await update_article(leer.id, ArticleUpdate(warengruppe_nr="311"), tenant_id=tenant, db=db, user=_STAMM)
    assert gepflegt.mengeneinheitengruppe_nr == "EH-EH"  # gepflegte Gruppe bleibt beim Wechsel der Warengruppe

    zurueck = await update_article(leer.id, ArticleUpdate(preiseinheit_abweichend="kg"), tenant_id=tenant, db=db, user=_STAMM)
    assert zurueck.kalkulation_preiseinheit == "kg"
    wieder = await update_article(leer.id, ArticleUpdate(preiseinheit_abweichend=""), tenant_id=tenant, db=db, user=_STAMM)
    assert (wieder.preiseinheit_abweichend, wieder.kalkulation_preiseinheit) == (None, "eh")


@pytest.mark.integration
def test_warengruppe_behaelt_den_vorschlag_ohne_angabe(artikelmandant):
    from app.api.v1.endpoints.warengruppen import WarengruppeCreate, get_warengruppe, update_warengruppe

    db, tenant = artikelmandant
    wg = get_warengruppe("521", db=db, tenant_id=tenant)
    assert wg.mengeneinheitengruppe_nr == "EH-EH"
    update_warengruppe("521", WarengruppeCreate(gruppe_nr="521", bezeichnung="Silomais", ober_id=wg.ober_id),
                       db=db, tenant_id=tenant)
    assert _vorschlag(db, tenant, "521") == "EH-EH"
    update_warengruppe("521", WarengruppeCreate(gruppe_nr="521", bezeichnung="Silomais", ober_id=wg.ober_id,
                                                mengeneinheitengruppe_nr=""), db=db, tenant_id=tenant)
    assert _vorschlag(db, tenant, "521") is None


@pytest.mark.integration
def test_fremdschluessel_halten_die_mandantengrenze(mandant):
    db, tenant = mandant
    fremd = str(uuid4())
    db.execute(text("INSERT INTO domain_shared.tenants (id, name) VALUES (:t, :t)"), {"t": fremd})
    fremde_gruppe = str(uuid4())
    db.execute(text("INSERT INTO domain_shared.artikel_mengeneinheitengruppen (id, tenant_id, gruppe_nr, bezeichnung, "
                    "bestand_einheit, aktiv) VALUES (:id, :t, 'X', 'Fremd', 'kg', true)"), {"id": fremde_gruppe, "t": fremd})
    profil.installiere(db, tenant, ["500"])
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text("UPDATE domain_shared.warengruppen SET mengeneinheitengruppe_id = :g WHERE tenant_id = :t "
                            "AND gruppe_nr = '511'"), {"g": fremde_gruppe, "t": tenant})
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, category, "
                            "is_active, sales_price, mengeneinheitengruppe_id) "
                            "VALUES (:id, :t, 'F-1', 'F', 'kg', 'x', true, 0, :g)"),
                       {"id": str(uuid4()), "t": tenant, "g": fremde_gruppe})
