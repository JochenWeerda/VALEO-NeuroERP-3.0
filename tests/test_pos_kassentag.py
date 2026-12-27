"""Kassentag: oeffnen, Einlage, Entnahme, Kassensturz und Buchung (ADR kasse-neuaufbau-20261221, Schritt K4).

Geprueft auf ``valeo_probe`` mit zurueckgerollten Zeilen; nur synthetische Daten. Der Echtbetrieb ist ein Provider, der
sich wie die Simulation verhaelt, aber nicht als simuliert meldet; er existiert nur im Test.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import date, timedelta
from decimal import Decimal as D

import pytest
from sqlalchemy.exc import IntegrityError
from test_pos_ruecknahme import _verkauft, _zurueck
from test_pos_verkauf import _beginnen, _setzen, k  # noqa: F401 - k ist die Fixture

from app.core.business_time import business_today
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.services.fiscalization.providers import FiscalProviderError, SimulationProvider
from app.services.fiscalization.service import FiscalizationService
from app.services.pos_accounting_service import KONTEN_JE_RAHMEN, PosClosingAmounts, build_pos_closing_lines
from app.services.pos_kassentag import Kassentage
from app.services.pos_ruecknahme import KassenRuecknahme


class EchteTse(SimulationProvider):
    umgebung = "LIVE"

    def _tx(self, command, state):
        return super()._tx(command, state).model_copy(update={"provider": "fiskaly", "simulated": False})

    def close_cash_point(self, command):
        return super().close_cash_point(command).model_copy(
            update={"provider": "fiskaly", "simulated": False, "status": "COMPLETED"})


@pytest.fixture
def tage(k):  # noqa: F811
    return Kassentage(k["db"], k["t"], "anna")


@pytest.fixture
def echt(k, monkeypatch):  # noqa: F811
    """Echtbetrieb mit SKR03: neuer Mandantenstand ohne den simulierten Kassentag der Fixture."""
    from app.finance.steuerschluessel import richte_skr03_ein

    monkeypatch.setattr(FiscalizationService, "_provider", staticmethod(lambda name: EchteTse()))
    k["sql"]("UPDATE domain_docflow.pos_fiscal_provider_configs SET provider = 'fiskaly', dsfinvk_provider = 'fiskaly', "
             "cash_register_id = 'KASSE-ECHT' WHERE tenant_id = :t")
    k["sql"]("DELETE FROM domain_docflow.pos_fiscal_transactions WHERE tenant_id = :t")
    k["sql"]("DELETE FROM domain_erp.tax_keys WHERE tenant_id = :t")
    richte_skr03_ein(k["db"], k["t"])
    k["db"].commit()
    tage = Kassentage(k["db"], k["t"], "anna")
    tage.oeffnen(D("200"))
    return tage


def _abschliessen(tage, gezaehlt, **mehr):
    return asyncio.run(tage.abschliessen(gezaehlt=D(str(gezaehlt)), **mehr))


def _bewegen(tage, art, betrag, zweck="bank", vorgang=None):
    return tage.bewegen(art=art, zweck=zweck, betrag=D(str(betrag)), grund="Wechselgeld", vorgang=vorgang or uuid.uuid4().hex)


def _gestern(k):  # noqa: F811
    k["sql"]("UPDATE domain_pos.pos_tagesabschluesse SET datum = :d WHERE tenant_id = :t AND status <> 'ABGESCHLOSSEN'",
             d=(business_today() - timedelta(days=1)).isoformat())
    k["sql"]("UPDATE domain_docflow.pos_fiscal_transactions SET business_date = business_date - 1 WHERE tenant_id = :t")


def _buchung(k):  # noqa: F811
    zeilen = k["sql"](
        "SELECT a.account_number, l.debit_amount, l.credit_amount FROM domain_erp.journal_entries e "
        "JOIN domain_erp.journal_entry_lines l ON l.journal_entry_id = e.id "
        "JOIN domain_erp.chart_of_accounts a ON a.id = l.account_id "
        "WHERE e.tenant_id = :t AND e.source = 'POS'").all()
    salden: dict[str, D] = {}
    for konto, soll, haben in zeilen:
        salden[konto] = salden.get(konto, D("0")) + soll - haben
    return salden


def test_ohne_geoeffnete_kasse_kein_bon_und_keine_rueckgabe(k, tage):  # noqa: F811
    bon = _verkauft(k, ("SYN-FUTTER", 1))
    _abschliessen(tage, "110.69")
    with pytest.raises(ConflictError, match="nicht geöffnet"):
        _beginnen(k, ("SYN-FUTTER", 1))
    with pytest.raises(ConflictError, match="nicht geöffnet"):
        _zurueck(KassenRuecknahme(k["db"], k["t"], "anna"), bon, (1, 1))
    with pytest.raises(ConflictError, match="morgen kann wieder"):
        tage.oeffnen()
    stand = tage.stand()
    assert stand["tag"] is None and stand["heute_abgeschlossen"] is True


def test_anfangsbestand_wird_signiert_und_ist_kein_umsatz(k, tage):  # noqa: F811
    stand = tage.stand()["tag"]
    assert (stand["bestand"], stand["bewegungen"][0]["art"], stand["bewegungen"][0]["signiert"]) == (D("100"), "anfangsbestand", True)
    umsatz = tage.fiskal.daily_summary(date.fromisoformat(stand["datum"]))
    assert (umsatz["transaction_count"], umsatz["gross_total"], umsatz["cash_total"], umsatz["incomplete_count"]) == (0, 0, 0, 0)
    assert [tage.journal()[0][f] for f in ("vorgang", "signatur", "zahlarten")] == ["Anfangsbestand", "Signiert", "Bar"]
    with pytest.raises(ConflictError, match="schon geöffnet"):
        tage.oeffnen()


def test_einlage_und_entnahme_buchen_einmal_und_nie_mehr_als_da_ist(k, tage):  # noqa: F811
    _bewegen(tage, "einlage", 50, vorgang="einlage-1")
    stand = _bewegen(tage, "einlage", 50, vorgang="einlage-1")
    assert stand["tag"]["bestand"] == D("150") and len(stand["tag"]["bewegungen"]) == 2
    with pytest.raises(ValidationFailedError, match="nur 150,00"):
        _bewegen(tage, "entnahme", "150.01")
    with pytest.raises(ValidationFailedError, match="Bank"):
        _bewegen(tage, "einlage", 5, zweck="privat")
    with pytest.raises(ValidationFailedError, match="auf den Cent"):
        _bewegen(tage, "entnahme", "1.005")
    assert _bewegen(tage, "entnahme", 150, zweck="privat")["tag"]["bestand"] == D("0")


def test_rueckgabe_zahlt_nicht_mehr_aus_als_in_der_kasse_ist(k, tage):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 1))
    _bewegen(tage, "entnahme", "109.98")
    with pytest.raises(ValidationFailedError, match="So viel Bargeld"):
        _zurueck(KassenRuecknahme(k["db"], k["t"], "anna"), bon, (1, 1))


def test_ausfall_der_tse_bei_einlage_sperrt_den_abschluss_bis_zur_signatur(k, tage, monkeypatch):  # noqa: F811
    def aus(*_):
        raise FiscalProviderError("aus")

    with monkeypatch.context() as m:
        m.setattr(SimulationProvider, "finish", aus)
        with pytest.raises(FiscalProviderError):
            _bewegen(tage, "einlage", 50)
    offen = tage.stand()["tag"]["bewegungen"][-1]
    assert offen["signiert"] is False
    with pytest.raises(ConflictError, match="ohne abgeschlossene TSE-Signatur"):
        _abschliessen(tage, 150)
    assert tage.nachsignieren(offen["id"])["tag"]["bewegungen"][-1]["signiert"] is True
    assert _abschliessen(tage, 150)["einlagen"] == D("50")


def test_abschluss_verlangt_geschlossene_bons_und_begruendete_differenz(k, tage):  # noqa: F811
    bon = _beginnen(k, ("SYN-FUTTER", 1))
    with pytest.raises(ConflictError, match="1 Bon"):
        _abschliessen(tage, 100)
    k["kasse"].abschliessen(bon["id"], [{"art": "karte", "betrag": bon["gesamt"]}])
    with pytest.raises(ValidationFailedError, match="Kassendifferenz -0,50"):
        _abschliessen(tage, "99.50")
    with pytest.raises(ValidationFailedError, match="Kartenterminal meldet 10,00"):
        _abschliessen(tage, 100, karte_abgerechnet=D("10"))
    with pytest.raises(ValidationFailedError, match="Stückelung"):
        _abschliessen(tage, 100, zaehlung={"50": 1})
    z = _abschliessen(tage, "99.50", zaehlung={"50": 1, "20": 2, "5": 1, "2": 2, "0.50": 1}, begruendung="falsch herausgegeben")
    assert (z["soll_bestand"], z["gezaehlt"], z["differenz"]) == (D("100"), D("99.50"), D("-0.50"))
    assert (z["umsatz_bar"], z["umsatz_karte"], z["vorgaenge"], z["z_nr"]) == (D("0"), D("10.69"), 1, 1)
    assert z["verkaeufer"]["name"] == k["t"] and {s: D(b) for s, b in z["steuern"].items()} == {"7": D("10.69")}


def test_journal_nennt_abgebrochene_bons_mit_belegnummer(k, tage):  # noqa: F811
    bon = _beginnen(k, ("SYN-FUTTER", 1))
    k["kasse"].abbrechen(bon["id"], "Kunde kauft nicht")
    zeile = next(z for z in tage.journal() if z["id"] == bon["id"])
    assert (zeile["vorgang"], zeile["signatur"], zeile["receipt_number"]) == ("Abbruch", "Abgebrochen", bon["nummer"])


def test_simulierter_tag_wird_abgeschlossen_aber_nie_gebucht(k, tage):  # noqa: F811
    _verkauft(k, ("SYN-FUTTER", 1))
    z = _abschliessen(tage, "110.69")
    assert z["simuliert"] is True and z["journal_id"] is None and _buchung(k) == {}


def test_abgeschlossener_tag_und_bewegungen_sind_unveraenderlich(k, tage):  # noqa: F811
    _abschliessen(tage, 100)
    for anweisung in ("UPDATE domain_pos.pos_tagesabschluesse SET gezaehlt = 1 WHERE tenant_id = :t",
                      "DELETE FROM domain_pos.pos_tagesabschluesse WHERE tenant_id = :t",
                      "UPDATE domain_pos.pos_kassenbewegungen SET betrag = 1 WHERE tenant_id = :t",
                      "DELETE FROM domain_pos.pos_kassenbewegungen WHERE tenant_id = :t"):
        with pytest.raises(IntegrityError, match="unveraendert"), k["db"].begin_nested():
            k["sql"](anweisung)


def test_endbestand_wird_anfangsbestand_und_alter_tag_sperrt_den_verkauf(k, tage):  # noqa: F811
    bon = _beginnen(k, ("SYN-FUTTER", 1))
    _gestern(k)
    with pytest.raises(ConflictError, match="noch nicht abgeschlossen"):
        _beginnen(k, ("SYN-FUTTER", 1))
    assert "noch nicht abgeschlossen" in tage.stand()["hinderung"]
    bon = _setzen(k, bon, ("SYN-FUTTER", 2))  # der angefangene Bon laesst sich noch zu Ende bringen
    k["kasse"].abschliessen(bon["id"], [{"art": "bar", "betrag": bon["gesamt"]}])
    _abschliessen(tage, "121.00", begruendung="gerundet")
    assert tage.stand()["vortag_bestand"] == D("121.00")
    with pytest.raises(ValidationFailedError, match="Endbestand vom Vortag"):
        tage.oeffnen(D("100"))
    assert tage.oeffnen()["tag"]["anfangsbestand"] == D("121.00")
    assert _beginnen(k, ("SYN-FUTTER", 1))["status"] == "draft"


def test_echter_abschluss_bucht_umsatz_bewegungen_und_differenz(k, echt):  # noqa: F811
    _verkauft(k, ("SYN-FUTTER", 1))  # 10,69 zu 7 %
    _verkauft(k, ("SYN-ZANGE", 1), zahlungen=[{"art": "karte", "betrag": D("9.98")}])  # 19 %
    _bewegen(echt, "einlage", 50)
    _bewegen(echt, "entnahme", 100)
    _bewegen(echt, "entnahme", 20, zweck="privat")
    z = _abschliessen(echt, "140.19", begruendung="Fehlbetrag")
    assert (z["soll_bestand"], z["differenz"], z["simuliert"]) == (D("140.69"), D("-0.50"), False)
    assert _buchung(k) == {
        # ABN-01: Karte auf dem allgemeinen Geldtransit 1360, Bargeld zur und von der Bank auf 1361 (FIBU-03)
        "1000": D("-59.81"), "1360": D("9.98"), "1361": D("50.00"), "1800": D("20.00"), "2150": D("0.50"),
        "8300": D("-9.99"), "1771": D("-0.70"), "8400": D("-8.39"), "1776": D("-1.59")}
    ereignis = k["sql"]("SELECT payload FROM outbox_events WHERE tenant_id = :t "
                        "AND event_type = 'cash_closing.posted'").scalar_one()
    ereignis = ereignis if isinstance(ereignis, dict) else json.loads(ereignis)
    assert "KA-" in json.dumps(ereignis) and z["journal_id"]


def test_rueckgabetag_bucht_mit_vertauschten_seiten(k, echt):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 1))
    _gestern(k)
    _abschliessen(echt, "209.98")
    echt.oeffnen()
    _zurueck(KassenRuecknahme(k["db"], k["t"], "anna"), bon, (1, 1))
    z = _abschliessen(echt, "200")
    assert (z["umsatz_brutto_eur"], z["z_nr"]) == (D("-9.98"), 2)
    assert set(_buchung(k).values()) == {D("0")}  # beide Tage zusammen heben sich auf


def test_fehlendes_konto_haelt_den_abschluss_vor_der_uebermittlung_auf(k, echt, monkeypatch):  # noqa: F811
    _verkauft(k, ("SYN-FUTTER", 1))
    k["sql"]("UPDATE domain_erp.chart_of_accounts SET is_active = false WHERE tenant_id = :t AND account_number = '1000'")
    k["db"].commit()
    monkeypatch.setattr(EchteTse, "close_cash_point", lambda *_: pytest.fail("nicht buchbar und doch uebermittelt"))
    with pytest.raises(ConflictError, match="nicht buchbar"):
        _abschliessen(echt, "210.69")
    k["db"].rollback()
    assert echt.stand()["tag"]["status"] == "OFFEN"


def test_ausfall_des_abschlusses_oeffnet_den_tag_wieder_und_wiederholung_bucht_einmal(k, echt, monkeypatch):  # noqa: F811
    _verkauft(k, ("SYN-FUTTER", 1))

    def aus(*_):
        raise FiscalProviderError("aus")

    with monkeypatch.context() as m:
        m.setattr(EchteTse, "close_cash_point", aus)
        with pytest.raises(FiscalProviderError):
            _abschliessen(echt, "210.69")
    assert echt.stand()["tag"]["status"] == "OFFEN" and _buchung(k) == {}

    # Abbruch nach der Uebermittlung: Die Zaehlung steht, der naechste Aufruf bucht nur noch.
    with monkeypatch.context() as m:
        original, aufrufe = Kassentage._buchen, []

        def einmal(self, *a):
            aufrufe.append(1)
            if len(aufrufe) == 2:
                raise ConflictError("abgebrochen")
            return original(self, *a)

        m.setattr(Kassentage, "_buchen", einmal)
        with pytest.raises(ConflictError, match="abgebrochen"):
            _abschliessen(echt, "210.69")
    k["db"].rollback()
    assert echt.stand()["tag"]["status"] == "IN_ABSCHLUSS"
    with pytest.raises(ConflictError, match="gerade abgeschlossen"):
        _beginnen(k, ("SYN-FUTTER", 1))
    z = _abschliessen(echt, "999")  # die festgehaltene Zaehlung gilt
    assert z["gezaehlt"] == D("210.69") and _buchung(k)["1000"] == D("10.69")


def test_kasse_und_tse_wechseln_nur_bei_geschlossenem_kassentag(k, tage):  # noqa: F811
    with pytest.raises(ValueError, match="abgeschlossenem Kassentag"):
        tage.fiskal._kein_wechsel_am_kassentag("fiskaly", "fiskaly", "KASSE-1", "CLIENT-1")
    tage.fiskal._kein_wechsel_am_kassentag("simulation", "simulation", "KASSE-1", "CLIENT-1")
    _abschliessen(tage, 100)
    tage.fiskal._kein_wechsel_am_kassentag("fiskaly", "fiskaly", "KASSE-1", "CLIENT-1")


def test_unbekannter_abschluss_und_offener_tag_haben_keinen_z_bon(k, tage):  # noqa: F811
    for kennung in ("kein-uuid", str(uuid.uuid4()), tage.stand()["tag"]["id"]):
        with pytest.raises(EntityNotFoundError):
            tage.bericht(kennung)


def test_skr04_ohne_hinterlegtes_konto_nennt_das_feld():
    konten = KONTEN_JE_RAHMEN["SKR04"]
    zeilen = build_pos_closing_lines(PosClosingAmounts(cash_sales=D("10"), card_sales=D("5")), konten)
    assert [(z.account_number, z.debit) for z in zeilen[:2]] == [("1600", D("10")), ("1460", D("5"))]
    with pytest.raises(ValueError, match="'differenz'"):
        build_pos_closing_lines(PosClosingAmounts(cash_difference=D("1")), konten)


@pytest.fixture
def weg(k):  # noqa: F811
    """Echter HTTP-Weg mit der zurueckgerollten Sitzung."""
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import pos_verkauf
    from app.main import app

    app.dependency_overrides[pos_verkauf._kasse] = lambda: k["kasse"]
    try:
        yield TestClient(app, headers={"Authorization": "Bearer dev-token", "X-Tenant-Id": k["t"]})
    finally:
        app.dependency_overrides.pop(pos_verkauf._kasse, None)


def test_weg_ueber_die_schnittstelle(k, weg):  # noqa: F811
    basis = "/api/v1/pos/kassentag"
    stand = weg.get(basis)
    assert stand.status_code == 200, stand.text
    assert D(str(stand.json()["tag"]["bestand"])) == D("100")
    einlage = {"art": "einlage", "betrag": "25", "grund": "Wechselgeld", "vorgang": "weg-einlage-1"}
    assert weg.post(f"{basis}/bewegungen", json=einlage).status_code == 200
    assert weg.post(f"{basis}/bewegungen", json={**einlage, "art": "umsatz"}).status_code == 422
    assert weg.post(f"{basis}/abschliessen", json={"gezaehlt": "125", "umsatz_bar": "1"}).status_code == 422
    ohne_grund = weg.post(f"{basis}/abschliessen", json={"gezaehlt": "120"})
    assert ohne_grund.status_code == 422 and "begründen" in ohne_grund.json()["detail"]
    z = weg.post(f"{basis}/abschliessen", json={"gezaehlt": "125", "zaehlung": {"100": 1, "20": 1, "5": 1}})
    assert z.status_code == 200, z.text
    assert weg.get(f"{basis}/abschluesse").json()[0]["id"] == z.json()["id"]
    assert weg.get(f"{basis}/abschluesse/{z.json()['id']}").json()["zaehlung"] == {"100": 1, "20": 1, "5": 1}
    assert weg.get(f"{basis}/abschluesse/unbekannt").status_code == 404
    assert len(weg.get(f"{basis}/journal").json()) == 2
    assert weg.post(f"{basis}/oeffnen", json={}).status_code == 409


def test_sandbox_tse_ist_testbetrieb_und_produktion_laesst_nur_live_zu(k, monkeypatch):  # noqa: F811
    """ADR-FIN-CASH-001: fiskaly TEST bucht nie; in Produktion gilt nur LIVE, gleich was der Mandant freigibt."""
    monkeypatch.setenv("FISKALY_API_KEY", "k")
    monkeypatch.setenv("FISKALY_API_SECRET", "s")
    monkeypatch.setenv("FISKALY_ENV", "TEST")
    monkeypatch.setenv("APP_ENV", "development")
    k["sql"]("UPDATE domain_docflow.pos_fiscal_provider_configs SET provider = 'fiskaly', dsfinvk_provider = 'fiskaly' "
             "WHERE tenant_id = :t")
    dienst = FiscalizationService(k["db"], k["t"])
    assert dienst.testbetrieb() is True
    assert Kassentage(k["db"], k["t"], "anna")._simuliert(dienst.get_config()) is True
    assert dienst.readiness()["testbetrieb"] is True

    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError, match="nur mit LIVE-TSE"):
        dienst.provider()
    monkeypatch.setenv("FISKALY_ENV", "LIVE")
    assert dienst.provider().umgebung == "LIVE" and dienst.testbetrieb() is False

    k["sql"]("UPDATE domain_docflow.pos_fiscal_provider_configs SET provider = 'simulation', "
             "dsfinvk_provider = 'simulation', simulation_allowed = true WHERE tenant_id = :t")
    with pytest.raises(RuntimeError, match="nur mit LIVE-TSE"):
        dienst.provider()
    assert dienst.readiness()["ready"] is False


def test_kassenbuch_folgt_der_erfassung_auch_wenn_die_serveruhr_zurueckspringt(echt, monkeypatch):
    """27.12.2026: Das Kassenbuch sortierte nach ``erstellt_am`` (Serveruhr). Sprang die Uhr zurueck - die Docker-VM
    stellt sie unter Last ruckartig nach -, stand die erste Einzahlung vor dem Anfangsbestand (test_pos_geldtransit
    kippte so selten). Hier springt die Uhr fuer die zweite Bewegung eine Stunde zurueck."""
    from app.services import pos_kassentag as modul

    zurueck = modul._SQL_BEWEGUNG_NEU.replace("erstellt_von)", "erstellt_von, erstellt_am)").replace(
        ":wer)", ":wer, now() - interval '1 hour')")
    assert zurueck != modul._SQL_BEWEGUNG_NEU  # das Muster muss die echte Anweisung treffen
    monkeypatch.setattr(modul, "_SQL_BEWEGUNG_NEU", zurueck)
    stand = _bewegen(echt, "entnahme", 150)  # echt hat den Tag mit Anfangsbestand eroeffnet
    assert [b["art"] for b in stand["tag"]["bewegungen"]] == ["anfangsbestand", "entnahme"]
