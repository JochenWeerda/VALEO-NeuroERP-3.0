"""Qualitaetsabrechnung uebernehmen (Abrechnungsmodell A-D, 08.12.2026) - gegen den Pruefstand, nur synthetische Daten.

Strecke 25 t zu 320 EUR (WE/RE 8.000). Qualitaetsabrechnung: B 24 t (Feuchte), C -100 EUR Hektolitergewicht
(Anschaffungspreiskorrektur), D +150 EUR Eingangsfracht (Anschaffungsnebenkosten), D +60 EUR Wiegegebuehr als
Dienstleistung. Erwartet: WE/RE 7.680 ausgeglichen, Wareneinsatz der Lieferung +50 (C und aktivierungsfaehige D),
die Dienstleistung bleibt auf ihrer eigenen Kontierung, kein Lagerbestand bewegt, keine Doppelzaehlung.
"""
from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from test_we_re_strecke import EINSATZ, WE_RE, _rechnung, _rechnung_buchen, _rechnungsjournal, _salden, \
    _strecke_mit_rechnung, strecke  # noqa: F401 - Fixture

pytestmark = pytest.mark.integration

QUALITAET = [
    {"kategorie": "C", "behandlung": "anschaffungspreiskorrektur", "bezeichnung": "Hektolitergewicht 71 kg/hl",
     "betrag": "-100"},
    {"kategorie": "D", "behandlung": "anschaffungsnebenkosten", "bezeichnung": "Eingangsfracht", "betrag": "150",
     "tax_code": "9"},
    {"kategorie": "D", "behandlung": "dienstleistung", "bezeichnung": "Wiegegebuehr", "betrag": "60", "tax_code": "9"},
]


def _svc(db, t):
    from app.services.docflow_service import DocflowService

    return DocflowService(db, t, "einkauf")


def _entwurf(db, t, lieferant):
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    rechnung = _rechnung(db, t, eingang, buchen=False)
    ware = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"),
                      {"h": rechnung}).scalar_one()
    return rechnung, str(ware)


def _uebernehmen(db, t, rechnung, ware, positionen=QUALITAET, menge="24", schluessel=None, hash_="sha256:abc"):
    return _svc(db, t).qualitaetsabrechnung_uebernehmen(
        rechnung, ware, abrechnungsmenge=None if menge is None else D(menge), positionen=positionen,
        regelversion="ernte-2026-v3", nachweis_hash=hash_, grund="Laborbefund 26.11.",
        idempotency_key=schluessel or f"q-{uuid.uuid4().hex}", uebernommen_von="einkauf")


def _buchen(db, t, rechnung):
    if db.execute(text("SELECT status FROM domain_docflow.document_headers WHERE id = :id"),
                  {"id": rechnung}).scalar() == "draft":
        _svc(db, t).release(rechnung, f"r-{uuid.uuid4().hex}", None, "einkauf")
    _rechnung_buchen(db, t, rechnung)
    return _salden(db, _rechnungsjournal(db, t, rechnung))


def test_kategorien_b_c_d_getrennt_gebucht_ohne_lagerwirkung(strecke):  # noqa: F811 - Fixture
    db, t, lieferant = strecke
    rechnung, ware = _entwurf(db, t, lieferant)
    assert _uebernehmen(db, t, rechnung, ware)["payload"]["dienstleistungen"] == 2
    zeilen = db.execute(text("SELECT quantity, unit_price, line_total_net, tax_code, metadata "
                             "FROM domain_docflow.document_items WHERE header_id = :h ORDER BY line_number"),
                        {"h": rechnung}).all()
    menge, preis, netto, _code, meta = zeilen[0]
    # B ist die Menge, C (-100 auf 7.680) der Preis je Einheit - nachvollziehbar aus den Metadaten
    assert (D(str(menge)), D(str(preis)), D(str(netto))) == (D("24"), D("315.8333"), D("7580.00"))
    q = meta["qualitaet"]
    assert (q["ausgangspreis"], q["c_summe"], q["soll_netto"], q["rundung"]) == ("320.0000", "-100.00", "7580.00",
                                                                                 "0.00")
    assert q["regelversion"] == "ernte-2026-v3" and q["nachweis_hash"] == "sha256:abc"
    assert [(z[4]["kategorie"], z[4]["behandlung"], D(str(z[1])), z[3]) for z in zeilen[1:]] == [
        ("D", "anschaffungsnebenkosten", D("150"), "9"), ("D", "dienstleistung", D("60"), "9")]
    assert all(z[4]["nachweis_hash"] == "sha256:abc" and z[4]["bezug_position"] == ware for z in zeilen[1:])

    salden = _buchen(db, t, rechnung)
    assert salden[WE_RE] == D("7680.00")            # 24 t x 320 aus WE/RE
    assert salden[EINSATZ] == D("50.00")            # C -100 + Eingangsfracht 150 zum Wareneinsatz
    assert salden["3400"] == D("60.00")             # Dienstleistung eigene Kontierung - nicht im Wareneinsatz
    assert salden["1576"] == D("1480.10")           # 19 % auf 7.790
    assert sum(salden.values()) == 0 and D("-9270.10") in salden.values()
    assert db.execute(text("SELECT count(*) FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t"),
                      {"t": t}).scalar() == 0       # kein Mengenabzug im Bestand (Strecke ohne Lager)
    # nur die Warenmenge steht im WE/RE-Nebenbuch; Korrekturen bewegen keine Menge
    assert db.execute(text("SELECT count(*), sum(menge), sum(betrag) FROM domain_erp.we_re_verrechnungen "
                           "WHERE tenant_id = :t"), {"t": t}).one() == (1, D("24"), D("7680.00"))


def test_neue_laborwerte_ersetzen_die_korrekturen_und_wiederholung_ist_idempotent(strecke):  # noqa: F811 - Fixture
    db, t, lieferant = strecke
    rechnung, ware = _entwurf(db, t, lieferant)
    _uebernehmen(db, t, rechnung, ware)
    neu = [{"kategorie": "C", "behandlung": "anschaffungspreiskorrektur", "bezeichnung": "Hektolitergewicht 74 kg/hl",
            "betrag": "-40"}]
    erste = _uebernehmen(db, t, rechnung, ware, positionen=neu, menge="24.5", schluessel="nachtrag-1",
                         hash_="sha256:def")
    assert erste["payload"]["ersetzt"] == 2
    assert _uebernehmen(db, t, rechnung, ware, positionen=neu, menge="24.5", schluessel="nachtrag-1",
                        hash_="sha256:def").get("idempotent_hit") is True
    zeilen = db.execute(text("SELECT quantity, unit_price FROM domain_docflow.document_items WHERE header_id = :h "
                             "ORDER BY line_number"), {"h": rechnung}).all()
    assert [(D(str(m)), D(str(p))) for m, p in zeilen] == [(D("24.5"), D("318.3673"))]  # vom Ausgangspreis 320
    salden = _buchen(db, t, rechnung)
    assert salden[WE_RE] == D("7840.00") and salden[EINSATZ] == D("-40.00") and "3400" not in salden


@pytest.mark.parametrize(("positionen", "meldung"), [
    ([{"kategorie": "C", "behandlung": "erloesschmaelerung", "bezeichnung": "x", "betrag": "-5"}],
     "Anschaffungspreiskorrektur"),
    ([{"kategorie": "D", "behandlung": "dienstleistung", "bezeichnung": "Trocknung", "betrag": "5"}],
     "eigenen Steuerschluessel"),
    ([{"kategorie": "B", "behandlung": "menge", "bezeichnung": "Feuchte", "betrag": "5"}], "nur C und D"),
    ([{"kategorie": "D", "behandlung": "anschaffungspreiskorrektur", "bezeichnung": "x", "betrag": "5",
       "tax_code": "9"}], "nicht zulaessig"),
    ([{"kategorie": "C", "behandlung": "anschaffungspreiskorrektur", "bezeichnung": "x", "betrag": "0"}],
     "ungleich 0"),
    ([{"kategorie": "D", "behandlung": "dienstleistung", "bezeichnung": "x", "betrag": "-5", "tax_code": "9"}],
     "positiv"),
    ([{"kategorie": "C", "behandlung": "anschaffungspreiskorrektur", "bezeichnung": "x", "betrag": "-9000"}],
     "keinen positiven Warenwert"),
])
def test_unzulaessige_qualitaetspositionen_schreiben_nichts(strecke, positionen, meldung):  # noqa: F811 - Fixture
    from app.core.exceptions import ValidationFailedError

    db, t, lieferant = strecke
    rechnung, ware = _entwurf(db, t, lieferant)
    with pytest.raises(ValidationFailedError, match=meldung):
        _uebernehmen(db, t, rechnung, ware, positionen=positionen)
    db.rollback()
    assert db.execute(text("SELECT count(*), sum(quantity) FROM domain_docflow.document_items WHERE header_id = :h"),
                      {"h": rechnung}).one() == (1, D("25.000"))


def test_ohne_nachweis_oder_nach_der_buchung_keine_uebernahme(strecke):  # noqa: F811 - Fixture
    from app.core.exceptions import ValidationFailedError

    db, t, lieferant = strecke
    rechnung, ware = _entwurf(db, t, lieferant)
    with pytest.raises(ValidationFailedError, match="Nachweis-Hash"):
        _uebernehmen(db, t, rechnung, ware, hash_=" ")
    db.rollback()
    _buchen(db, t, rechnung)
    with pytest.raises(ValidationFailedError, match="ungebuchte Eingangsrechnung"):
        _uebernehmen(db, t, rechnung, ware)


def test_storno_hebt_ware_und_korrekturen_gemeinsam_auf(strecke):  # noqa: F811 - Fixture
    from test_we_re_strecke import _docflow_storno

    from app.finance.we_re import abstimmung

    db, t, lieferant = strecke
    rechnung, ware = _entwurf(db, t, lieferant)
    _uebernehmen(db, t, rechnung, ware)
    _buchen(db, t, rechnung)
    _docflow_storno(db, t, rechnung)
    assert db.execute(text("SELECT status, verrechnet FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                      {"t": t}).one() == ("gebucht", D("0.00"))
    stand = abstimmung(db, t)
    assert (stand["nebenbuch"], stand["abgestimmt"]) == (D("8000.00"), True)


def test_rest_zugang_mit_recht_und_fachfehler_als_409(strecke):  # noqa: F811 - Fixture
    import asyncio

    from fastapi import HTTPException

    from app.api.v1.endpoints.docflow import qualitaetsabrechnung_uebernehmen
    from app.api.v1.schemas.docflow_schemas import DocflowQualitaetsabrechnung

    db, t, lieferant = strecke
    rechnung, ware = _entwurf(db, t, lieferant)

    def anfrage(positionen, nutzer):
        payload = DocflowQualitaetsabrechnung(item_id=ware, abrechnungsmenge=D("24"), positionen=positionen,
                                              regelversion="ernte-2026-v3", nachweis_hash="sha256:abcdef01",
                                              grund="Laborbefund", idempotency_key=f"q-{uuid.uuid4().hex}")
        return asyncio.run(qualitaetsabrechnung_uebernehmen(rechnung, payload, tenant_id=t, db=db, nutzer=nutzer))

    einkauf = {"sub": "einkauf", "roles": ["admin"]}
    with pytest.raises(HTTPException) as ohne_recht:
        anfrage([], {"sub": "gast", "roles": []})
    assert ohne_recht.value.status_code == 403
    with pytest.raises(HTTPException) as fachfehler:
        anfrage([{"kategorie": "D", "behandlung": "dienstleistung", "bezeichnung": "Trocknung", "betrag": "5"}],
                einkauf)
    assert fachfehler.value.status_code == 409 and "Steuerschluessel" in str(fachfehler.value.detail)
    ergebnis = anfrage(QUALITAET, einkauf)
    assert (ergebnis.status, ergebnis.payload["dienstleistungen"]) == ("ok", 2)


def test_rohertrag_je_behandlung_ohne_doppelzaehlung(strecke):  # noqa: F811 - Fixture
    """VK 25 t x 345 = 8.625; EK 25 t x 320 mit C -100, Eingangsfracht 150 (Anschaffungsnebenkosten), Wiegegebuehr 60
    (Dienstleistung) -> Wareneinsatz 8.050, Rohertrag 575, Dienstleistungen 60 getrennt."""
    from test_we_re_strecke import _bestaetigen, _kunde

    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowCreateRequest, DocflowPostRequest
    from app.finance.rohertrag_vorgang import gruppiert, positionen
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    kunde = _kunde(db, t)
    db.execute(text("UPDATE domain_inventory.articles SET purchase_price = 320, steuerschluessel_einkauf = '9' "
                    "WHERE tenant_id = :t AND article_number = 'DUENGER-1'"), {"t": t})
    svc = DocflowService(db, t, "verkauf")
    auftrag = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_order", "doc_number": f"SO-{uuid.uuid4().hex[:6]}", "customer_id": kunde,
        "document_date": "2026-11-18T10:00:00",
        "items": [{"article_number": "DUENGER-1", "quantity": 25, "unit": "t", "unit_price": 345, "tax_code": "3"}]}))
    svc.release(auftrag, f"r-{uuid.uuid4().hex}", None, "verkauf")
    bestellung = str(svc.convert(auftrag, DocflowConvertRequest(
        target_doc_type="purchase_order", idempotency_key=f"c-{uuid.uuid4().hex}", supplier_id=lieferant))["target_doc_id"])
    eingang = str(svc.convert(bestellung, DocflowConvertRequest(
        target_doc_type="goods_receipt", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    lieferschein = _bestaetigen(db, t, eingang)["target_doc_id"]
    rechnung_vk = str(svc.convert(lieferschein, DocflowConvertRequest(
        target_doc_type="sales_invoice", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    svc.post_document(rechnung_vk, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}", posted_by="verkauf"))

    rechnung = _rechnung(db, t, eingang, buchen=False)
    ware = str(db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"),
                          {"h": rechnung}).scalar_one())
    _uebernehmen(db, t, rechnung, ware, menge=None)
    _buchen(db, t, rechnung)
    stand = positionen(db, t)[0]
    assert (stand["stand"], stand["ek_fakturiert"], stand["nebenkosten"], stand["dienstleistungen"],
            stand["endgueltig"]) == ("endgueltig", D("8050.00"), D("150.00"), D("60.00"), D("575.00"))
    zeile = gruppiert(db, t, "lieferant")[0]
    assert (zeile["endgueltig"], zeile["nebenkosten"], zeile["dienstleistungen"]) == (D("575.00"), D("150.00"),
                                                                                      D("60.00"))
