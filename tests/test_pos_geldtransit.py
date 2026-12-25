"""Geldtransit zwischen Kasse und Bank (ADR-FIN-CASH-001 GT-01 bis GT-04): Referenz, Bestaetigung, offene Betraege."""
from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest
from sqlalchemy.exc import DBAPIError
from test_pos_kassentag import _abschliessen, _bewegen, echt, tage  # noqa: F401 - Fixtures
from test_pos_ruecknahme import _verkauft
from test_pos_verkauf import k  # noqa: F401 - k ist die Fixture

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.services.pos_geldtransit import Geldtransit, referenzen_im_text, transitreferenz

pytestmark = pytest.mark.integration


def _auszug(k):  # noqa: F811
    """Bankkonto auf Sachkonto 1200 und ein Kontoauszug."""
    konto, auszug = str(uuid.uuid4()), str(uuid.uuid4())
    gl = str(uuid.uuid4())  # das Bankkonto legt der Mandant selbst an, der SKR03-Grundstock kennt es nicht
    k["sql"]("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
             "category, is_active, created_at, updated_at) VALUES (:id, :t, '1200', 'Bank', 'asset', 'current_assets', "
             "true, NOW(), NOW())", id=gl)
    k["sql"]("INSERT INTO domain_erp.bank_accounts (id, tenant_id, account_number, bank_name, iban, bic, currency, balance, "
             "is_active, gl_account_id) VALUES (:id, :t, '1', 'Testbank', 'DE02120300000000202051', 'BYLADEM1001', 'EUR', "
             "0, true, :gl)", id=konto, gl=gl)
    k["sql"]("INSERT INTO domain_erp.bank_statements (id, tenant_id, bank_account_id, account_iban, statement_date, format, "
             "status) VALUES (:id, :t, :k, 'DE02120300000000202051', CURRENT_DATE, 'camt053', 'imported')",
             id=auszug, k=konto)
    return auszug


def _bankzeile(k, auszug, betrag, zweck, tag="CURRENT_DATE"):  # noqa: F811
    zeile = str(uuid.uuid4())
    k["sql"]("INSERT INTO domain_erp.bank_statement_lines (id, tenant_id, statement_id, line_number, booking_date, "
             f"value_date, amount, currency, remittance_info, status) VALUES (:id, :t, :s, 1, {tag}, {tag}, :b, 'EUR', "
             ":z, 'UNMATCHED')", id=zeile, s=auszug, b=D(str(betrag)), z=zweck)
    return zeile


def _salden(k, quelle):  # noqa: F811
    zeilen = k["sql"](
        "SELECT a.account_number, l.debit_amount - l.credit_amount, l.reference FROM domain_erp.journal_entries e "
        "JOIN domain_erp.journal_entry_lines l ON l.journal_entry_id = e.id "
        "JOIN domain_erp.chart_of_accounts a ON a.id = l.account_id WHERE e.tenant_id = :t AND e.source = :q",
        q=quelle).all()
    return [(konto, D(str(betrag)), referenz) for konto, betrag, referenz in zeilen]


def _abgeschlossen_mit_transit(k, echt):  # noqa: F811
    _verkauft(k, ("SYN-FUTTER", 1))
    stand = _bewegen(echt, "entnahme", 150)   # Bareinzahlung zur Bank
    # Die Referenz steht schon vor dem Abschluss an der Bewegung (fuer den Verwendungszweck der Einzahlung)
    assert [str(b["transitreferenz"])[:3] for b in stand["tag"]["bewegungen"]] == ["Non", "GT-"]  # Anfangsbestand ohne
    _bewegen(echt, "einlage", 40)     # Wechselgeld von der Bank
    _abschliessen(echt, "100.69")
    return {v["richtung"]: v for v in Geldtransit(k["db"], k["t"], "fibu").vorgaenge()}


def test_referenz_ist_eindeutig_lesbar_und_im_verwendungszweck_auffindbar():
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    assert transitreferenz(a) != transitreferenz(b) and transitreferenz(a).startswith("GT-")
    assert len(transitreferenz(a)) == 13 and transitreferenz(a) == transitreferenz(a.upper())
    assert referenzen_im_text(f"Einzahlung Filiale {transitreferenz(a).lower()} Safebag 7", None) == {transitreferenz(a)}


def test_abschluss_bucht_jeden_transit_mit_seiner_referenz(k, echt):  # noqa: F811
    vorgaenge = _abgeschlossen_mit_transit(k, echt)
    zur, von = vorgaenge["zur_bank"]["transitreferenz"], vorgaenge["von_der_bank"]["transitreferenz"]
    zeilen = _salden(k, "POS")
    assert ("1361", D("150.00"), zur) in zeilen and ("1000", D("-150.00"), zur) in zeilen
    assert ("1361", D("-40.00"), von) in zeilen and ("1000", D("40.00"), von) in zeilen
    assert vorgaenge["zur_bank"]["offen"] == D("150.00") and vorgaenge["von_der_bank"]["offen"] == D("40.00")


def test_bankgutschrift_bestaetigt_die_einzahlung_bank_an_geldtransit(k, echt):  # noqa: F811
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    zeile = _bankzeile(k, _auszug(k), "150.00", f"Bareinzahlung {zur}")
    transit = Geldtransit(k["db"], k["t"], "fibu")
    [offen] = [v for v in transit.offene() if v["transitreferenz"] == zur]
    assert [v["line_id"] for v in offen["vorschlaege"]] == [zeile]
    ergebnis = transit.bestaetigen(zur, zeile)
    k["db"].commit()
    assert (ergebnis["offen"], ergebnis["bestaetigt"]) == (D("0.00"), D("150.00"))
    assert sorted(_salden(k, "geldtransit")) == [("1200", D("150.00"), zur), ("1361", D("-150.00"), zur)]
    assert k["sql"]("SELECT status FROM domain_erp.bank_statement_lines WHERE id = :id", id=zeile).scalar() == "MATCHED"
    assert zur not in {v["transitreferenz"] for v in transit.offene()}


def test_wechselgeld_wird_mit_der_bankbelastung_bestaetigt(k, echt):  # noqa: F811
    von = _abgeschlossen_mit_transit(k, echt)["von_der_bank"]["transitreferenz"]
    auszug = _auszug(k)
    transit = Geldtransit(k["db"], k["t"], "fibu")
    with pytest.raises(ValidationFailedError, match="Belastung"):
        transit.bestaetigen(von, _bankzeile(k, auszug, "40.00", von))
    transit.bestaetigen(von, _bankzeile(k, auszug, "-40.00", von))
    assert sorted(_salden(k, "geldtransit")) == [("1200", D("-40.00"), von), ("1361", D("40.00"), von)]


def test_bankzeile_bestaetigt_genau_einmal_und_nie_ueber_den_offenen_betrag(k, echt):  # noqa: F811
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    auszug = _auszug(k)
    transit = Geldtransit(k["db"], k["t"], "fibu")
    with pytest.raises(ValidationFailedError, match="uebersteigt"):
        transit.bestaetigen(zur, _bankzeile(k, auszug, "150.01", zur))
    teil = _bankzeile(k, auszug, "100.00", zur)
    assert transit.bestaetigen(zur, teil)["offen"] == D("50.00")  # Teilbetrag bleibt offen (GT-04)
    with pytest.raises(ConflictError):
        transit.bestaetigen(zur, teil)
    with pytest.raises(EntityNotFoundError):
        transit.bestaetigen("GT-0000000000", _bankzeile(k, auszug, "50.00", zur))


def test_bestaetigung_bucht_zum_buchungstag_der_bank(k, echt):  # noqa: F811
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    zeile = _bankzeile(k, _auszug(k), "150.00", zur, tag="CURRENT_DATE + 3")
    Geldtransit(k["db"], k["t"], "fibu").bestaetigen(zur, zeile)
    tag = k["sql"]("SELECT entry_date = CURRENT_DATE + 3 FROM domain_erp.journal_entries "
                   "WHERE tenant_id = :t AND source = 'geldtransit'").scalar_one()
    assert tag is True


def test_abgleich_bleibt_unveraendert(k, echt):  # noqa: F811
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    Geldtransit(k["db"], k["t"], "fibu").bestaetigen(zur, _bankzeile(k, _auszug(k), "150.00", zur))
    k["db"].commit()
    with pytest.raises(DBAPIError, match="fortgeschrieben"):
        k["sql"]("DELETE FROM domain_pos.pos_transit_abgleiche WHERE tenant_id = :t")
    k["db"].rollback()


def test_testtag_hat_keinen_transit(k, tage):  # noqa: F811
    stand = _bewegen(tage, "entnahme", 10)
    _abschliessen(tage, str(stand["tag"]["bestand"]))
    assert Geldtransit(k["db"], k["t"], "fibu").vorgaenge() == []


def test_bestaetigung_ohne_angabe_nimmt_die_eine_bankzeile_mit_der_referenz(k, echt):  # noqa: F811
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    auszug = _auszug(k)
    transit = Geldtransit(k["db"], k["t"], "fibu")
    with pytest.raises(ValidationFailedError, match="keine Bankzeile"):
        transit.bestaetigen(zur)
    _bankzeile(k, auszug, "150.00", f"Einzahlung {zur}")
    assert transit.bestaetigen(zur)["offen"] == D("0.00")


def test_maske_geldtransit_bestaetigt_ueber_den_fibu_weg():
    from app.core.screen_definitions_cluster_fibu import build_finance_geldtransit

    maske = build_finance_geldtransit()
    text = repr(maske)
    assert "/api/v1/finance/geldtransit'" in text
    assert "/api/v1/finance/geldtransit/{entity_id}/bestaetigen" in text and "forbiddenForAgents" in text


# --- ABN-01 (23.12.2026): Konten, Storno, automatischer Abgleich, Pruefkorb, Doppelimport, Jahreswechsel -----------

def _bankkonto(k, nummer, iban):  # noqa: F811
    """Weiteres Bankkonto mit eigenem Sachkonto und Kontoauszug."""
    gl, konto, auszug = (str(uuid.uuid4()) for _ in range(3))
    k["sql"]("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
             "category, is_active, created_at, updated_at) VALUES (:id, :t, :nr, 'Bank 2', 'asset', 'current_assets', "
             "true, NOW(), NOW())", id=gl, nr=nummer)
    k["sql"]("INSERT INTO domain_erp.bank_accounts (id, tenant_id, account_number, bank_name, iban, bic, currency, balance, "
             "is_active, gl_account_id) VALUES (:id, :t, '2', 'Zweitbank', :iban, 'BYLADEM1001', 'EUR', 0, true, :gl)",
             id=konto, iban=iban, gl=gl)
    k["sql"]("INSERT INTO domain_erp.bank_statements (id, tenant_id, bank_account_id, account_iban, statement_date, format, "
             "status) VALUES (:id, :t, :k, :iban, CURRENT_DATE, 'camt053', 'imported')", id=auszug, k=konto, iban=iban)
    return auszug


def test_kontenfunktionen_der_kasse_teilen_sich_kein_konto():
    from app.services.pos_accounting_service import KONTEN_JE_RAHMEN, pruefe_kassenkonten
    from dataclasses import replace

    for rahmen, konten in KONTEN_JE_RAHMEN.items():
        pruefe_kassenkonten(konten)
        assert (konten.bank, konten.karte) == {"SKR03": ("1361", "1360"), "SKR04": ("1461", "1460")}[rahmen]
    with pytest.raises(ValueError, match="zugleich 'bank' und 'karte'"):
        pruefe_kassenkonten(replace(KONTEN_JE_RAHMEN["SKR03"], karte="1361"))


def test_storno_bucht_gegen_gibt_die_bankzeile_frei_und_bleibt_fest(k, echt):  # noqa: F811
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    zeile = _bankzeile(k, _auszug(k), "150.00", zur)
    transit = Geldtransit(k["db"], k["t"], "fibu")
    transit.bestaetigen(zur, zeile)
    with pytest.raises(ValidationFailedError, match="Begruendung"):
        transit.stornieren(zur, zeile, " ")
    nach = transit.stornieren(zur, zeile, "falsche Referenz zugeordnet")
    k["db"].commit()
    assert (nach["offen"], nach["bestaetigt"]) == (D("150.00"), D("0"))
    assert k["sql"]("SELECT status FROM domain_erp.bank_statement_lines WHERE id = :id", id=zeile).scalar() == "UNMATCHED"
    assert k["sql"]("SELECT count(*) FROM domain_erp.journal_entries WHERE tenant_id = :t AND source = 'reversal' "
                    "AND reference = :r", r=zur).scalar() == 1
    with pytest.raises(EntityNotFoundError):  # schon storniert
        transit.stornieren(zur, zeile, "noch einmal")
    assert transit.bestaetigen(zur, zeile)["offen"] == D("0.00")  # dieselbe Zeile neu zuordnen: Folge 1
    k["db"].commit()
    with pytest.raises(DBAPIError, match="fortgeschrieben"):
        k["sql"]("DELETE FROM domain_pos.pos_transit_storni WHERE tenant_id = :t")
    k["db"].rollback()


def test_doppelimport_derselben_einzahlung_bucht_nur_einmal(k, echt):  # noqa: F811
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    auszug = _auszug(k)
    erste, zweite = _bankzeile(k, auszug, "150.00", zur), _bankzeile(k, auszug, "150.00", zur)
    transit = Geldtransit(k["db"], k["t"], "fibu")
    assert transit.automatisch_abgleichen() == []  # zwei Treffer: nicht eindeutig, nichts geraten
    transit.bestaetigen(zur, erste)
    with pytest.raises(ValidationFailedError, match="uebersteigt"):  # nichts mehr offen
        transit.bestaetigen(zur, zweite)
    assert len(_salden(k, "geldtransit")) == 2


def test_automatischer_abgleich_nur_bei_eindeutigem_treffer(k, echt):  # noqa: F811
    vorgaenge = _abgeschlossen_mit_transit(k, echt)
    zur, von = vorgaenge["zur_bank"]["transitreferenz"], vorgaenge["von_der_bank"]["transitreferenz"]
    auszug = _auszug(k)
    _bankzeile(k, auszug, "150.00", f"Einzahlung {zur}")
    _bankzeile(k, auszug, "-39.00", f"Wechselgeld {von}")  # Betrag passt nicht: bleibt zur Klaerung
    erledigt = Geldtransit(k["db"], k["t"], "fibu").automatisch_abgleichen()
    assert [e["transitreferenz"] for e in erledigt] == [zur]
    assert k["sql"]("SELECT auto_matched FROM domain_erp.bank_matches WHERE tenant_id = :t "
                    "AND match_type = 'KASSENTRANSIT'").scalar_one() is True


def test_teilbetrag_und_alter_transit_landen_im_pruefkorb(k, echt):  # noqa: F811
    from datetime import date, timedelta

    vorgaenge = _abgeschlossen_mit_transit(k, echt)
    zur, von = vorgaenge["zur_bank"], vorgaenge["von_der_bank"]
    transit = Geldtransit(k["db"], k["t"], "fibu")
    transit.bestaetigen(zur["transitreferenz"], _bankzeile(k, _auszug(k), "149.50", zur["transitreferenz"]))
    tag = von["datum"] if isinstance(von["datum"], date) else date.fromisoformat(str(von["datum"]))

    def zustand() -> str:
        # Der Test kippte selten (24.12.2026) ohne gesicherte Meldung: bei Rot zeigt er Vorgaenge und Befunde.
        offen = [(v["transitreferenz"], v["richtung"], str(v["datum"]), str(v["offen"])) for v in transit.vorgaenge()]
        funde = k["sql"]("SELECT code, subject_id, amount FROM domain_docflow.control_findings WHERE tenant_id = :t "
                         "AND subject_type = 'kassentransit' ORDER BY code").all()
        return f"tag={tag} vorgaenge={offen} befunde={[tuple(map(str, f)) for f in funde]}"

    assert transit.kontrolle(tag + timedelta(days=4)) == 0, zustand()
    assert transit.kontrolle(tag + timedelta(days=5)) == 2, zustand()  # beide noch offen (0,50 und 40,00)
    assert transit.kontrolle(tag + timedelta(days=9)) == 0, zustand()  # einmal je Vorgang
    befunde = dict(k["sql"]("SELECT code, count(*) FROM domain_docflow.control_findings WHERE tenant_id = :t "
                            "AND subject_type = 'kassentransit' GROUP BY code").all())
    assert befunde == {"transit_differenz": 1, "transit_offen": 2}, zustand()


def test_eigenes_transitkonto_der_kasse_und_zweites_bankkonto(k, echt):  # noqa: F811
    k["sql"]("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
             "category, is_active, created_at, updated_at) VALUES (:id, :t, '1362', 'Geldtransit Filiale', 'asset', "
             "'current_assets', true, NOW(), NOW())", id=str(uuid.uuid4()))
    k["sql"]("UPDATE domain_docflow.pos_fiscal_provider_configs SET settings = COALESCE(settings, '{}'::jsonb) "
             "|| '{\"konten\": {\"bank\": \"1362\"}}'::jsonb WHERE tenant_id = :t")
    k["db"].commit()
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    assert ("1362", D("150.00"), zur) in _salden(k, "POS")
    Geldtransit(k["db"], k["t"], "fibu").bestaetigen(zur, _bankzeile(
        k, _bankkonto(k, "1201", "DE89370400440532013000"), "150.00", zur))
    assert sorted(_salden(k, "geldtransit")) == [("1201", D("150.00"), zur), ("1362", D("-150.00"), zur)]


def test_offener_transit_ueber_den_jahreswechsel_bucht_ins_neue_jahr(k, echt):  # noqa: F811
    zur = _abgeschlossen_mit_transit(k, echt)["zur_bank"]["transitreferenz"]
    zeile = _bankzeile(k, _auszug(k), "150.00", zur, tag="make_date(extract(year FROM CURRENT_DATE)::int + 1, 1, 2)")
    Geldtransit(k["db"], k["t"], "fibu").bestaetigen(zur, zeile)
    jahr, periode = k["sql"]("SELECT extract(year FROM entry_date)::int - extract(year FROM CURRENT_DATE)::int, period "
                             "FROM domain_erp.journal_entries WHERE tenant_id = :t AND source = 'geldtransit'").one()
    assert jahr == 1 and periode.endswith("-01")


def test_endpunkte_uebersicht_abgleich_storno_und_pruefkorb(k, echt):  # noqa: F811
    from fastapi import HTTPException

    from app.api.v1.endpoints import finance_geldtransit as api

    vorgaenge = _abgeschlossen_mit_transit(k, echt)
    zur = vorgaenge["zur_bank"]["transitreferenz"]
    zeile = _bankzeile(k, _auszug(k), "150.00", f"Einzahlung {zur}")
    nutzer = {"sub": "fibu"}
    assert {t["transitreferenz"] for t in api.uebersicht(k["t"], k["db"])} >= {zur}
    assert api.abgleichen(k["t"], k["db"], nutzer) == {"anzahl": 1}
    with pytest.raises(HTTPException) as fehler:  # schon bestaetigt: nichts mehr offen
        api.bestaetigen(zur, api.TransitBestaetigung(line_id=zeile), k["t"], k["db"], nutzer)
    assert fehler.value.status_code in (404, 409, 422)
    storno = api.stornieren(zur, api.TransitStorno(line_id=zeile, grund="falsch zugeordnet"), k["t"], k["db"], nutzer)
    assert storno["offen"] == D("150.00")
    with pytest.raises(HTTPException) as fehler:  # zweites Storno
        api.stornieren(zur, api.TransitStorno(line_id=zeile, grund="noch einmal"), k["t"], k["db"], nutzer)
    assert fehler.value.status_code == 404
    assert api.kontrolle(k["t"], k["db"]) == {"anzahl": 0}  # heute ist nichts fuenf Tage alt
