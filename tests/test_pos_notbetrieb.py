"""Kasse K5: TSE-Ausfall und Notbetrieb ohne Netz (ADR kasse-neuaufbau-20261221, Entscheidungen 19-22).

Pruefstand ``valeo_probe``, je Test ein eigener Mandant in einer zurueckgerollten Transaktion; nur synthetische Daten.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D

import pytest
from sqlalchemy.exc import DBAPIError
from test_pos_verkauf import _bar, _beginnen, _bestand, k  # noqa: F401 - k ist die Fixture

from app.core.business_time import business_now
from app.core.exceptions import ConflictError, ValidationFailedError
from app.services.fiscalization.contracts import FiscalLine, StartTransactionCommand
from app.services.fiscalization.providers import FiscalProviderError, FiskalyProvider, SimulationProvider
from app.services.pos_kassentag import Kassentage
from app.services.pos_notbetrieb import KassenNotbetrieb

pytestmark = pytest.mark.integration


def _aus(*_):
    raise FiscalProviderError("TSE nicht erreichbar")


def _fiskal(k, transaktion):  # noqa: F811
    return k["sql"]("SELECT state, signature, gross_total, business_date, started_at, finished_at FROM "
                    "domain_docflow.pos_fiscal_transactions WHERE tenant_id = :t AND transaction_id = :x",
                    x=transaktion).mappings().one()


def _ausfaelle(k):  # noqa: F811
    return k["sql"]("SELECT ende IS NULL AS offen, vorgaenge FROM domain_pos.pos_tse_ausfaelle WHERE tenant_id = :t "
                    "ORDER BY beginn").mappings().all()


@pytest.fixture
def nb(k):  # noqa: F811
    return KassenNotbetrieb(k["db"], k["t"], "anna")


def _notbon(nb, *positionen, zahlungen=None, zeit=None, kennung=None):
    summe = sum((D(str(menge)) * D(preis) for _nr, menge, preis in positionen), D("0"))
    return asyncio.run(nb.nachreichen(
        offline_id=kennung or f"notbon-{uuid.uuid4().hex}", zeit=zeit or datetime.now(timezone.utc),
        positionen=[{"artikelnummer": nr, "menge": D(str(menge)), "preis_brutto": D(preis)}
                    for nr, menge, preis in positionen],
        zahlungen=zahlungen or [{"art": "bar", "betrag": summe}]))


# ── TSE-Ausfall ──────────────────────────────────────────────────────────────


def test_tse_ausfall_haelt_den_verkauf_nicht_auf(k, monkeypatch):  # noqa: F811
    with monkeypatch.context() as m:
        m.setattr(SimulationProvider, "start", _aus)
        m.setattr(SimulationProvider, "finish", _aus)
        bon = _beginnen(k, ("SYN-FUTTER", 1))
        assert bon["tse"]["ausfall"] is True and bon["tse"]["zustand"] == "AUSFALL"
        fertig = k["kasse"].abschliessen(bon["id"], _bar("10.69"))
    assert fertig["status"] == "completed" and _bestand(k, "SYN-FUTTER") == 9
    vorgang = _fiskal(k, bon["id"])
    assert (vorgang["state"], vorgang["signature"], vorgang["gross_total"]) == ("AUSFALL", None, D("10.69"))
    assert vorgang["finished_at"] is not None
    beleg = k["kasse"].beleg(bon["id"])
    assert beleg["fehlende_angaben"] == [] or all("TSE" not in f for f in beleg["fehlende_angaben"])
    stand = Kassentage(k["db"], k["t"], "anna").stand()
    assert stand["tse_ausfall"]["vorgaenge"] == 1 and "nicht erreichbar" in stand["tse_ausfall"]["grund"]
    with pytest.raises(ConflictError, match="nicht mehr offen"):  # bezahlt ist bezahlt, auch ohne Signatur
        k["kasse"].sachkunde_vorlage(bon["id"])


def test_ausfall_endet_mit_der_naechsten_signatur_und_der_alte_bon_bleibt_ohne(k, monkeypatch):  # noqa: F811
    with monkeypatch.context() as m:
        m.setattr(SimulationProvider, "start", _aus)
        alt = _beginnen(k, ("SYN-FUTTER", 1))
    assert _ausfaelle(k)[0]["offen"] is True
    neu = _beginnen(k, ("SYN-ZANGE", 1))  # die TSE antwortet wieder
    assert neu["tse"]["ausfall"] is False and _ausfaelle(k)[0]["offen"] is False
    k["kasse"].abschliessen(alt["id"], _bar("10.69"))  # begann im Ausfall: keine Signatur mit falscher Beginnzeit
    assert _fiskal(k, alt["id"])["state"] == "AUSFALL"
    k["kasse"].abschliessen(neu["id"], _bar("9.98"))
    assert _fiskal(k, neu["id"])["state"] == "FINISHED"


def test_abbruch_im_ausfall_und_abschluss_zaehlt_vorgaenge_ohne_tse(k, monkeypatch):  # noqa: F811
    with monkeypatch.context() as m:
        m.setattr(SimulationProvider, "start", _aus)
        abbruch = _beginnen(k, ("SYN-ZANGE", 1))
        verkauf = _beginnen(k, ("SYN-FUTTER", 1))
    k["kasse"].abbrechen(abbruch["id"], "Kunde kauft nicht")
    assert _fiskal(k, abbruch["id"])["state"] == "CANCELLED"
    k["kasse"].abschliessen(verkauf["id"], _bar("10.69"))
    tage = Kassentage(k["db"], k["t"], "anna")
    zeile = next(z for z in tage.journal() if z["id"] == verkauf["id"])
    assert zeile["signatur"] == "TSE-Ausfall"
    z = asyncio.run(tage.abschliessen(gezaehlt=D("110.69")))
    assert (z["ohne_tse"], z["vorgaenge"], z["umsatz_bar"]) == (1, 2, D("10.69"))  # der Abbruch zaehlt mit


def test_bargeldbewegung_wartet_weiter_auf_die_signatur(k, monkeypatch):  # noqa: F811
    tage = Kassentage(k["db"], k["t"], "anna")
    with monkeypatch.context() as m:
        m.setattr(SimulationProvider, "finish", _aus)
        with pytest.raises(FiscalProviderError):
            tage.bewegen(art="einlage", zweck="bank", betrag=D("5"), grund="Wechselgeld", vorgang=uuid.uuid4().hex)


# ── Notbetrieb ───────────────────────────────────────────────────────────────


def test_notbon_wird_mit_bezahltem_preis_ohne_signatur_gebucht_und_nur_einmal(k, nb):  # noqa: F811
    jetzt = business_now()  # nie vor Mitternacht: sonst wird es ein Kassentag-Klaerfall
    zeit = max(jetzt - timedelta(minutes=20), jetzt.replace(hour=0, minute=0, second=1, microsecond=0))
    erg = _notbon(nb, ("SYN-FUTTER", 2, "10.69"), ("SYN-ZANGE", 1, "9.98"), zeit=zeit, kennung="notbon-0000000001")
    bon = erg["bon"]
    assert erg["klaerfaelle"] == [] and bon["status"] == "completed" and bon["gesamt"] == D("31.36")
    assert bon["tse"]["ausfall"] is True and _bestand(k, "SYN-FUTTER") == 8
    vorgang = _fiskal(k, bon["id"])
    assert vorgang["state"] == "AUSFALL" and abs(vorgang["started_at"] - zeit) < timedelta(seconds=1)
    nochmal = _notbon(nb, ("SYN-FUTTER", 2, "10.69"), ("SYN-ZANGE", 1, "9.98"), kennung="notbon-0000000001")
    assert nochmal["bon"]["id"] == bon["id"] and _bestand(k, "SYN-FUTTER") == 8


def test_abweichender_preis_wird_gebucht_und_geklaert(k, nb):  # noqa: F811
    erg = _notbon(nb, ("SYN-FUTTER", 1, "9.50"))
    assert erg["bon"]["gesamt"] == D("9.50")
    assert [f["anlass"] for f in erg["klaerfaelle"]] == ["preis"]
    assert "bezahlt 9,50 €, heutiger Preis 10,69 €" in erg["klaerfaelle"][0]["text"]


def test_notbon_vom_vortag_zaehlt_zum_offenen_kassentag(k, nb):  # noqa: F811
    gestern = datetime.now(timezone.utc) - timedelta(days=1)
    erg = _notbon(nb, ("SYN-ZANGE", 1, "9.98"), zeit=gestern)
    assert [f["anlass"] for f in erg["klaerfaelle"]] == ["kassentag"]
    assert "im Kassentag " + date.fromisoformat(Kassentage(k["db"], k["t"], "anna").stand()["tag"]["datum"]).strftime("%d.%m.%Y") in erg["klaerfaelle"][0]["text"]
    heute = Kassentage(k["db"], k["t"], "anna").stand()["tag"]["datum"]
    assert _fiskal(k, erg["bon"]["id"])["business_date"].isoformat() == heute


@pytest.mark.parametrize(("nr", "anlass"), [("SYN-PROFI", "sachkunde"), ("SYN-OHNE", "artikel"),
                                             ("GIBT-ES-NICHT", "artikel")])
def test_nicht_buchbarer_notbon_wird_nur_geklaert(k, nb, nr, anlass):  # noqa: F811
    kennung = f"notbon-{uuid.uuid4().hex}"
    erg = _notbon(nb, (nr, 1, "5.00"), kennung=kennung)
    assert erg["bon"] is None and [f["anlass"] for f in erg["klaerfaelle"]] == [anlass]
    assert "Angaben:" in erg["klaerfaelle"][0]["text"] and ".." not in erg["klaerfaelle"][0]["text"]
    assert k["sql"]("SELECT count(*) FROM domain_docflow.document_headers WHERE tenant_id = :t").scalar() == 0
    assert len(_notbon(nb, (nr, 1, "5.00"), kennung=kennung)["klaerfaelle"]) == 1  # wiederholt: kein zweiter Fall


def test_ohne_offene_kasse_bleibt_der_notbon_in_der_warteschlange(k, nb):  # noqa: F811
    asyncio.run(Kassentage(k["db"], k["t"], "anna").abschliessen(gezaehlt=D("100")))
    with pytest.raises(ConflictError):
        _notbon(nb, ("SYN-ZANGE", 1, "9.98"))


def test_zahlung_muss_den_notbon_decken(k, nb):  # noqa: F811
    erg = _notbon(nb, ("SYN-ZANGE", 1, "9.98"), zahlungen=[{"art": "bar", "betrag": D("5")}])
    assert erg["bon"] is None and erg["klaerfaelle"][0]["anlass"] == "freigabe"


def test_klaerfall_wird_erledigt_nicht_geloescht(k, nb):  # noqa: F811
    fall = _notbon(nb, ("SYN-FUTTER", 1, "9.50"))["klaerfaelle"][0]
    assert [f["id"] for f in nb.klaerfaelle()] == [fall["id"]]
    with pytest.raises(ValidationFailedError):
        nb.erledigen(fall["id"], "")
    erledigt = nb.erledigen(fall["id"], "Alter Preis am Regal, so gewollt")
    assert erledigt["erledigt"] is True and erledigt["erledigt_von"] == "anna" and nb.klaerfaelle() == []
    with pytest.raises(ConflictError):
        nb.erledigen(fall["id"], "noch einmal")
    with pytest.raises(DBAPIError, match="erledigt, nicht"):
        with k["db"].begin_nested():
            k["sql"]("DELETE FROM domain_pos.pos_klaerfaelle WHERE tenant_id = :t")


def test_fiskaly_signiert_unbekannten_satz_nicht_als_normalsatz():
    befehl = StartTransactionCommand(terminal_id="t", cash_register_id="k", client_id="c", transaction_id="x",
                                     lines=[FiscalLine(text="x", gross_amount=D("1"), vat_rate=D("7.8"))])
    with pytest.raises(FiscalProviderError):
        FiskalyProvider._receipt_payload(befehl, "FINISHED")
    befehl.lines[0].vat_rate = D("7")
    assert FiskalyProvider._receipt_payload(befehl, "FINISHED")


def test_klaerliste_schickt_den_listenschluessel_mit():
    from pydantic import ValidationError

    from app.api.v1.endpoints.pos_notbetrieb import ErledigenIn

    assert ErledigenIn.model_validate({"erledigung": "Preis bestätigt", "_idempotencyKey": "x-1"}).erledigung == "Preis bestätigt"
    with pytest.raises(ValidationError):
        ErledigenIn.model_validate({"erledigung": "Preis bestätigt", "fremd": 1})
