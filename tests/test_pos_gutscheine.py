"""Gutscheine der Kasse: verkaufen, einloesen, stornieren, Tagesabschluss (ADR kasse-neuaufbau-20261221, K6a).

Geprueft auf ``valeo_probe`` mit zurueckgerollten Zeilen; nur synthetische Daten.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy.exc import DBAPIError
from test_pos_kassentag import _abschliessen, _buchung, echt  # noqa: F401 - echt ist die Fixture
from test_pos_ruecknahme import _zurueck
from test_pos_verkauf import _beginnen, k  # noqa: F401 - k ist die Fixture

from app.core.business_time import business_today
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.services.fiscalization.providers import FiscalProviderError, FiskalyProvider, SimulationProvider
from app.services.fiscalization.service import FiscalizationService
from app.services.pos_gutschein import KassenGutscheine, code_normalisieren, gueltig_bis
from app.services.pos_kassentag import Kassentage
from app.services.pos_ruecknahme import KassenRuecknahme
from app.services.pos_verkauf import KassenVerkauf


@pytest.fixture
def g(k):  # noqa: F811
    return KassenGutscheine(k["db"], k["t"], "anna")


def _verkaufen(g, wert, zahlart="bar", vorgang=None):
    return g.verkaufen(wert=D(str(wert)), zahlart=zahlart, vorgang=vorgang or uuid.uuid4().hex)


def _tse(k, transaktion):  # noqa: F811
    return k["sql"]("SELECT state, transaction_type, payment_breakdown, vat_breakdown, gross_total "
                    "FROM domain_docflow.pos_fiscal_transactions WHERE tenant_id = :t AND transaction_id = :x",
                    x=transaktion).mappings().one()


def _bezahlen(k, bon, *zahlungen):  # noqa: F811
    return k["kasse"].abschliessen(bon["id"], [
        {"art": art, "betrag": D(str(betrag)), **({"code": code} if code else {})} for art, betrag, code in zahlungen])


def test_verkaufter_gutschein_ist_signiert_und_nicht_steuerbar(k, g):  # noqa: F811
    vorher = Kassentage(k["db"], k["t"], "anna").stand()["tag"]["bestand"]
    druck = _verkaufen(g, "25")
    assert code_normalisieren(druck["code"]) == druck["code"]
    assert (druck["wert"], druck["restwert"], druck["status"], druck["einloesbar"]) == (D("25"), D("25"), "offen", True)
    assert druck["gueltig_bis"] == date(business_today().year + 3, 12, 31)
    assert druck["tse"]["zustand"] == "FINISHED" and druck["zahlungen"] == [{"art": "bar", "betrag": D("25")}]
    tse = _tse(k, druck["id"])
    assert (tse["transaction_type"], tse["payment_breakdown"], tse["vat_breakdown"]) == (
        "GUTSCHEIN", {"BAR": "25"}, {"gutschein_ausgabe": "25"})
    umsatz = FiscalizationService(k["db"], k["t"]).daily_summary(business_today())
    assert (umsatz["gutscheine_ausgegeben"], umsatz["gutscheine_eingeloest"], umsatz["gross_by_rate"]) == (
        D("25"), D("0"), {})  # kein Erloes, keine 0-%-Zeile
    assert Kassentage(k["db"], k["t"], "anna").stand()["tag"]["bestand"] == vorher + 25


def test_dieselbe_kennung_gibt_denselben_gutschein(g):
    erst = _verkaufen(g, "10", vorgang="gutschein-vorgang-1")
    assert _verkaufen(g, "99", vorgang="gutschein-vorgang-1")["code"] == erst["code"]
    assert len(g.liste()) == 1


def test_unterbrochener_verkauf_gilt_erst_nach_der_signatur(k, g, monkeypatch):  # noqa: F811
    def stoerung(*_):
        raise RuntimeError("Netz weg")

    monkeypatch.setattr(SimulationProvider, "finish", stoerung)
    with pytest.raises(RuntimeError):
        _verkaufen(g, "15", vorgang="gutschein-vorgang-2")
    k["db"].rollback()
    offen = g.liste()[0]
    assert (offen["signiert"], offen["status"], offen["einloesbar"]) == (False, "unsigniert", False)
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ValidationFailedError, match="noch nicht signiert"):
        _bezahlen(k, bon, ("gutschein", "9.98", offen["code"]))
    k["db"].rollback()
    monkeypatch.undo()
    assert _verkaufen(g, "15", vorgang="gutschein-vorgang-2")["signiert"] is True


def test_verkauf_bei_tse_ausfall_gilt_ohne_signatur(k, g, monkeypatch):  # noqa: F811
    def aus(*_):
        raise FiscalProviderError("TSE antwortet nicht")

    monkeypatch.setattr(SimulationProvider, "start", aus)
    druck = _verkaufen(g, "30")
    assert (druck["tse"]["ausfall"], druck["einloesbar"]) == (True, True)


def test_einloesen_mindert_restwert_und_steht_als_negative_zeile_auf_der_tse(k, g):  # noqa: F811
    gutschein = _verkaufen(g, "20")
    bon = _beginnen(k, ("SYN-ZANGE", 1), ("SYN-FUTTER", 2))  # brutto 9,98 zu 19 % und 21,38 zu 7 %
    bezahlt = _bezahlen(k, bon, ("gutschein", "20", gutschein["code"].replace("-", "").lower()), ("bar", "11.36", None))
    assert bezahlt["status"] == "completed"
    assert bezahlt["zahlungen"] == [{"art": "gutschein", "betrag": D("20"), "code": gutschein["code"]},
                                    {"art": "bar", "betrag": D("11.36")}]
    tse = _tse(k, bon["id"])
    assert tse["payment_breakdown"] == {"BAR": "11.36"}
    assert {s: D(b) for s, b in tse["vat_breakdown"].items()} == {
        "19": D("9.98"), "7": D("21.38"), "gutschein_einloesung": D("-20")}
    stand = g.pruefen(gutschein["code"])
    assert (stand["restwert"], stand["status"], [b["art"] for b in stand["bewegungen"]]) == (
        D("0"), "eingelöst", ["ausgabe", "einloesung"])
    umsatz = FiscalizationService(k["db"], k["t"]).daily_summary(business_today())
    assert umsatz["gutscheine_eingeloest"] == D("20") and umsatz["gross_by_rate"] == {D("19"): D("9.98"), D("7"): D("21.38")}


def test_mehr_als_der_restwert_wird_abgelehnt_und_nichts_abgebucht(k, g):  # noqa: F811
    gutschein = _verkaufen(g, "5")
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ValidationFailedError, match="noch 5.00 €"):
        _bezahlen(k, bon, ("gutschein", "9.98", gutschein["code"]))
    k["db"].rollback()
    assert g.pruefen(gutschein["code"])["restwert"] == D("5")
    assert _bezahlen(k, bon, ("gutschein", "5", gutschein["code"]), ("karte", "4.98", None))["status"] == "completed"


def test_unbekannter_abgelaufener_und_doppelter_gutschein(k, g, monkeypatch):  # noqa: F811
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ValidationFailedError, match="gibt es nicht"):
        _bezahlen(k, bon, ("gutschein", "9.98", "ZZZZ-ZZZZ-ZZZZ"))
    with pytest.raises(ValidationFailedError, match="zwölf Zeichen"):
        _bezahlen(k, bon, ("gutschein", "9.98", "kurz"))
    with pytest.raises(ValidationFailedError, match="zwölf Zeichen"):
        _bezahlen(k, bon, ("gutschein", "9.98", None))
    k["db"].rollback()
    gutschein = _verkaufen(g, "50")
    with pytest.raises(ValidationFailedError, match="zweimal"):
        _bezahlen(k, bon, ("gutschein", "4", gutschein["code"]), ("gutschein", "5.98", gutschein["code"]))
    k["db"].rollback()
    with pytest.raises(EntityNotFoundError):
        g.pruefen("ZZZZ-ZZZZ-ZZZZ")
    frist = gutschein["gueltig_bis"]
    monkeypatch.setattr("app.services.pos_gutschein.business_today", lambda: date(frist.year + 1, 1, 1))
    assert g.pruefen(gutschein["code"])["status"] == "abgelaufen"
    with pytest.raises(ValidationFailedError, match=f"abgelaufen am {frist:%d.%m.%Y}"):
        _bezahlen(k, bon, ("gutschein", "9.98", gutschein["code"]))


def test_storno_bucht_den_betrag_auf_den_gutschein_zurueck(k, g):  # noqa: F811
    gutschein = _verkaufen(g, "10")
    bon = _bezahlen(k, _beginnen(k, ("SYN-ZANGE", 1)), ("gutschein", "9.98", gutschein["code"]))
    assert g.pruefen(gutschein["code"])["restwert"] == D("0.02")
    storno = KassenRuecknahme(k["db"], k["t"], "anna").zuruecknehmen(
        bon["id"], art="storno", grund="falsch gebucht", vorgang=uuid.uuid4().hex)
    assert storno["zahlungen"] == [{"art": "gutschein", "betrag": D("-9.98"), "code": gutschein["code"]}]
    stand = g.pruefen(gutschein["code"])
    assert (stand["restwert"], [b["art"] for b in stand["bewegungen"]]) == (D("10"), ["ausgabe", "einloesung", "rueckbuchung"])
    tse = _tse(k, storno["id"])
    assert (tse["payment_breakdown"], tse["vat_breakdown"]) == ({}, {"19": "-9.98", "gutschein_einloesung": "9.98"})


def test_rueckgabe_eines_mit_gutschein_bezahlten_bons_erstattet_bar(k, g):  # noqa: F811
    gutschein = _verkaufen(g, "10")
    bon = _bezahlen(k, _beginnen(k, ("SYN-ZANGE", 1)), ("gutschein", "9.98", gutschein["code"]))
    zurueck = _zurueck(KassenRuecknahme(k["db"], k["t"], "anna"), bon, (1, 1))
    assert zurueck["zahlungen"] == [{"art": "bar", "betrag": D("-9.98")}]
    assert g.pruefen(gutschein["code"])["restwert"] == D("0.02")


def test_notbetrieb_kennt_keinen_gutschein():
    with pytest.raises(ValidationFailedError, match=r"\(bar, karte\)"):
        KassenVerkauf._zahlungen_pruefen([{"art": "gutschein", "betrag": "5", "code": "AAAA-BBBB-CCCC"}], D("5"))


def test_verkauf_braucht_kennung_wert_und_zahlart(g):
    with pytest.raises(ValidationFailedError, match="Vorgangskennung"):
        g.verkaufen(wert=D("5"), zahlart="bar", vorgang="kurz")
    for wert in ("0", "10000.01", "1.005"):
        with pytest.raises(ValidationFailedError, match="10.000"):
            _verkaufen(g, wert)
    with pytest.raises(ValidationFailedError, match="bar oder mit Karte"):
        _verkaufen(g, "5", zahlart="gutschein")


def test_ohne_geoeffnete_kasse_kein_gutscheinverkauf(k, g):  # noqa: F811
    _abschliessen(Kassentage(k["db"], k["t"], "anna"), "100")
    with pytest.raises(ConflictError, match="nicht geöffnet"):
        _verkaufen(g, "5")


def test_gutschein_und_konto_werden_nur_fortgeschrieben(k, g):  # noqa: F811
    _verkaufen(g, "5")
    for tabelle in ("pos_gutscheine", "pos_gutschein_bewegungen"):
        with pytest.raises(DBAPIError, match="fortgeschrieben"):
            with k["db"].begin_nested():
                k["sql"](f"UPDATE domain_pos.{tabelle} SET tenant_id = tenant_id WHERE tenant_id = :t")  # nosec B608
        with pytest.raises(DBAPIError, match="fortgeschrieben"):
            with k["db"].begin_nested():
                k["sql"](f"DELETE FROM domain_pos.{tabelle} WHERE tenant_id = :t")  # nosec B608


def test_tagesabschluss_bucht_gutscheine_auf_1700(k, echt):  # noqa: F811
    g = KassenGutscheine(k["db"], k["t"], "anna")
    _verkaufen(g, "50")
    _verkaufen(g, "40", zahlart="karte")
    gutschein = g.liste()[-1]
    _bezahlen(k, _beginnen(k, ("SYN-ZANGE", 1), ("SYN-FUTTER", 2)), ("gutschein", "20", gutschein["code"]),
              ("bar", "11.36", None))
    z = _abschliessen(echt, "261.36", karte_abgerechnet=D("40"))
    assert (z["gutscheine_ausgegeben"], z["gutscheine_eingeloest"], z["umsatz_bar"], z["umsatz_karte"]) == (
        D("90"), D("20"), D("61.36"), D("40"))
    salden = _buchung(k)
    assert sum(salden.values()) == 0
    assert (salden["1700"], salden["1000"], salden["1360"]) == (D("-70"), D("61.36"), D("40"))
    erloes_und_steuer = -sum(b for konto, b in salden.items() if konto not in ("1700", "1000", "1360"))
    assert erloes_und_steuer == D("31.36")  # nur die Ware ist Umsatz


def test_code_und_frist():
    assert code_normalisieren(" ab2c d3ef-4gh5 ") == "AB2C-D3EF-4GH5"
    assert gueltig_bis(date(2026, 1, 1)) == date(2029, 12, 31)


def test_tse_meldet_gutscheine_zum_satz_null():
    from app.services.fiscalization.contracts import FiscalLine, StartTransactionCommand

    befehl = StartTransactionCommand(
        terminal_id="T", cash_register_id="K", client_id="C", transaction_id="x", transaction_type="RECEIPT",
        lines=[FiscalLine(text="Ware", gross_amount=D("30"), vat_rate=D("19")),
               FiscalLine(text="Gutschein", gross_amount=D("-20"), vat_rate=D("0"), gutschein="einloesung")])
    raten = FiskalyProvider._receipt_payload(befehl, "FINISHED")["schema"]["standard_v1"]["receipt"]["amounts_per_vat_rate"]
    assert raten == [{"vat_rate": "NORMAL", "amount": "30.00"}, {"vat_rate": "NULL", "amount": "-20.00"}]  # SIGN DE v2: zwei Nachkommastellen
