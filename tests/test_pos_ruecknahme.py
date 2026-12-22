"""Rueckgabe und Storno an der Kasse (ADR kasse-neuaufbau-20261221, Schritt K3).

Geprueft auf ``valeo_probe`` mit zurueckgerollten Zeilen und dem erlaubten Simulationsprovider; nur synthetische Daten.
"""
from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest
from test_pos_verkauf import _bar, _beginnen, _bestand, _fiskal, k  # noqa: F401 - k ist die Fixture

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.services.fiscalization.providers import FiscalProviderError, SimulationProvider
from app.services.pos_ruecknahme import KassenRuecknahme


@pytest.fixture
def r(k):  # noqa: F811
    return KassenRuecknahme(k["db"], k["t"], "anna")


def _verkauft(k, *positionen, zahlungen=None, kunde=None):  # noqa: F811
    bon = _beginnen(k, *positionen, kunde=kunde)
    return k["kasse"].abschliessen(bon["id"], zahlungen or _bar(bon["gesamt"]))


def _zurueck(r, bon, *mengen, art="retoure", vorgang=None, erstattung="bar", einlagern=True):
    return r.zuruecknehmen(
        bon["id"], art=art, grund="gefällt nicht", vorgang=vorgang or uuid.uuid4().hex, erstattung=erstattung,
        positionen=[{"position": nr, "menge": D(str(menge)), "einlagern": einlagern} for nr, menge in mengen])


def test_teilrueckgabe_signiert_negativ_und_lagert_ein(k, r):  # noqa: F811
    bon = _verkauft(k, ("SYN-FUTTER", 3), ("SYN-ZANGE", 1), kunde=k["kunde"])
    vorher = _fiskal(k, bon)
    zurueck = _zurueck(r, bon, (1, 2))

    assert (zurueck["art"], zurueck["status"], zurueck["original_nummer"]) == ("retoure", "completed", bon["nummer"])
    assert zurueck["nummer"] != bon["nummer"] and zurueck["kunde_id"] == k["kunde"]
    assert (zurueck["gesamt"], zurueck["positionen"][0]["menge"]) == (D("-21.38"), D("-2"))
    assert zurueck["zahlungen"] == [{"art": "bar", "betrag": D("-21.38")}]
    fiskal = _fiskal(k, zurueck)
    assert (fiskal["state"], fiskal["gross_total"]) == ("FINISHED", D("-21.38"))
    assert fiskal["payment_breakdown"] == {"BAR": "-21.38"} and {s: D(b) for s, b in fiskal["vat_breakdown"].items()} == {"7": D("-21.38")}
    assert _fiskal(k, bon) == vorher  # der Originalbon und seine Signatur bleiben
    assert k["kasse"].bon(bon["id"])["status"] == "completed"
    assert zurueck["tse"]["signatur"] != bon["tse"]["signatur"]
    assert (_bestand(k, "SYN-FUTTER"), _bestand(k, "SYN-ZANGE")) == (9, 9)
    nachweis = k["sql"]("SELECT transaction_type, correction_type, original_header_id FROM "
                        "domain_docflow.pos_receipt_compliance WHERE tenant_id = :t AND header_id = :h",
                        h=zurueck["id"]).one()
    assert tuple(nachweis) == ("retoure", "retoure", bon["id"])
    beleg = r.beleg(zurueck["id"])
    assert beleg["grund"] == "gefällt nicht" and beleg["gesamt"] == D("-21.38")


def test_mehr_als_verkauft_geht_nicht_zurueck_und_kein_cent_bleibt(k, r):  # noqa: F811
    k["sql"]("UPDATE domain_docflow.pos_fiscal_provider_configs SET settings = '{\"rabatt_max_prozent\": 10}' "
             "WHERE tenant_id = :t")
    bon = _verkauft(k, ("SYN-ZANGE", 3, {"rabatt_prozent": D("7")}))  # 27,84: durch 3 nicht glatt auf den Cent
    teile = [_zurueck(r, bon, (1, 1)) for _ in range(3)]
    assert sum(t["gesamt"] for t in teile) == -bon["gesamt"]
    assert sum(t["steuer"] for t in teile) == -bon["steuer"]
    assert _bestand(k, "SYN-ZANGE") == 10
    stand = r.stand(bon["id"])
    assert stand["hinderung"] and stand["positionen"][0]["rest_menge"] == 0 and len(stand["ruecknahmen"]) == 3
    with pytest.raises(ValidationFailedError, match="Höchstens 0"):
        _zurueck(r, bon, (1, 1))


@pytest.mark.parametrize("wahl, meldung", [
    ([(1, 4)], "Höchstens 3"), ([(7, 1)], "gibt es auf diesem Bon nicht"), ([], "mindestens eine Position"),
    ([(1, 1), (1, 1)], "nur einmal"), ([(1, "0.0001")], "Nachkommastellen")])
def test_unstimmige_auswahl_bucht_nichts(k, r, wahl, meldung):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 3))
    with pytest.raises(ValidationFailedError, match=meldung):
        _zurueck(r, bon, *wahl)
    k["db"].rollback()
    assert r.stand(bon["id"])["ruecknahmen"] == [] and _bestand(k, "SYN-ZANGE") == 7


def test_storno_nimmt_den_ganzen_bon_auf_denselben_zahlwegen_zurueck(k, r):  # noqa: F811
    bon = _verkauft(k, ("SYN-FUTTER", 1), ("SYN-ZANGE", 1),
                    zahlungen=[{"art": "bar", "betrag": D("10.00")}, {"art": "karte", "betrag": D("10.67")}])
    storno = _zurueck(r, bon, art="storno")
    assert (storno["art"], storno["gesamt"]) == ("storno", D("-20.67"))
    assert _fiskal(k, storno)["payment_breakdown"] == {"BAR": "-10.00", "KARTE": "-10.67"}
    assert (_bestand(k, "SYN-FUTTER"), _bestand(k, "SYN-ZANGE")) == (10, 10)
    assert k["kasse"].bon(bon["id"])["status"] == "reversed"
    assert k["kasse"].beleg(bon["id"])["gesamt"] == D("20.67")  # nachdruckbar bleibt er
    with pytest.raises(ConflictError, match="storniert"):
        _zurueck(r, bon, (1, 1))
    with pytest.raises(EntityNotFoundError):  # ein Storno wird nicht selbst storniert
        _zurueck(r, storno, art="storno")


def test_nach_einer_rueckgabe_kein_storno_mehr(k, r):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 2))
    assert r.stand(bon["id"])["storno_moeglich"]
    _zurueck(r, bon, (1, 1))
    assert not r.stand(bon["id"])["storno_moeglich"]
    with pytest.raises(ConflictError, match="schon Ware zurückgenommen"):
        _zurueck(r, bon, art="storno")


def test_auf_die_karte_nur_was_mit_karte_bezahlt_wurde(k, r):  # noqa: F811
    bar = _verkauft(k, ("SYN-ZANGE", 1))
    with pytest.raises(ValidationFailedError, match="mit Karte bezahlt"):
        _zurueck(r, bar, (1, 1), erstattung="karte")
    k["db"].rollback()
    karte = _verkauft(k, ("SYN-ZANGE", 2), zahlungen=[{"art": "karte", "betrag": D("19.96")}])
    assert _fiskal(k, _zurueck(r, karte, (1, 1), erstattung="karte"))["payment_breakdown"] == {"KARTE": "-9.98"}
    assert r.stand(karte["id"])["karte_offen"] == D("9.98")


def test_unverkaeufliche_ware_kommt_nicht_ins_lager(k, r):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 1))
    assert _zurueck(r, bon, (1, 1), einlagern=False)["status"] == "completed"
    assert _bestand(k, "SYN-ZANGE") == 9


def test_wiederholung_bucht_nur_einmal(k, r):  # noqa: F811
    bon, anderer = _verkauft(k, ("SYN-ZANGE", 2)), _verkauft(k, ("SYN-ZANGE", 1))
    erster = _zurueck(r, bon, (1, 1), vorgang="vorgang-0001")
    assert _zurueck(r, bon, (1, 1), vorgang="vorgang-0001")["id"] == erster["id"]
    assert _bestand(k, "SYN-ZANGE") == 8
    with pytest.raises(ConflictError, match="anderen Bon"):
        _zurueck(r, anderer, (1, 1), vorgang="vorgang-0001")


def test_tse_ausfall_bucht_die_ruecknahme_ohne_signatur(k, r, monkeypatch):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 2))

    def ausfall(self, command):
        raise FiscalProviderError("TSE antwortet nicht")

    monkeypatch.setattr(SimulationProvider, "finish", ausfall)
    fertig = _zurueck(r, bon, (1, 1), vorgang="vorgang-0002")
    assert fertig["status"] == "completed" and fertig["tse"]["ausfall"] is True
    assert _bestand(k, "SYN-ZANGE") == 9 and k["kasse"].offene() == []


def test_gestoerte_signatur_laesst_eine_fortsetzbare_ruecknahme(k, r, monkeypatch):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 2))
    echt = SimulationProvider.finish

    def gestoert(self, command):
        raise RuntimeError("Kasse falsch eingerichtet")  # kein Ausfall: die Ruecknahme bleibt offen

    monkeypatch.setattr(SimulationProvider, "finish", gestoert)
    with pytest.raises(RuntimeError):
        _zurueck(r, bon, (1, 1), vorgang="vorgang-0002")
    k["db"].rollback()
    [offen] = k["kasse"].offene()
    assert (offen["art"], offen["signiert"]) == ("retoure", False)
    assert r.stand(bon["id"])["positionen"][0]["rest_menge"] == 1  # die Menge ist vergeben
    assert _bestand(k, "SYN-ZANGE") == 8
    monkeypatch.setattr(SimulationProvider, "finish", echt)
    fertig = r.fortsetzen(offen["id"])
    assert fertig["status"] == "completed" and _bestand(k, "SYN-ZANGE") == 9
    assert k["kasse"].offene() == []


def test_angefangene_ruecknahme_laesst_sich_abbrechen(k, r, monkeypatch):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 1))
    monkeypatch.setattr(SimulationProvider, "finish",
                        lambda self, command: (_ for _ in ()).throw(RuntimeError("aus")))
    with pytest.raises(RuntimeError):
        _zurueck(r, bon, (1, 1))
    k["db"].rollback()
    offen = k["kasse"].offene()[0]
    assert r.abbrechen(offen["id"], "Kunde behält die Ware")["status"] == "cancelled"
    assert r.stand(bon["id"])["storno_moeglich"]
    with pytest.raises(ConflictError, match="abgebrochen"):
        r.fortsetzen(offen["id"])


def test_nur_bezahlte_bons_des_eigenen_mandanten(k, r):  # noqa: F811
    offen = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ConflictError, match="bezahlter"):
        _zurueck(r, offen, (1, 1))
    k["db"].rollback()
    fremd = KassenRuecknahme(k["db"], "ein-anderer", "eva")
    with pytest.raises(EntityNotFoundError):
        fremd.stand(offen["id"])


def test_bonliste_sucht_und_trennt_die_arten(k, r):  # noqa: F811
    bon = _verkauft(k, ("SYN-ZANGE", 1), kunde=k["kunde"])
    zurueck = _zurueck(r, bon, (1, 1))
    assert {z["id"] for z in k["kasse"].bons()} == {bon["id"], zurueck["id"]}
    assert [z["id"] for z in k["kasse"].bons(art="verkauf")] == [bon["id"]]
    [zeile] = k["kasse"].bons(art="ruecknahme")
    assert (zeile["gesamt"], zeile["original_nummer"], zeile["grund"]) == (D("-9.98"), bon["nummer"], "gefällt nicht")
    assert [z["id"] for z in k["kasse"].bons(bon["nummer"][-6:], "verkauf")] == [bon["id"]]
    assert k["kasse"].bons("%") == []  # Platzhalter sucht woertlich


def test_kassenbon_wird_nicht_zur_rechnung(k):  # noqa: F811
    """Den Erloes bucht der Tagesabschluss; eine Rechnung aus dem Bon buchte ihn ein zweites Mal als Forderung."""
    from app.services.docflow_service import DocflowConvertRequestIntern

    bon = _verkauft(k, ("SYN-ZANGE", 1), kunde=k["kunde"])
    belege = k["kasse"].belege
    with pytest.raises(ValidationFailedError, match="nicht umgewandelt"):
        belege.convert(bon["id"], DocflowConvertRequestIntern("sales_invoice", uuid.uuid4().hex, {}))
    k["db"].rollback()
    with pytest.raises(ValidationFailedError, match="nicht umgewandelt"):
        belege.conversion_options(bon["id"], "sales_invoice")


def test_schnittstelle(k):  # noqa: F811
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import pos_verkauf as weg
    from app.core.database import get_db
    from app.core.tenant import get_tenant_id

    bon = _verkauft(k, ("SYN-ZANGE", 2))
    app = FastAPI()
    app.include_router(weg.router)
    app.dependency_overrides[get_db] = lambda: k["db"]
    app.dependency_overrides[get_tenant_id] = lambda: k["t"]
    app.dependency_overrides[weg.get_current_user] = lambda: {"sub": "anna", "roles": ["admin"]}
    for rechte in weg.SCHREIBRECHT:
        app.dependency_overrides[rechte.dependency] = lambda: None
    client, pfad = TestClient(app), f"/pos/verkauf/{bon['id']}"
    rumpf = {"art": "retoure", "vorgang": "vorgang-0003", "grund": "defekt", "positionen": [{"position": 1, "menge": 1}]}
    # Preis und Steuersatz stehen auf dem Originalbon und werden nicht angenommen.
    assert client.post(f"{pfad}/ruecknahme", json={**rumpf, "positionen": [{"position": 1, "menge": 1, "preis": 99}]}
                       ).status_code == 422
    assert client.get("/pos/verkauf/bons", params={"art": "verkauf"}).json()[0]["nummer"] == bon["nummer"]
    assert client.get(f"{pfad}/ruecknahme").json()["positionen"][0]["rest_menge"] == "2.000"
    antwort = client.post(f"{pfad}/ruecknahme", json=rumpf)
    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["gesamt"] == "-9.98"
    assert client.post(f"/pos/verkauf/{antwort.json()['id']}/ruecknahme-fortsetzen").json()["status"] == "completed"
    assert client.get("/pos/verkauf/gibt-es-nicht/ruecknahme").status_code == 404
    assert client.post(f"{pfad}/ruecknahme", json={**rumpf, "art": "storno", "vorgang": "vorgang-0004"}).status_code == 409
