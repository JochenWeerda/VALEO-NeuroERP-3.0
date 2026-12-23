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
    assert ("1360", D("150.00"), zur) in zeilen and ("1000", D("-150.00"), zur) in zeilen
    assert ("1360", D("-40.00"), von) in zeilen and ("1000", D("40.00"), von) in zeilen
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
    assert sorted(_salden(k, "geldtransit")) == [("1200", D("150.00"), zur), ("1360", D("-150.00"), zur)]
    assert k["sql"]("SELECT status FROM domain_erp.bank_statement_lines WHERE id = :id", id=zeile).scalar() == "MATCHED"
    assert zur not in {v["transitreferenz"] for v in transit.offene()}


def test_wechselgeld_wird_mit_der_bankbelastung_bestaetigt(k, echt):  # noqa: F811
    von = _abgeschlossen_mit_transit(k, echt)["von_der_bank"]["transitreferenz"]
    auszug = _auszug(k)
    transit = Geldtransit(k["db"], k["t"], "fibu")
    with pytest.raises(ValidationFailedError, match="Belastung"):
        transit.bestaetigen(von, _bankzeile(k, auszug, "40.00", von))
    transit.bestaetigen(von, _bankzeile(k, auszug, "-40.00", von))
    assert sorted(_salden(k, "geldtransit")) == [("1200", D("-40.00"), von), ("1360", D("40.00"), von)]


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
    assert "/api/v1/finance/geldtransit/offen" in text
    assert "/api/v1/finance/geldtransit/{entity_id}/bestaetigen" in text and "forbiddenForAgents" in text
