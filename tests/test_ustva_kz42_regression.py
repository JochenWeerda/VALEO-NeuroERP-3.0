"""Kz 42 (Dreiecksgeschaeft) - Regression zum Arbeitsauftrag aus der Fachpruefung von PR #490.

Jahreswechsel, spaete Rechnung, Teillieferung, Skonto, Bonus, Rabatt, Direktbuchungen, Wechsel der Steuerzuordnung,
Berichtigung mit Fassungskette und Sperre der Uebermittlung. Storno und Anzahlung mit Restentgelt deckt
``test_e2e_steuerkette`` ab (Schritte 2-4 und 10b).
"""
from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from test_e2e_steuerkette import C, _beleg, _verknuepfe, kette  # noqa: F401 - Fixture

pytestmark = pytest.mark.integration
D = Decimal
ENTSCHEIDUNG = {"kategorie": "EU_TRIANGULAR_INTERMEDIARY_SALE", "zm_nachweis": {"meldeart": "dreieck", "ust_id": C}}


def _sql(db, sql, **werte):
    from sqlalchemy import text

    return db.execute(text(sql), werte)


def _konto(db, t, nummer, art="revenue"):
    vorhanden = _sql(db, "SELECT id FROM domain_erp.chart_of_accounts WHERE tenant_id = :t AND account_number = :nr",
                     t=t, nr=nummer).scalar()
    if vorhanden:
        return vorhanden
    neu = str(uuid.uuid4())
    _sql(db, "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
             "category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, 'test', true, false)",
         id=neu, t=t, nr=nummer, a=art)
    return neu


def _journal(db, t, datum, zeilen, nummer=None):
    """Gebuchte Buchung ``[(konto, soll, haben)]`` in der Periode des Datums."""
    j = str(uuid.uuid4())
    _sql(db, "INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, status, "
             "period, description) VALUES (:j, :t, :nr, :d, :d, 'posted', :p, 'Test')",
         j=j, t=t, nr=nummer or f"T-{j[:8]}", d=datum, p=datum.isoformat()[:7])
    for zeile, (konto, soll, haben) in enumerate(zeilen, 1):
        _sql(db, "INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, tenant_id, "
                 "debit_amount, credit_amount) VALUES (gen_random_uuid(), :j, :k, :n, :t, :s, :h)",
             j=j, k=_konto(db, t, konto, "asset" if konto == "1400" else "revenue"), n=zeile, t=t, s=D(soll), h=D(haben))
    return j


def _rechnung(db, t, datum, *betraege, konto="8130", art="sales_invoice", **bausteine):
    """Verkaufsbeleg ueber Positionen ``betraege``, gebucht zum Datum (Gutschrift im Soll des Erloeskontos)."""
    kopf = _beleg(db, t, art, f"{t}-kd-DK", [{"article_number": "W-1", "unit": "dt", "quantity": 1, "unit_price": b,
                                              "tax_code": "D0"} for b in betraege], datum)
    summe = sum(D(str(b)) for b in betraege)
    zeilen = [(konto, summe, 0), ("1400", 0, summe)] if art == "sales_credit_memo" else [("1400", summe, 0),
                                                                                          (konto, 0, summe)]
    j = _journal(db, t, datum, zeilen)
    _sql(db, "INSERT INTO domain_docflow.document_postings (id, tenant_id, header_id, posting_type, journal_entry_id, "
             "amount, currency) VALUES (gen_random_uuid(), :t, :h, 'post', :j, :b, 'EUR')", t=t, h=kopf, j=j, b=summe)
    _sql(db, "UPDATE domain_docflow.document_headers SET status = 'posted', document_date = :d, "
             "bausteine = COALESCE(bausteine, '{}'::jsonb) || CAST(:b AS jsonb) WHERE id = :h",
         d=datum, h=kopf, b=json.dumps(bausteine))
    _sql(db, "UPDATE domain_docflow.document_items SET line_total_tax = 0, line_total_gross = line_total_net, "
             "metadata = COALESCE(metadata, '{}'::jsonb) || jsonb_build_object('steuerentscheidung', CAST(:e AS jsonb)) "
             "WHERE header_id = :h", h=kopf, e=json.dumps(ENTSCHEIDUNG))
    positionen = _sql(db, "SELECT id FROM domain_docflow.document_items WHERE header_id = :h ORDER BY line_number",
                      h=kopf).scalars().all()
    return kopf, positionen


def _lieferschein(db, t, datum, rechnung):
    ls = _beleg(db, t, "sales_delivery", f"{t}-kd-DK", [{"article_number": "W-1", "unit": "dt", "quantity": 1,
                                                         "unit_price": 0}], datum)
    _verknuepfe(db, t, ls, rechnung)
    return ls


def _nachweis(db, t, position, ausgefuehrt):
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    return zm.bestaetigen(db, t, zm.ZmBestaetigung(position_id=position, meldeart="dreieck", ausgefuehrt_am=ausgefuehrt,
                                                   ust_id=C, begruendung="Dreieck Test"), "test")


def _gutschrift(db, t, rechnung, rechnung_pos, datum, betrag, geaendert_am=None):
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    kopf, (pos,) = _rechnung(db, t, datum, betrag, art="sales_credit_memo")
    _sql(db, "INSERT INTO domain_docflow.document_links (id, tenant_id, from_header_id, to_header_id, relation_type, "
             "from_item_id, to_item_id, quantity_linked, created_at) VALUES (gen_random_uuid(), :t, :f, :z, "
             "'invoice_to_credit_memo', :fi, :zi, 1, now())", t=t, f=rechnung, z=kopf, fi=rechnung_pos, zi=pos)
    return zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(
        gutschrift_position_id=pos, geaendert_am=geaendert_am, begruendung="Entgeltaenderung Test"), "test",
        heute=date(2027, 12, 31))


def _kz42(db, t, zeitraum):
    from app.finance.steuerfindung import voranmeldung

    va = voranmeldung.berechne(db, t, zeitraum)
    return next((z.bemessungsgrundlage for z in va.zeilen if z.kennzahl == "42"), D(0)), va.klaerungen


def test_lieferung_november_rechnung_januar_meldet_november(kette):  # noqa: F811
    db, t = kette
    vk, (pos,) = _rechnung(db, t, date(2027, 1, 12), 1000)
    _lieferschein(db, t, date(2026, 11, 20), vk)

    (nov,), (jan,) = _kz42(db, t, "2026-11")[1], _kz42(db, t, "2027-01")[1]
    assert "Lieferschein" in nov and "2026-11" in nov and "Ausführungsnachweis" in jan
    assert _kz42(db, t, "2026-12") == (D(0), [])  # kein starres Fenster mehr: der Dezember ist nicht betroffen

    _nachweis(db, t, pos, date(2026, 11, 20))
    assert [_kz42(db, t, z) for z in ("2026-11", "2026-12", "2027-01", "2026-Q4", "2027-Q1")] == [
        (D(1000), []), (D(0), []), (D(0), []), (D(1000), []), (D(0), [])]


def test_lieferung_dezember_rechnung_februar_meldet_dezember_des_vorjahres(kette):  # noqa: F811
    from app.finance.steuerfindung import voranmeldung

    db, t = kette
    vk, (pos,) = _rechnung(db, t, date(2027, 2, 3), 1000, lieferung={"liefertermin": "2026-12-15"})
    (dez,) = _kz42(db, t, "2026-12")[1]
    assert "Liefertermin 2026-12" in dez
    _nachweis(db, t, pos, date(2026, 12, 15))
    assert [_kz42(db, t, z) for z in ("2026-12", "2027-02")] == [(D(1000), []), (D(0), [])]
    assert voranmeldung.abgleich(db, t, 2026) == [] and voranmeldung.abgleich(db, t, 2027) == []


def test_teillieferung_meldet_jede_lieferung_in_ihrem_monat(kette):  # noqa: F811
    db, t = kette
    vk, (pos_nov, pos_dez) = _rechnung(db, t, date(2026, 12, 5), 600, 400)
    _lieferschein(db, t, date(2026, 11, 25), vk)
    _lieferschein(db, t, date(2026, 12, 2), vk)
    assert len(_kz42(db, t, "2026-11")[1]) == len(_kz42(db, t, "2026-12")[1]) == 1  # beide Monate bis zum Nachweis

    _nachweis(db, t, pos_nov, date(2026, 11, 25))
    (rest,) = _kz42(db, t, "2026-12")[1]
    assert "gebucht 1000.00" in rest and "bestätigt 600.00" in rest  # Restlieferung offen, nicht verrechnet
    _nachweis(db, t, pos_dez, date(2026, 12, 2))
    assert [_kz42(db, t, z) for z in ("2026-11", "2026-12", "2026-Q4")] == [(D(600), []), (D(400), []), (D(1000), [])]


def test_rabatt_ist_entgeltaenderung_im_monat_der_aenderung_nicht_berichtigung(kette):  # noqa: F811
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    db, t = kette
    vk, (pos,) = _rechnung(db, t, date(2026, 11, 10), 1000)
    _nachweis(db, t, pos, date(2026, 11, 5))
    assert _gutschrift(db, t, vk, pos, date(2026, 12, 8), 100).meldemonat == "2026-12"
    assert [_kz42(db, t, z) for z in ("2026-11", "2026-12", "2026-Q4")] == [(D(1000), []), (D(-100), []), (D(900), [])]

    # Den Rabatt als Berichtigung des Ursprungs zu erfassen (§ 18b statt § 17) faellt in beiden Monaten auf.
    with db.begin_nested() as punkt:
        zm.beleg_berichtigen(db, t, pos, zm.ZmBelegberichtigung(
            ust_id=C, meldeart="dreieck", meldemonat="2026-11", bemessungsgrundlage=D(900), nachweisreferenz="T",
            begruendung="Rabatt falsch erfasst", frist_ausnahme="Synthetischer Testfall ohne Frist"), "test")
        (nov,) = _kz42(db, t, "2026-11")[1]
        assert "bestätigt 900.00" in nov and "§ 17 UStG" in nov
        punkt.rollback()


def test_skonto_und_bonus_im_folgejahr_aendern_nur_ihren_monat(kette):  # noqa: F811
    from app.finance.steuerfindung import voranmeldung

    db, t = kette
    vk, (pos,) = _rechnung(db, t, date(2026, 12, 10), 1000)
    _nachweis(db, t, pos, date(2026, 12, 1))
    _gutschrift(db, t, vk, pos, date(2027, 1, 9), 20)  # Skonto bei Zahlung im Januar
    _gutschrift(db, t, vk, pos, date(2027, 3, 1), 50, geaendert_am=date(2027, 3, 1))  # Jahresbonus
    assert [_kz42(db, t, z)[0] for z in ("2026-12", "2027-01", "2027-03", "2027-Q1")] == [
        D(1000), D(-20), D(-50), D(-70)]
    assert voranmeldung.abgleich(db, t, 2026) == [] and voranmeldung.abgleich(db, t, 2027) == []


def test_ungeklaerte_direktbuchungen_stehen_einzeln_und_heben_sich_nicht_auf(kette):  # noqa: F811
    db, t = kette
    _journal(db, t, date(2026, 12, 3), [("1400", 1000, 0), ("8130", 0, 1000)], nummer="DIREKT-PLUS")
    _journal(db, t, date(2026, 12, 20), [("8130", 1000, 0), ("1400", 0, 1000)], nummer="DIREKT-MINUS")
    betrag, klaerungen = _kz42(db, t, "2026-12")
    direkt = [k for k in klaerungen if "ohne Beleg" in k]
    assert betrag == D(0) and len(direkt) == 2
    assert any("DIREKT-PLUS" in k and "1000.00" in k for k in direkt)
    assert any("DIREKT-MINUS" in k and "-1000.00" in k for k in direkt)


def test_wechsel_der_steuerzuordnung_gilt_periodengenau(kette):  # noqa: F811
    db, t = kette
    _konto(db, t, "8131")
    _sql(db, "INSERT INTO domain_erp.steuerzuordnungen (tenant_id, kontenrahmen, kategorie, richtung, erloes_konto, "
             "kz_bemessung, steuerschluessel, anzahlung_steuerschluessel, gueltig_von, quelle, freigabe) VALUES "
             "(:t, 'SKR03', 'EU_TRIANGULAR_INTERMEDIARY_SALE', 'verkauf', '8131', '42', 'D0', 'D1', DATE '2026-12-01', "
             "'test', 'freigegeben')", t=t)
    alt, (alt_pos,) = _rechnung(db, t, date(2026, 11, 10), 1000)  # November: noch 8130
    _nachweis(db, t, alt_pos, date(2026, 11, 2))
    neu, (neu_pos,) = _rechnung(db, t, date(2026, 12, 10), 400, konto="8131")  # Dezember: 8131
    _nachweis(db, t, neu_pos, date(2026, 12, 2))
    assert [_kz42(db, t, z) for z in ("2026-11", "2026-12")] == [(D(1000), []), (D(400), [])]

    # Im Dezember auf das alte Konto gebucht: kein Kz-42-Konto mehr - die Fibu-Buchung passt nicht zum Nachweis.
    falsch, (falsch_pos,) = _rechnung(db, t, date(2026, 12, 11), 300)
    _nachweis(db, t, falsch_pos, date(2026, 12, 3))
    betrag, klaerungen = _kz42(db, t, "2026-12")
    assert betrag == D(700) and any("gebucht 0.00" in k and "bestätigt 300.00" in k for k in klaerungen)


def _anmeldung(db, t, zeitraum):
    import asyncio

    from app.api.v1.endpoints import vat_return_export as api

    request = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "steuer-test"}))
    neu = asyncio.run(api.calculate_vat_return(api.VATReturnCalculationRequest(period=zeitraum), request, t, db))
    asyncio.run(api.validate_vat_return(neu.id, request, t, db))
    asyncio.run(api.approve_vat_return(neu.id, request, t, db))
    return neu, lambda ticket: asyncio.run(api.submit_vat_return(
        neu.id, api.VATReturnSubmitRequest(transferticket=ticket), request, t, db))


def test_berichtigung_ist_eine_neue_fassung_ohne_doppelmeldung(kette):  # noqa: F811
    import asyncio

    from fastapi import HTTPException
    from sqlalchemy.exc import DBAPIError

    from app.api.v1.endpoints import vat_return_export as api
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    db, t = kette
    _sql(db, "INSERT INTO domain_erp.ustva_quellenfreigaben (tenant_id, ab_monat, bearbeiter, begruendung) "
             "VALUES (:t, '2026-02', 'test', 'Steuerzuordnungen fuer den Test')", t=t)
    vk, (pos,) = _rechnung(db, t, date(2026, 11, 10), 1000)
    _nachweis(db, t, pos, date(2026, 11, 5))

    erst, uebermitteln = _anmeldung(db, t, "2026-11")
    assert uebermitteln("TT-ERST-0001").status == "submitted" and erst.version == 1
    with pytest.raises(HTTPException) as fehler:  # unveraendert: keine zweite Meldung
        asyncio.run(api.calculate_vat_return(api.VATReturnCalculationRequest(period="2026-11"),
                                             SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "x"})), t, db))
    assert fehler.value.status_code == 409

    # Falscher Meldemonat (§ 18b): der Ursprung wird berichtigt, der November bekommt eine neue Fassung.
    zm.beleg_berichtigen(db, t, pos, zm.ZmBelegberichtigung(
        ust_id=C, meldeart="dreieck", meldemonat="2026-10", bemessungsgrundlage=D(1000), nachweisreferenz="T",
        begruendung="Ausfuehrung schon im Oktober", frist_ausnahme="Synthetischer Testfall ohne Frist"), "test")
    bedarf = api.abgleich(2026, t, db).berichtigungsbedarf
    assert len(bedarf) == 1 and bedarf[0].startswith("2026-11")
    zweit, uebermitteln_zweit = _anmeldung(db, t, "2026-11")
    assert (zweit.version, zweit.berichtigung_von, zweit.total_sales_net) == (2, erst.id, D(0))
    xml = asyncio.run(api.export_elster_xml(zweit.id, t, db)).body.decode("iso-8859-15")
    assert "<Kz10>1</Kz10>" in xml

    # Eine zweite Berichtigung derselben Fassung wird nicht uebermittelt (keine Doppelmeldung).
    _sql(db, "INSERT INTO domain_erp.vat_returns (id, tenant_id, period, return_type, total_sales_net, total_input_tax, "
             "total_output_tax, vat_payable, positions, berechnungsquelle, status, calculated_at, approved_at, "
             "approved_by, version, berichtigung_von, created_at, updated_at) VALUES ('dritte-' || :t, :t, '2026-11', "
             "'monthly', 0, 0, 0, 0, '[]', 'steuerzuordnungen', 'approved', now(), now(), 'x', 2, :v, now(), now())",
         t=t, v=erst.id)
    assert uebermitteln_zweit("TT-BER-0002").status == "submitted"
    with pytest.raises(HTTPException) as fehler:
        asyncio.run(api.submit_vat_return(f"dritte-{t}", api.VATReturnSubmitRequest(transferticket="TT-BER-0003"),
                                          SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "x"})), t, db))
    assert fehler.value.status_code == 409
    assert [_kz42(db, t, z)[0] for z in ("2026-10", "2026-11", "2026-Q4")] == [D(1000), D(0), D(1000)]

    # Uebermittelt ist uebermittelt: weder aendern noch loeschen.
    with db.begin_nested() as punkt:
        with pytest.raises(DBAPIError, match="nur fortgeschrieben"):
            _sql(db, "UPDATE domain_erp.vat_returns SET notes = 'x' WHERE id = :id", id=erst.id)
        punkt.rollback()
    with db.begin_nested() as punkt:
        with pytest.raises(DBAPIError, match="nur fortgeschrieben"):
            _sql(db, "DELETE FROM domain_erp.vat_returns WHERE id = :id", id=zweit.id)
        punkt.rollback()


def test_offener_sachverhalt_sperrt_freigabe_und_uebermittlung(kette):  # noqa: F811
    import asyncio

    from fastapi import HTTPException

    from app.api.v1.endpoints import vat_return_export as api

    db, t = kette
    _sql(db, "INSERT INTO domain_erp.ustva_quellenfreigaben (tenant_id, ab_monat, bearbeiter, begruendung) "
             "VALUES (:t, '2026-02', 'test', 'Steuerzuordnungen fuer den Test')", t=t)
    vk, (pos,) = _rechnung(db, t, date(2026, 11, 10), 1000)
    _nachweis(db, t, pos, date(2026, 11, 5))
    _, uebermitteln = _anmeldung(db, t, "2026-11")
    # Nach der Freigabe kommt eine Rechnung ueber eine Novemberlieferung (im Januar gebucht, ohne Nachweis) hinzu.
    spaet, _ = _rechnung(db, t, date(2027, 1, 15), 250)
    _lieferschein(db, t, date(2026, 11, 28), spaet)
    db.commit()  # die Ablehnung rollt ihre eigene Arbeit zurueck, nicht den Sachverhalt
    with pytest.raises(HTTPException) as fehler:
        uebermitteln("TT-SPERRE-01")
    assert fehler.value.status_code == 409 and fehler.value.detail["klaerungen"]
    with pytest.raises(HTTPException):
        asyncio.run(api.calculate_vat_return(api.VATReturnCalculationRequest(period="2026-11"),
                                             SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "x"})), t, db))
