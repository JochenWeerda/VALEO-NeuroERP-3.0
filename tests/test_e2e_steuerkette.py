"""Durchgaengiger End-to-End-Test der Steuer- und Belegkette (Auftrag 07.12.2026, Punkt 8).

Einkauf -> Anzahlung -> Streckengeschaeft (Dreieck NL -> DE -> DK) -> Lieferung -> Schlussrechnung -> KoSIT ->
Finanzbuchhaltung -> Zahlung -> ZM -> UStVA -> Periodenabschluss.

Ueber die echten Dienste (DocflowService.release/post_document, Steuerfindung, Buchungsdienst, Zahlungseingang,
E-Rechnung mit Referenzvalidator, ZM, Voranmeldung, Periodensperre). Nur synthetische Partner, USt-IdNrn., Konten und
Betraege; alles in einer zurueckgerollten Transaktion auf dem Pruefstand.
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

D = Decimal
A, B, C = "NL123456789B01", "DE123456789", "DK12345678"  # erster Lieferer, wir (erster Abnehmer), letzter Abnehmer


@pytest.fixture()
def kette():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t = f"e2e-{uuid.uuid4().hex[:8]}"
            einstellungen = ('{"ust_id": "%s", "anschrift": {"strasse": "Testweg 1", "plz": "26000", "ort": "Teststadt"},'
                             ' "rechnungskontakt": {"name": "Buchhaltung", "telefon": "+49 4941 1", '
                             '"email": "rechnung@example.org"}, "bank": {"iban": "DE02120300000000202051"}}') % B
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active, settings) VALUES "
                              "(:t, 'Testhandel eG', true, CAST(:s AS jsonb))"), {"t": t, "s": einstellungen})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            _stammdaten(db, t)
            db.commit()  # Sicherungspunkt; die aeussere Transaktion rollt am Ende alles zurueck
            yield db, t
        finally:
            tx.rollback()


def _stammdaten(db, t):
    from sqlalchemy import text

    from app.finance.steuerschluessel import richte_skr03_ein

    richte_skr03_ein(db, t)
    konten = {}
    for nr, art in (("1200", "asset"), ("1400", "asset"), ("8130", "revenue"), ("1719", "liability"),
                    ("3200", "expense")):
        if not db.execute(text("SELECT 1 FROM domain_erp.chart_of_accounts WHERE tenant_id = :t AND account_number = :nr"),
                          {"t": t, "nr": nr}).first():
            konten[nr] = str(uuid.uuid4())
            db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                            "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                            "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
    db.execute(text("INSERT INTO domain_erp.bank_accounts (id, tenant_id, account_number, bank_name, iban, bic, currency, "
                    "balance, is_active, gl_account_id) VALUES (:id, :t, '1', 'Testbank', 'DE02120300000000202051', "
                    "'BYLADEM1001', 'EUR', 0, true, :gl)"), {"id": str(uuid.uuid4()), "t": t, "gl": konten["1200"]})
    # Steuerschluessel (synthetisch): Dreiecksverkauf, Anzahlung, Dreieckseinkauf - alle ohne Steuer.
    for code, erloes, aufwand in (("D0", "8130", None), ("D1", "1719", None), ("D2", None, "3200")):
        db.execute(text("INSERT INTO domain_erp.tax_keys (id, tenant_id, code, bezeichnung, steuersatz, gueltig_von, "
                        "revenue_account, expense_account, intracom, active, country) VALUES (gen_random_uuid(), :t, "
                        ":c, :c, 0, DATE '2026-01-01', :e, :a, true, true, 'DE')"),
                   {"t": t, "c": code, "e": erloes, "a": aufwand})
    for zuordnung in (
            {"kategorie": "EU_TRIANGULAR_INTERMEDIARY_SALE", "richtung": "verkauf", "erloes_konto": "8130",
             "kz_bemessung": "42", "steuerschluessel": "D0", "anzahlung_steuerschluessel": "D1"},
            {"kategorie": "EU_TRIANGULAR_INTERMEDIARY_PURCHASE", "richtung": "einkauf", "aufwand_konto": "3200",
             "steuerschluessel": "D2"}):
        werte = {"tenant_id": t, "kontenrahmen": "SKR03", "gueltig_von": date(2026, 1, 2), "quelle": "e2e",
                 "freigabe": "freigegeben", **zuordnung}
        db.execute(text(f"INSERT INTO domain_erp.steuerzuordnungen ({', '.join(werte)}) "
                        f"VALUES ({', '.join(':' + k for k in werte)})"), werte)
    for nummer in (A, C):  # VIES-Bestaetigung der auslaendischen Beteiligten
        db.execute(text("INSERT INTO domain_crm.ust_id_pruefungen (tenant_id, geprueft_ust_id, provider, status) "
                        "VALUES (:t, :nr, 'VIES', 'VALID')"), {"t": t, "nr": nummer})
    db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, "
                    "steuerschluessel_verkauf, steuerschluessel_einkauf, lagerorte, is_active) VALUES "
                    "(:id, :t, 'W-1', 'Weizen', 'dt', '3', '9', '[]', true)"), {"id": f"{t}-W-1", "t": t})
    for bp, land, vat, art in (("bp-dk", "DK", C, "eu_unternehmer"), ("bp-nl", "NL", A, "eu_unternehmer")):
        db.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                        "status, country, vat_id, tax_type, created_at, updated_at) VALUES (:bp, :t, :bp, :bp, "
                        "'active', :land, :vat, :art, now(), now())"),
                   {"bp": f"{t}-{bp}", "t": t, "land": land, "vat": vat, "art": art})
    db.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
                    "email, postal_code, city, country, is_active, created_at, updated_at) VALUES (:id, :t, 'K-DK', "
                    "'Testkunde DK', :bp, 'einkauf@example.org', '1000', 'Testby', 'DK', true, now(), now())"),
               {"id": f"{t}-kd-DK", "t": t, "bp": f"{t}-bp-dk"})
    db.execute(text("INSERT INTO domain_einkauf.lieferanten (id, tenant_id, lieferantennummer, firmenname, partner_id) "
                    "VALUES (gen_random_uuid(), :t, 'L-NL', 'Testlieferant NL', :bp)"), {"t": t, "bp": f"{t}-bp-nl"})


DREIECK = {"rolle": "erster_abnehmer", "ust_id_erster_lieferer": A, "ust_id_erster_abnehmer": B,
           "ust_id_letzter_abnehmer": C, "transport_durch": "erster_lieferer", "unmittelbarer_warenfluss": "ja",
           "ansaessig_im_bestimmungsland": "nein"}
BEWEGUNG = {"warenbewegung__abgangsland": "NL", "warenbewegung__bestimmungsland": "DK"}
TEXTE = f"Innergemeinschaftliches Dreiecksgeschaeft nach § 25b UStG. Steuerschuldnerschaft des Leistungsempfaengers. {B} {C}"


def _beleg(db, t, art, partner, positionen, datum, **mehr):
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    feld = "supplier_id" if art.startswith("purchase") else "customer_id"
    neu = DocflowService(db, t, "e2e").create_document(DocflowCreateRequest.model_validate({
        "doc_type": art, "doc_number": f"E2E-{uuid.uuid4().hex[:6]}", feld: partner,
        "document_date": f"{datum.isoformat()}T10:00:00", "items": positionen, **mehr}))
    return neu["id"] if isinstance(neu, dict) else neu


def _freigeben_und_buchen(db, t, beleg, akteur="e2e"):
    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.services.docflow_service import DocflowService

    svc = DocflowService(db, t, akteur)
    svc.release(beleg, f"r-{uuid.uuid4().hex}", None, akteur)
    svc.post_document(beleg, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}", posted_by=akteur))
    return svc.fetch_header(beleg)


def _gegenbuchung(db, t, buchung):
    from sqlalchemy import text

    neu = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                    "document_number, document_type, description, status, period) SELECT :neu, tenant_id, :nr, "
                    "entry_date, posting_date, document_number, 'storno', 'Gegenbuchung', 'posted', period "
                    "FROM domain_erp.journal_entries WHERE id = :alt"),
               {"neu": neu, "alt": buchung, "nr": f"G-{neu[:8]}"})
    db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, "
                    "tenant_id, debit_amount, credit_amount) SELECT gen_random_uuid(), :neu, account_id, line_number, "
                    "tenant_id, credit_amount, debit_amount FROM domain_erp.journal_entry_lines "
                    "WHERE journal_entry_id = :alt"), {"neu": neu, "alt": buchung})
    return neu


def _verknuepfe(db, t, von, nach, art="delivery_to_invoice"):
    from sqlalchemy import text

    db.execute(text("INSERT INTO domain_docflow.document_links (id, tenant_id, from_header_id, to_header_id, relation_type, "
                    "from_item_id, to_item_id, quantity_linked, created_at) SELECT gen_random_uuid(), :t, :von, :nach, "
                    ":art, a.id, b.id, 1, now() FROM domain_docflow.document_items a, domain_docflow.document_items b "
                    "WHERE a.header_id = :von AND b.header_id = :nach LIMIT 1"),
               {"t": t, "von": von, "nach": nach, "art": art})


def _salden(db, t, periode):
    from sqlalchemy import text

    return {k: D(str(v)) for k, v in db.execute(text("""
        SELECT coa.account_number, SUM(l.debit_amount - l.credit_amount) FROM domain_erp.journal_entry_lines l
        JOIN domain_erp.journal_entries je ON je.id = l.journal_entry_id
        JOIN domain_erp.chart_of_accounts coa ON coa.id = l.account_id
        WHERE je.tenant_id = :t AND je.status = 'posted' AND je.period <= :p GROUP BY coa.account_number"""),
        {"t": t, "p": periode}).all()}


def test_e2e_einkauf_anzahlung_dreieck_schlussrechnung_kosit_fibu_zahlung_zm_ustva_abschluss(kette):
    from sqlalchemy import text

    from app.finance.steuerfindung import voranmeldung
    from app.finance.steuerfindung import zusammenfassende_meldung as zm
    from app.services.docflow_service import DocflowService
    from app.services.finance_clearing_service import FinanceClearingService

    db, t = kette
    kunde = f"{t}-kd-DK"
    lieferant = db.execute(text("SELECT id::text FROM domain_einkauf.lieferanten WHERE tenant_id = :t"),
                           {"t": t}).scalar()
    flach = {f"dreiecksgeschaeft__{k}": v for k, v in DREIECK.items()}

    # 1. Einkauf (Streckengeschaeft: Ware direkt NL -> DK), Gegenbeleg folgt.
    ek = _beleg(db, t, "purchase_invoice", lieferant, [{"article_number": "W-1", "unit": "dt", "quantity": 10, "unit_price": 80,
                                                        "tax_code": "D2"}], date(2026, 11, 2), **BEWEGUNG, **flach,
                dreiecksgeschaeft__gegenbeleg="folgt")
    ek_nr = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :h"), {"h": ek}).scalar()

    # 2. Anzahlung (Oktober): eigener Schluessel, kein Kz 42, keine ZM.
    anz = _beleg(db, t, "sales_invoice", kunde, [{"article_number": "W-1", "unit": "dt", "quantity": 1, "unit_price": 300,
                                                  "tax_code": "D1"}], date(2026, 10, 15), **BEWEGUNG, **flach,
                 dreiecksgeschaeft__gegenbeleg=ek_nr, abrechnung__rechnungsart="anzahlungsrechnung",
                 texte__fusstext=TEXTE)
    anz_kopf = _freigeben_und_buchen(db, t, anz)
    assert anz_kopf["status"] == "posted"
    FinanceClearingService(db, t).record_payment(str(anz_kopf["doc_number"]), 300.0, zahlungsdatum=date(2026, 10, 20),
                                                 bediener="e2e")

    # 3. Lieferung (Ausfuehrung 28.11.) und 4. Schlussrechnung (Dezember) ueber das Gesamtentgelt.
    ls = _beleg(db, t, "sales_delivery", kunde, [{"article_number": "W-1", "unit": "dt", "quantity": 10, "unit_price": 0}],
                date(2026, 11, 28), **BEWEGUNG)
    vk = _beleg(db, t, "sales_invoice", kunde, [{"article_number": "W-1", "unit": "dt", "quantity": 10, "unit_price": 100,
                                                 "tax_code": "D0"}], date(2026, 12, 2), **BEWEGUNG, **flach,
                dreiecksgeschaeft__gegenbeleg=ek_nr, abrechnung__rechnungsart="schlussrechnung",
                abrechnung__anzahlungsrechnungen=str(anz_kopf["doc_number"]), texte__fusstext=TEXTE)
    _verknuepfe(db, t, ls, vk)  # Belegkette Lieferschein -> Rechnung (Ausfuehrungsmonat aus dem Lieferschein)
    vk_kopf = _freigeben_und_buchen(db, t, vk)
    vk_nr = str(vk_kopf["doc_number"])
    offen = db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE tenant_id = :t AND rechnungsnr = :nr"),
                       {"t": t, "nr": vk_nr}).scalar()
    assert D(str(offen)) == D("700.00")  # Restforderung nach Verrechnung der Anzahlung

    # 5. E-Rechnung mit Referenzvalidator (KoSIT) und Pruefbericht im Archiv.
    from app.api.v1.endpoints.belege import beleg_lesen
    from app.services.beleg_erechnung import erzeuge_und_archiviere

    nutzer = {"sub": "e2e", "roles": ["admin"]}
    dateiname, neu = erzeuge_und_archiviere(db, t, beleg_lesen("sales_invoice", vk, t, db, nutzer), "e2e")
    assert neu and dateiname.startswith("XRechnung_")
    xml = bytes(db.execute(text("SELECT content_bytes FROM domain_docflow.document_artifacts WHERE header_id = :h "
                                "AND artifact_type = 'xml'"), {"h": vk}).scalar()).decode("utf-8")
    assert "<cbc:ID>AE</cbc:ID>" in xml and "VATEX-EU-AE" in xml and "PrepaidAmount" in xml and C in xml

    # 6. Einkauf jetzt endgueltig (Ausgangsrechnung freigegeben) - buchen ohne Erwerbsteuer.
    db.execute(text("UPDATE domain_docflow.document_headers SET bausteine = jsonb_set(bausteine, "
                    "'{dreiecksgeschaeft,gegenbeleg}', to_jsonb(CAST(:nr AS text))) WHERE id = :h"), {"h": ek, "nr": vk_nr})
    ek_kopf = _freigeben_und_buchen(db, t, ek)
    entscheidung = db.execute(text("SELECT metadata -> 'steuerentscheidung' ->> 'kategorie' FROM "
                                   "domain_docflow.document_items WHERE header_id = :h"), {"h": ek}).scalar()
    assert ek_kopf["status"] == "posted" and entscheidung == "EU_TRIANGULAR_INTERMEDIARY_PURCHASE"

    # 7. Zahlung der Restforderung - Bank an Forderung.
    FinanceClearingService(db, t).record_payment(vk_nr, 700.0, zahlungsdatum=date(2026, 12, 10), bediener="e2e")

    # 8. Fibu: Erloes 1000 nur aus der Schlussrechnung, Anzahlungskonto ausgeglichen, Forderung 0, Bank 1000.
    salden = _salden(db, t, "2026-12")
    assert salden["8130"] == D("-1000.00") and salden.get("1719", D(0)) == D(0)
    assert salden.get("1400", D(0)) == D(0) and salden["1200"] == D("1000.00")

    # 8a. Ohne Ausfuehrungsnachweis: nirgends in Kz 42, Klaerung im Ausfuehrungsmonat (Lieferschein) und im
    # Buchungsmonat, sonst nirgends - kein starres Zeitfenster.
    for monat in ("2026-11", "2026-12"):
        offen_va = voranmeldung.berechne(db, t, monat)
        assert "42" not in {z.kennzahl for z in offen_va.zeilen}
        (klaerung,) = offen_va.klaerungen
        assert vk_nr in klaerung and "Ausführungsnachweis" in klaerung and "1000.00" in klaerung
        assert "Lieferschein" in klaerung and "2026-11" in klaerung
    assert voranmeldung.berechne(db, t, "2026-10").klaerungen == []

    # 9. ZM: Dreieck im Ausfuehrungsmonat (November), Anzahlungszeile abgelehnt.
    request = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "e2e"}))
    from app.api.v1.endpoints import zusammenfassende_meldung as api
    from app.core.exceptions import ValidationFailedError

    vk_pos = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"), {"h": vk}).scalar()
    anz_pos = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"), {"h": anz}).scalar()
    with pytest.raises(ValidationFailedError, match="Anzahlung"):
        zm.bestaetigen(db, t, zm.ZmBestaetigung(position_id=anz_pos, meldeart="dreieck", ausgefuehrt_am=date(2026, 11, 28),
                                                ust_id=C, begruendung="Anzahlung"), "e2e")
    assert api.bestaetigen(zm.ZmBestaetigung(position_id=vk_pos, meldeart="dreieck", ausgefuehrt_am=date(2026, 11, 28),
                                             ust_id=C, begruendung="Dreieck"), request, t, db).meldemonat == "2026-11"
    (zeile,) = api.vorschau("2026-Q4", t, db).zeilen
    assert (zeile.ust_id, zeile.meldeart, zeile.bemessungsgrundlage) == (C, "dreieck", D("1000.00"))
    stand = api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2026-Q4", begruendung="E2E Q4"), request, t, db)
    assert api.meldestand_export(stand.id, t, db).meldungsart == "erstmeldung"

    # 10. UStVA: Kz 42 im Ausfuehrungsmonat November (§ 18b Satz 3 UStG); die Buchung bleibt im Dezember.
    def kz42(zeitraum):
        va = voranmeldung.berechne(db, t, zeitraum)
        assert va.klaerungen == []
        betrag = next((z.bemessungsgrundlage for z in va.zeilen if z.kennzahl == "42"), D(0))
        assert va.umsatz_netto == betrag and va.zahllast == D(0)
        return betrag

    assert [kz42(z) for z in ("2026-10", "2026-11", "2026-12", "2026-Q4")] == [D(0), D(1000), D(0), D(1000)]
    assert db.execute(text("SELECT je.period FROM domain_docflow.document_postings p JOIN domain_erp.journal_entries je "
                           "ON je.id = p.journal_entry_id WHERE p.header_id = :h"), {"h": vk}).scalars().all() == ["2026-12"]
    assert _salden(db, t, "2026-11").get("8130", D(0)) == D(0) and _salden(db, t, "2026-12")["8130"] == D("-1000.00")

    # 10a. Berichtigter Meldemonat (Oktober) und abweichender Betrag schlagen auf die UStVA durch.
    def berichtige(monat, betrag):
        zm.beleg_berichtigen(db, t, vk_pos, zm.ZmBelegberichtigung(
            ust_id=C, meldeart="dreieck", meldemonat=monat, bemessungsgrundlage=D(betrag), nachweisreferenz="E2E",
            begruendung="Berichtigung", frist_ausnahme="Synthetischer Testfall ohne Frist"), "e2e")

    with db.begin_nested() as punkt:
        berichtige("2026-10", "1000")
        # Oktober weicht vom Lieferschein (November) ab: Klaerung in beiden Monaten, bis eine Festlegung freigegeben ist.
        for monat, betrag in (("2026-10", D(1000)), ("2026-11", D(0))):
            va = voranmeldung.berechne(db, t, monat)
            (abweichung,) = va.klaerungen
            assert "Belegkette nennt 2026-11" in abweichung
            assert next((z.bemessungsgrundlage for z in va.zeilen if z.kennzahl == "42"), D(0)) == betrag
        assert kz42("2026-12") == D(0)
        berichtige("2026-11", "900")
        (abweichung,) = voranmeldung.berechne(db, t, "2026-11").klaerungen
        assert vk_nr in abweichung and "900.00" in abweichung
        punkt.rollback()

    # 10b. Storno nach der Bestaetigung: Kz 42 bleibt bis zur ZM-Berichtigung stehen, aber nie ohne Klaerung.
    with db.begin_nested() as punkt:
        vk_buchung = db.execute(text("SELECT journal_entry_id FROM domain_docflow.document_postings WHERE header_id = :h"),
                                {"h": vk}).scalar()
        storno = _gegenbuchung(db, t, vk_buchung)
        db.execute(text("INSERT INTO domain_docflow.document_postings (id, tenant_id, header_id, posting_type, "
                        "journal_entry_id, amount, currency, idempotency_key, posted_at) VALUES (gen_random_uuid(), :t, "
                        ":h, 'reverse', :je, 1000, 'EUR', 'e2e-storno', now())"), {"t": t, "h": vk, "je": storno})
        for monat in ("2026-11", "2026-12"):
            (abweichung,) = voranmeldung.berechne(db, t, monat).klaerungen
            assert "gebucht 0.00" in abweichung and "Storno" in abweichung
        berichtige("2026-11", "0")
        assert [kz42(z) for z in ("2026-11", "2026-12")] == [D(0), D(0)]
        punkt.rollback()

    # 10c. Direktbuchung ohne Beleg: nicht in Kz 42, aber sichtbar.
    with db.begin_nested() as punkt:
        _gegenbuchung(db, t, vk_buchung)
        (direkt,) = voranmeldung.berechne(db, t, "2026-12").klaerungen
        assert "ohne Beleg" in direkt and "-1000.00" in direkt
        punkt.rollback()

    # 11. Periodenabschluss: Oktober gesperrt - eine spaete Zahlung in die Periode wird weder gebucht noch ausgeziffert.
    from app.services.finance_clearing_service import ClearingError
    from app.services.finance_period_service import FinancePeriodService

    FinancePeriodService(db, t).close_period("2026-10", bediener="e2e")
    db.execute(text("UPDATE domain_erp.offene_posten SET offen = 1, op_status = 'offen' WHERE tenant_id = :t "
                    "AND rechnungsnr = :nr"), {"t": t, "nr": vk_nr})
    db.commit()
    with pytest.raises(ClearingError) as abgelehnt:
        FinanceClearingService(db, t).record_payment(vk_nr, 1.0, zahlungsdatum=date(2026, 10, 30), bediener="e2e")
    print("Periodensperre:", abgelehnt.value)
    assert D(str(db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE tenant_id = :t AND rechnungsnr = :nr"),
                            {"t": t, "nr": vk_nr}).scalar())) == D("1")
    assert DocflowService(db, t, "lesen").fetch_header(vk)["status"] == "posted"
