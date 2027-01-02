"""Lohnvorschau je Abrechnungsmonat: Tarif, Soli, Parametertabelle mit Herkunft, Vier Augen und Unveraenderbarkeit.

Bis 01.01.2027 rechnete die Vorschau mit den Tarifzonen 2023 und dem Grundfreibetrag 2025, zog den Grundfreibetrag
doppelt ab, erhob den Soli ab 18,33 EUR Lohnsteuer und kannte kein Jahr 2027. Die Werte standen als Konstanten im
Code; seit der Nutzerentscheidung vom 01.01.2027 stehen sie in ``domain_hr.lohn_parameter``.
"""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.services import lohn_service as ls
from app.services.lohn_parameter_service import lade_parametersatz
from lohn_beispielsatz import BEISPIEL_2025, BEISPIEL_2026

DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe")


# ── Rechenregeln (ohne Datenbank) ────────────────────────────────────────────────────────────────────────────────

@pytest.mark.unit
@pytest.mark.parametrize("params", [BEISPIEL_2025, BEISPIEL_2026], ids=["2025", "2026"])
def test_tarif_ist_an_den_zonengrenzen_stetig(params):
    for grenze in (params.tarif_zone2_bis, params.tarif_zone3_bis, params.tarif_zone4_bis):
        davor = ls._einkommensteuer_jahr(grenze, params)
        danach = ls._einkommensteuer_jahr(grenze + 1, params)
        assert Decimal("0") <= danach - davor <= Decimal("1"), (params.year, grenze)


@pytest.mark.unit
def test_grundfreibetrag_ist_steuerfrei_und_nur_einmal_abgezogen():
    p = BEISPIEL_2026
    assert ls._einkommensteuer_jahr(p.grundfreibetrag_year, p) == 0
    assert ls._einkommensteuer_jahr(p.grundfreibetrag_year + 100, p) > 0
    r = ls.berechne_netto(4000, 1, hat_kinder=True, kirchensteuersatz=0, zusatzbeitrag_kv=0.029, params=p)
    assert Decimal("450") < r.lohnsteuer < Decimal("600")


@pytest.mark.unit
def test_steuerklasse_drei_splittet_und_fuenf_ohne_grundfreibetrag():
    sk1, sk3, sk5 = (ls.berechne_netto(4000, sk, hat_kinder=True, kirchensteuersatz=0, params=BEISPIEL_2026)
                     for sk in (1, 3, 5))
    assert sk3.lohnsteuer < sk1.lohnsteuer < sk5.lohnsteuer


@pytest.mark.unit
def test_soli_erst_ueber_der_freigrenze_und_gemildert():
    p = BEISPIEL_2026
    frei = p.soli_freigrenze_year / 12
    assert ls._solidarity_surcharge(Decimal("500.00"), p) == 0
    assert ls._solidarity_surcharge(frei, p) == 0
    assert ls._solidarity_surcharge(frei + 10, p) == ls._money(Decimal("10") * Decimal("0.119"))
    assert ls._solidarity_surcharge(Decimal("10000"), p) == ls._money(Decimal("10000") * Decimal("0.055"))


@pytest.mark.unit
def test_abschluss_lehnt_entwurf_und_fremdes_jahr_ab():
    mitarbeiter = [ls.PayrollEmployeeInput(employee_ref="E1", gross=Decimal("4000"), tax_class=1)]
    from dataclasses import replace
    with pytest.raises(ValueError, match="Entwurf"):
        ls.build_payroll_closeout("2026-01", mitarbeiter, replace(BEISPIEL_2026, steuer_status=ls.STATUS_ENTWURF))
    with pytest.raises(ValueError, match="Jahr des Parametersatzes"):
        ls.build_payroll_closeout("2027-01", mitarbeiter, BEISPIEL_2026)


# ── Parametertabelle (Pruefstand) ────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def db():
    from testgrenze import pruefstand_erlaubt

    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    try:
        yield s
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _zeile(db, **werte) -> str:
    spalten = dict(schluessel="kv_additional_rate_avg", block="beitragssaetze", wert=Decimal("0.031"), einheit="Satz",
                   gueltig_ab=date(2027, 1, 1), gueltig_bis=None, anwendbar_ab_periode=None, status="enacted",
                   szenario="verbindlich", rueckrechnung_grundlage=None,
                   quelle_fundstelle="Test", ersetzt_id=None, erfasst_von="erfasser",
                   freigegeben_von="pruefer", freigegeben_am=sa.func.now())
    spalten.update(werte)
    if spalten["anwendbar_ab_periode"] is None:
        spalten["anwendbar_ab_periode"] = spalten["gueltig_ab"].replace(day=1)
    tabelle = sa.table("lohn_parameter", *[sa.column(k) for k in [*spalten, "id"]], schema="domain_hr")
    return db.execute(sa.insert(tabelle).values(**spalten).returning(tabelle.c.id)).scalar_one()


@pytest.mark.integration
@pytest.mark.parametrize("monat", [date(2025, 1, 1), date(2026, 6, 1)], ids=["2025", "2026"])
def test_startwerte_2025_und_2026_rechnen_wie_die_beispielsaetze(db, monat):
    satz = lade_parametersatz(db, monat)
    beispiel = BEISPIEL_2025 if monat.year == 2025 else BEISPIEL_2026
    for feld in ("grundfreibetrag_year", "tarif_zone3_sockel", "soli_freigrenze_year", "bbg_kv_pv_month",
                 "kv_additional_rate_avg"):
        assert getattr(satz, feld) == getattr(beispiel, feld), feld
    assert satz.status_je_block() == {"sozialversicherung": "enacted", "lohnsteuer": "enacted",
                                      "beitragssaetze": "enacted"}
    assert satz.version.startswith(f"DE-PAYROLL-{monat:%Y-%m}-PREVIEW-")


@pytest.mark.integration
def test_2027_sv_aus_der_verordnung_steuer_im_uebergang_beitragssaetze_ungeprueft(db):
    p = lade_parametersatz(db, date(2027, 1, 1))
    assert (p.bbg_kv_pv_month, p.bbg_rv_alv_month, p.bbg_knappschaft_month) == (
        Decimal("6375.00"), Decimal("8850.00"), Decimal("10900.00"))
    assert p.bezugsgroesse_month == Decimal("4130.00")
    assert (p.jaeg_year, p.jaeg_6_7_year, p.jaeg_6_8_year) == (Decimal("84150"), Decimal("72900"), Decimal("80550"))
    assert p.grundfreibetrag_year == BEISPIEL_2026.grundfreibetrag_year
    assert p.status_je_block() == {"sozialversicherung": "enacted", "lohnsteuer": "transitional",
                                   "beitragssaetze": "unverified"}
    r = ls.berechne_netto(4000, 1, kirchensteuersatz=0, params=p)
    assert {"LOHNSTEUER_UEBERGANG_KORREKTUR_41C", "BEITRAGSSAETZE_PRUEFEN"} <= set(r.external_gates)
    assert any("41c" in q for q in p.source_refs)


@pytest.mark.integration
def test_entwurf_nur_als_gewaehltes_szenario(db):
    entwurf = lade_parametersatz(db, date(2027, 3, 1), ls.SZENARIO_ENTWURF)
    assert entwurf.grundfreibetrag_year == Decimal("12564.00")
    assert entwurf.steuer_status == ls.STATUS_ENTWURF
    assert "-ENTWURF-" in entwurf.version
    assert lade_parametersatz(db, date(2027, 3, 1)).grundfreibetrag_year == Decimal("12348.00")
    with pytest.raises(ValueError, match="Entwurfs"):
        lade_parametersatz(db, date(2026, 3, 1), ls.SZENARIO_ENTWURF)


@pytest.mark.integration
def test_vor_2025_fehlen_parameter(db):
    with pytest.raises(ValueError, match="es fehlen"):
        lade_parametersatz(db, date(2024, 12, 1))


@pytest.mark.integration
def test_unterjaehrige_aenderung_ersetzt_die_offene_zeile(db):
    alt = db.execute(sa.text(
        "SELECT id FROM domain_hr.lohn_parameter WHERE schluessel = 'kv_additional_rate_avg' "
        "AND gueltig_ab = '2027-01-01' AND szenario = 'verbindlich' AND NOT EXISTS "
        "(SELECT 1 FROM domain_hr.lohn_parameter n WHERE n.ersetzt_id = lohn_parameter.id)")).scalar_one()
    # Die offene Zeile wird durch eine begrenzte ersetzt, ab Juli gilt ein neuer Wert.
    _zeile(db, wert=Decimal("0.029"), gueltig_bis=date(2027, 6, 30), status="unverified", ersetzt_id=alt)
    _zeile(db, wert=Decimal("0.031"), gueltig_ab=date(2027, 7, 1))
    assert lade_parametersatz(db, date(2027, 6, 1)).kv_additional_rate_avg == Decimal("0.029")
    juli = lade_parametersatz(db, date(2027, 7, 1))
    assert juli.kv_additional_rate_avg == Decimal("0.031")
    assert juli.beitragssaetze_status == "unverified"  # die anderen Saetze bleiben ungeprueft


@pytest.mark.integration
def test_zwei_gleichzeitig_gueltige_zeilen_halten_die_vorschau_an(db):
    _zeile(db, wert=Decimal("0.033"))
    with pytest.raises(ValueError, match="mehrdeutig"):
        lade_parametersatz(db, date(2027, 2, 1))


@pytest.mark.integration
def test_nicht_freigegebene_zeile_gilt_nicht(db):
    _zeile(db, wert=Decimal("0.5"), gueltig_ab=date(2027, 2, 1), freigegeben_von=None, freigegeben_am=None)
    assert lade_parametersatz(db, date(2027, 2, 1)).kv_additional_rate_avg == Decimal("0.029")


@pytest.mark.integration
def test_vier_augen_erfasser_gibt_nicht_selbst_frei(db):
    with pytest.raises(sa.exc.IntegrityError):
        with db.begin_nested():
            _zeile(db, freigegeben_von="erfasser")


@pytest.mark.integration
def test_freigegebene_zeile_ist_unveraenderlich_und_nicht_loeschbar(db):
    neu = _zeile(db, freigegeben_von=None, freigegeben_am=None, gueltig_ab=date(2030, 1, 1))
    with pytest.raises(sa.exc.DBAPIError, match="nur die Freigabe"):
        with db.begin_nested():
            db.execute(sa.text("UPDATE domain_hr.lohn_parameter SET wert = 1 WHERE id = :i"), {"i": neu})
    db.execute(sa.text("UPDATE domain_hr.lohn_parameter SET freigegeben_von = 'pruefer', freigegeben_am = now() "
                       "WHERE id = :i"), {"i": neu})
    with pytest.raises(sa.exc.DBAPIError, match="unveraenderlich"):
        with db.begin_nested():
            db.execute(sa.text("UPDATE domain_hr.lohn_parameter SET freigegeben_von = 'dritter' WHERE id = :i"),
                       {"i": neu})
    with pytest.raises(sa.exc.DBAPIError, match="nicht geloescht"):
        with db.begin_nested():
            db.execute(sa.text("DELETE FROM domain_hr.lohn_parameter WHERE id = :i"), {"i": neu})


@pytest.mark.integration
def test_rueckwirkender_tarif_laesst_den_januar_mit_seinem_stand_nachrechenbar(db):
    """PAP-Update zum 1. Januar, im Mai eingespielt: Januar-Lauf bleibt, die Rueckrechnung im Mai nimmt den neuen Wert."""
    alt = db.execute(sa.text(
        "SELECT id FROM domain_hr.lohn_parameter WHERE schluessel = 'grundfreibetrag_year' "
        "AND gueltig_ab = '2027-01-01' AND szenario = 'verbindlich' AND NOT EXISTS "
        "(SELECT 1 FROM domain_hr.lohn_parameter n WHERE n.ersetzt_id = lohn_parameter.id)")).scalar_one()
    _zeile(db, schluessel="grundfreibetrag_year", block="lohnsteuer", wert=Decimal("12600.00"), einheit="EUR/Jahr",
           anwendbar_ab_periode=date(2027, 5, 1), rueckrechnung_grundlage="§ 41c Abs. 1 EStG", ersetzt_id=alt)
    januar_wie_versandt = lade_parametersatz(db, date(2027, 1, 1))
    assert januar_wie_versandt.grundfreibetrag_year == Decimal("12348.00")
    assert not januar_wie_versandt.rueckrechnung
    januar_neu = lade_parametersatz(db, date(2027, 1, 1), stand=date(2027, 5, 1))
    assert januar_neu.grundfreibetrag_year == Decimal("12600.00")
    assert januar_neu.rueckrechnung == ("grundfreibetrag_year: § 41c Abs. 1 EStG",)
    assert "RUECKRECHNUNG_ERFORDERLICH" in ls.berechne_netto(4000, 1, params=januar_neu).external_gates
    # Der Mai selbst rechnet regulaer mit dem neuen Wert, ohne Rueckrechnung.
    mai = lade_parametersatz(db, date(2027, 5, 1))
    assert (mai.grundfreibetrag_year, mai.rueckrechnung) == (Decimal("12600.00"), ())
    assert januar_neu.version != januar_wie_versandt.version


@pytest.mark.integration
def test_rueckwirkung_ohne_grundlage_wird_abgewiesen(db):
    with pytest.raises(sa.exc.IntegrityError):
        with db.begin_nested():
            _zeile(db, gueltig_ab=date(2030, 1, 1), anwendbar_ab_periode=date(2030, 5, 1))


@pytest.mark.integration
def test_stand_vor_dem_monat_ist_ein_fehler(db):
    with pytest.raises(ValueError, match="vor dem Abrechnungsmonat"):
        lade_parametersatz(db, date(2027, 5, 1), stand=date(2027, 1, 1))
