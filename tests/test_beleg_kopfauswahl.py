"""Kopffelder des Belegs als Auswahl aus dem Stamm (Nutzervorgabe 03.12.2026), gegen den Pruefstand."""
from __future__ import annotations

import os
from datetime import date

import pytest

TID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def sitzung():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            yield Session(bind=conn, join_transaction_mode="create_savepoint")
        finally:
            tx.rollback()


def _stamm(db) -> None:
    from sqlalchemy import text

    for nr, name, aktiv, s1t, s1p, netto in (("ZB14", "14 Tage 2 % Skonto", True, 14, 2, 30),
                                              ("ZB30", "30 Tage netto", True, None, None, 30),
                                              ("ZBALT", "Alt", False, None, None, 10)):
        db.execute(text(
            "INSERT INTO domain_shared.zahlungsbedingungen (id, tenant_id, zabd_nr, bezeichnung, skonto1_tage, "
            "skonto1_prozent, netto_tage, aktiv, created_at) VALUES (:id, :t, :nr, :name, :s1t, :s1p, :netto, :aktiv, now())"),
            {"id": f"zb-{nr}", "t": TID, "nr": nr, "name": name, "s1t": s1t, "s1p": s1p, "netto": netto, "aktiv": aktiv})
    db.execute(text(
        "INSERT INTO domain_finance.kostenstellen (id, tenant_id, nummer, bezeichnung, aktiv, created_at, updated_at) "
        "VALUES ('ks-1', :t, 'KS4711', 'Futtermittel', true, now(), now())"), {"t": TID})
    db.execute(text(
        "INSERT INTO domain_shared.branches (id, tenant_id, branch_number, name, is_active, created_at, updated_at) "
        "VALUES ('nl-7', :t, 7, 'Aurich', true, now(), now())"), {"t": TID})
    db.execute(text(
        "INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name, is_active) "
        "VALUES ('wh-ka', :t, 'KA-HL1', 'Halle 1', true)"), {"t": TID})


def test_auswahl_sucht_nummer_zuerst_und_zeigt_nur_aktive(sitzung):
    from app.services.beleg_kopfauswahl import kopfauswahl

    _stamm(sitzung)
    alle = [z["value"] for z in kopfauswahl(sitzung, TID, "zahlung", "zahlungsbedingung")]
    assert "ZB14" in alle and "ZB30" in alle and "ZBALT" not in alle
    assert kopfauswahl(sitzung, TID, "zahlung", "zahlungsbedingung", "zb14") == [
        {"value": "ZB14", "label": "ZB14 · 14 Tage 2 % Skonto"}]
    assert kopfauswahl(sitzung, TID, "zahlung", "zahlungsbedingung", "netto")[0]["value"] == "ZB30"
    assert kopfauswahl(sitzung, TID, "organisation", "kostenstelle", "futter") == [
        {"value": "KS4711", "label": "KS4711 · Futtermittel"}]
    assert kopfauswahl(sitzung, TID, "organisation", "niederlassung", "7")[0] == {"value": "7", "label": "7 · Aurich"}
    assert kopfauswahl(sitzung, TID, "lager", "lager", "ka-")[0]["value"] == "KA-HL1"
    assert kopfauswahl(sitzung, TID, "texte", "betreff") == []


def test_speichern_fuellt_zahlung_aus_dem_stamm_und_lehnt_freitext_ab(sitzung):
    from app.core.exceptions import ValidationFailedError
    from app.services.beleg_kopfauswahl import kopfauswahl_pruefen

    _stamm(sitzung)
    ergebnis = kopfauswahl_pruefen(sitzung, TID, {"zahlung": {"zahlungsbedingung": "ZB14", "zahlungstext": "getippt"},
                                                  "organisation": {"kostenstelle": "KS4711", "niederlassung": "7"}},
                                   date(2026, 12, 3))
    assert ergebnis["zahlung"] == {"zahlungsbedingung": "ZB14", "zahlungstext": "14 Tage 2 % Skonto, 30 Tage netto",
                                   "skonto_prozent": 2.0, "skonto_tage": 14, "faellig_am": "2027-01-02"}
    # Abweichend Erfasstes bleibt; ohne Bedingung gibt es keinen Zahlungstext.
    abweichend = kopfauswahl_pruefen(sitzung, TID, {"zahlung": {"zahlungsbedingung": "ZB14", "skonto_prozent": 3,
                                                                "faellig_am": "2026-12-24"}}, date(2026, 12, 3))
    assert (abweichend["zahlung"]["skonto_prozent"], abweichend["zahlung"]["faellig_am"]) == (3, "2026-12-24")
    assert kopfauswahl_pruefen(sitzung, TID, {"zahlung": {"zahlungstext": "x", "skonto_tage": 5}}) == {
        "zahlung": {"skonto_tage": 5}}
    for falsch in ({"zahlung": {"zahlungsbedingung": "14 Tage 2 %"}}, {"zahlung": {"zahlungsbedingung": "ZBALT"}},
                   {"organisation": {"kostenstelle": "9999"}}, {"lager": {"lager": "NIRGENDS"}}):
        with pytest.raises(ValidationFailedError, match="nicht \\(aktiv\\) angelegt"):
            kopfauswahl_pruefen(sitzung, TID, falsch)


def test_kopffelder_sind_auswahl_statt_freitext():
    from app.core.beleg_maske_parent import build_beleg_maske_parent

    definition = build_beleg_maske_parent("sales_order", business_purpose="T", example_prompts=["T"], test_id="t")
    felder = {f["key"]: f for f in next(a for a in definition["actions"] if a["key"] == "bearbeiten")["inputFields"]}
    for key in ("zahlung__zahlungsbedingung", "organisation__niederlassung", "organisation__kostenstelle"):
        baustein, feld = key.split("__")
        assert felder[key]["type"] == "lookup" and felder[key]["suggestOnFocus"] is True
        assert felder[key]["lookupEndpoint"] == f"/api/v1/belege/sales_order/kopfauswahl/{baustein}/{feld}"
    assert felder["lieferung__versandart"]["type"] == "select"
    assert {o["value"] for o in felder["lieferung__incoterm"]["options"]} >= {"EXW", "FCA", "DAP", "DDP", "FOB", "CIF"}
    assert felder["zahlung__zahlungstext"]["readOnly"] is True


def test_endpunkt_prueft_belegart_feld_und_recht(monkeypatch):
    from fastapi import HTTPException

    from app.api.v1.endpoints import belege
    from app.services import beleg_kopfauswahl

    rechte = []
    monkeypatch.setattr(belege, "verlange", lambda nutzer, recht, art: rechte.append((recht, art)))
    monkeypatch.setattr(beleg_kopfauswahl, "kopfauswahl", lambda db, t, b, f, q, limit: [{"value": f, "q": q}])
    assert belege.beleg_kopfauswahl("sales_offer", "organisation", "kostenstelle", q="4", limit=5, tenant_id="t",
                                    db=None, nutzer=object()) == {"items": [{"value": "kostenstelle", "q": "4"}]}
    assert rechte == [("bearbeiten", "sales_offer")]
    for art, baustein, feld in (("gibt_es_nicht", "zahlung", "zahlungsbedingung"), ("sales_offer", "texte", "betreff")):
        with pytest.raises(HTTPException):
            belege.beleg_kopfauswahl(art, baustein, feld, q="", limit=5, tenant_id="t", db=None, nutzer=object())
