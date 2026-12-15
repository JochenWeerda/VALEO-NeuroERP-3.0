"""Einwaende gegen eine Gutschrift am DocFlow-Kopf (seit 15.12.2026) - synthetische Daten.

* Widerspruch (§ 14 Abs. 2 Satz 3 UStG): nimmt der Gutschrift die Rechnungswirkung ex nunc (BFH XI R 41/20); die
  Vorsteuer wird im Zeitraum des Widerspruchs berichtigt (Abschn. 14.3 Abs. 4 UStAE). Beleg und Buchung bleiben.
* Beanstandung (Menge, Qualitaet, Betrag): kaufmaennisch, sperrt die Zahlung bis zur Klaerung.
* Beide sind Fachaktionen der Belegmaske (``/belege/{belegart}/{id}/actions/{aktion}``) und protokolliert am Beleg.
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core.exceptions import EntityNotFoundError, ValidationFailedError

D = Decimal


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
            t = f"vk-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            konten = {}
            for nr, art in (("3400", "expense"), ("1576", "asset"), ("1600", "liability"), ("1590", "asset")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            db.execute(text(
                "INSERT INTO domain_erp.tax_keys (id, tenant_id, code, bezeichnung, steuersatz, debit_account, active, "
                "gueltig_von) VALUES (gen_random_uuid()::text, :t, 'VK', 'Vorsteuer Test', 19, '1576', true, "
                "'2026-01-01')"), {"t": t})
            yield db, t, konten
        finally:
            tx.rollback()


def _gutschrift(db, t, konten, *, status="posted", gebucht=True, quelle="self_billing"):
    """Gebuchte Gutschrift als DocFlow-Kopf (purchase_invoice, Quelle self_billing) mit Buchung."""
    kopf = str(uuid.uuid4())
    nummer = f"PIV-{kopf[:8]}"
    db.execute(text(
        "INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, status, document_date, "
        "source_system, source_ref, total_net, total_tax, total_gross) VALUES (:id, :t, 'purchase_invoice', :nr, :st, "
        "DATE '2026-10-05', :q, :ref, 1000, 190, 1190)"),
        {"id": kopf, "t": t, "nr": nummer, "st": status, "q": quelle, "ref": f"HA:{kopf}"})
    je = None
    if gebucht:
        je = str(uuid.uuid4())
        db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                        "description, status, period) VALUES (:id, :t, :nr, :d, :d, 'Gutschrift', 'posted', '2026-10')"),
                   {"id": je, "t": t, "nr": f"AP-{kopf[:8]}", "d": date(2026, 10, 5)})
        for i, (konto, soll, haben) in enumerate((("3400", "1000", "0"), ("1576", "190", "0"), ("1600", "0", "1190")), 1):
            db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, "
                            "tenant_id, debit_amount, credit_amount) VALUES (:id, :je, :k, :n, :t, :s, :h)"),
                       {"id": str(uuid.uuid4()), "je": je, "k": konten[konto], "n": i, "t": t, "s": D(soll),
                        "h": D(haben)})
        db.execute(text("INSERT INTO domain_docflow.document_postings (id, tenant_id, header_id, posting_type, "
                        "journal_entry_id, posted_at) VALUES (:id, :t, :h, 'post', :je, now())"),
                   {"id": str(uuid.uuid4()), "t": t, "h": kopf, "je": je})
    return kopf, je


def _einwand(db, t, kopf, art):
    return db.execute(text("SELECT stand, grund, anlass, betrag, korrektur_journal_id, erfasst_am FROM "
                           "domain_docflow.gutschrift_einwaende WHERE tenant_id = :t AND header_id = :h AND art = :a"),
                      {"t": t, "h": kopf, "a": art}).mappings().first()


def test_widerspruch_nimmt_die_rechnungswirkung_ohne_den_beleg_zu_aendern(sitzung):
    from app.finance.steuerfindung.gutschrift import stand_der_gutschrift, widerspruch_erfassen

    db, t, konten = sitzung
    kopf, _je = _gutschrift(db, t, konten)
    ergebnis = widerspruch_erfassen(db, t, kopf, "Menge und Preis nicht anerkannt", "lieferant-1")
    assert ergebnis["rechnungswirkung"] is False and ergebnis["vorsteuer_korrektur"] == "offen"
    beleg = db.execute(text("SELECT status, total_gross FROM domain_docflow.document_headers WHERE id = :id"),
                       {"id": kopf}).one()
    assert (beleg[0], D(str(beleg[1]))) == ("posted", D("1190"))  # der Beleg bleibt, wie er ist
    assert _einwand(db, t, kopf, "widerspruch")["stand"] == "offen"
    assert stand_der_gutschrift(db, t, kopf)["offene_einwaende"] == ["widerspruch"]
    protokoll = db.execute(text("SELECT payload FROM domain_docflow.document_command_log WHERE header_id = :h "
                                "AND command = 'gutschrift_widerspruch'"), {"h": kopf}).scalar()
    assert protokoll["vorsteuer"] == "190.00"
    with pytest.raises(ValidationFailedError, match="bereits Widerspruch"):
        widerspruch_erfassen(db, t, kopf, "nochmal")
    with pytest.raises(ValidationFailedError, match="Grund"):
        widerspruch_erfassen(db, t, kopf, "  ")


def test_widerspruch_nur_gegen_gebuchte_gutschrift(sitzung):
    from app.finance.steuerfindung.gutschrift import widerspruch_erfassen

    db, t, konten = sitzung
    with pytest.raises(EntityNotFoundError):
        widerspruch_erfassen(db, t, str(uuid.uuid4()), "Grund genug")
    entwurf, _ = _gutschrift(db, t, konten, status="draft", gebucht=False)
    with pytest.raises(ValidationFailedError, match="gebuchte"):
        widerspruch_erfassen(db, t, entwurf, "Grund genug")
    fremd, _ = _gutschrift(db, t, konten, quelle="manual")  # Eingangsrechnung, keine Gutschrift
    with pytest.raises(EntityNotFoundError):
        widerspruch_erfassen(db, t, fremd, "Grund genug")


def test_korrektur_im_zeitraum_des_widerspruchs(sitzung):
    from app.finance.steuerfindung.gutschrift import vorsteuer_korrigieren, widerspruch_erfassen
    from app.finance.ustva import kontensalden

    db, t, konten = sitzung
    kopf, _je = _gutschrift(db, t, konten)
    with pytest.raises(ValidationFailedError, match="Ohne Widerspruch"):
        vorsteuer_korrigieren(db, t, kopf, "1590")
    widerspruch_erfassen(db, t, kopf, "Steuerausweis nicht anerkannt", "lieferant-1")
    am = _einwand(db, t, kopf, "widerspruch")["erfasst_am"]
    for falsch, muster in (("", "Gegenkonto"), ("1576", "kein Vorsteuerkonto")):
        with pytest.raises(ValidationFailedError, match=muster):
            vorsteuer_korrigieren(db, t, kopf, falsch)

    ergebnis = vorsteuer_korrigieren(db, t, kopf, "1590", "buchhaltung")
    assert ergebnis["korrigiert"] == {"1576": "190.00"} and ergebnis["journal_id"]
    periode = am.strftime("%Y-%m")
    journal = db.execute(text("SELECT period, status, source FROM domain_erp.journal_entries WHERE id = :j"),
                         {"j": ergebnis["journal_id"]}).one()
    assert tuple(journal) == (periode, "posted", "gutschrift_widerspruch")  # ex nunc: Zeitraum des Widerspruchs
    salden = kontensalden(db, t, [periode])
    assert salden["1576"] == (D("0"), D("190.00")) and salden["1590"] == (D("190.00"), D("0"))
    assert kontensalden(db, t, ["2026-10"])["1576"] == (D("190.00"), D("0"))  # Gutschriftbuchung unveraendert
    einwand = _einwand(db, t, kopf, "widerspruch")
    assert (einwand["stand"], einwand["korrektur_journal_id"]) == ("erledigt", ergebnis["journal_id"])
    with pytest.raises(ValidationFailedError, match="nicht offen"):
        vorsteuer_korrigieren(db, t, kopf, "1590")


def test_ohne_gebuchte_vorsteuer_nichts_zu_buchen(sitzung):
    from app.finance.steuerfindung.gutschrift import vorsteuer_korrigieren, widerspruch_erfassen

    db, t, konten = sitzung
    kopf, _ = _gutschrift(db, t, konten, gebucht=False)
    widerspruch_erfassen(db, t, kopf, "Preis nicht anerkannt")
    ergebnis = vorsteuer_korrigieren(db, t, kopf, "1590")
    assert ergebnis["journal_id"] is None and "nichts zu buchen" in ergebnis["hinweis"]

    kopf2, _ = _gutschrift(db, t, konten)
    widerspruch_erfassen(db, t, kopf2, "Steuerausweis nicht anerkannt")
    with pytest.raises(ValidationFailedError):
        vorsteuer_korrigieren(db, t, kopf2, "9999")  # Gegenkonto nicht im Kontenplan


def test_beanstandung_sperrt_die_zahlung_bis_zur_klaerung(sitzung):
    from app.finance.aufrechnung import pruefe_zahlbar
    from app.finance.steuerfindung.gutschrift import beanstanden, beanstandung_klaeren

    db, t, konten = sitzung
    kopf, _ = _gutschrift(db, t, konten)
    for anlass, grund, betrag, muster in (("preis", "zu wenig", None, "Anlass"), ("menge", "  ", None, "Begründung"),
                                          ("menge", "Menge zu gering", D("-1"), "positiv")):
        with pytest.raises(ValidationFailedError, match=muster):
            beanstanden(db, t, kopf, anlass, grund, betrag)
    with pytest.raises(ValidationFailedError, match="keine offene"):
        beanstandung_klaeren(db, t, kopf, "erledigt", anerkannt=True)

    nummer = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :id"),
                        {"id": kopf}).scalar()
    db.execute(text("INSERT INTO domain_erp.offene_posten (id, tenant_id, rechnungsnr, konto_typ, offen, op_status, "
                    "waehrung) VALUES (:id, :t, :nr, 'kreditoren', 1190, 'offen', 'EUR')"),
               {"id": str(uuid.uuid4()), "t": t, "nr": nummer})

    def zahlbar() -> bool:
        try:
            pruefe_zahlbar(db, t, op_ids=[], rechnungsnummern=[nummer])
        except ValidationFailedError as fehler:
            assert "offenen Einwand" in str(fehler)
            return False
        return True

    assert zahlbar()
    beanstanden(db, t, kopf, "menge", "Abrechnungsmenge zu gering", D("120.50"), "lieferant-1")
    einwand = _einwand(db, t, kopf, "beanstandung")
    assert (einwand["stand"], einwand["anlass"], D(str(einwand["betrag"]))) == ("offen", "menge", D("120.50"))

    assert not zahlbar()
    beanstandung_klaeren(db, t, kopf, "Nachwiegung bestaetigt die Menge", anerkannt=False, wer="einkauf")
    assert zahlbar()
    einwand = _einwand(db, t, kopf, "beanstandung")
    assert einwand["stand"] == "abgelehnt"
    beanstanden(db, t, kopf, "qualitaet", "Feuchte falsch gemessen")
    assert not zahlbar()
    assert beanstandung_klaeren(db, t, kopf, "Nachberechnung folgt", anerkannt=True)["stand"] == "erledigt"
    assert zahlbar()


def test_fachaktionen_der_maske_rufen_das_kommando(sitzung):
    from app.services import docflow_belegaktionen as aktionen

    db, t, konten = sitzung
    kopf, _ = _gutschrift(db, t, konten)
    nummer = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :id"),
                        {"id": kopf}).scalar()
    satz = aktionen._gutschrift_einwand(db, t, kopf, "widerspruch", "lieferant-1",
                                       {"grund": "Steuerausweis nicht anerkannt"}, nummer)
    assert "Widerspruch" in satz and nummer in satz
    satz = aktionen._gutschrift_einwand(db, t, kopf, "beanstanden", "lieferant-1",
                                       {"anlass": "betrag", "grund": "Preis falsch", "betrag": "12,50"}, nummer)
    assert "beanstandet" in satz
    with pytest.raises(ValidationFailedError, match="keine Zahl"):
        aktionen._gutschrift_einwand(db, t, kopf, "beanstanden", "x", {"anlass": "betrag", "grund": "Preis",
                                                                      "betrag": "zwoelf"}, nummer)
    satz = aktionen._gutschrift_einwand(db, t, kopf, "beanstandung_klaeren", "einkauf",
                                       {"ergebnis": "Preis korrigiert", "entscheidung": "anerkannt"}, nummer)
    assert satz.endswith("erledigt.")
    satz = aktionen._gutschrift_einwand(db, t, kopf, "vorsteuerkorrektur", "buchhaltung", {"gegenkonto": "1590"},
                                       nummer)
    assert "Vorsteuerkorrektur" in satz


def test_gutschrift_ist_dublette_nur_ueber_dieselbe_ernteannahme(sitzung):
    """Zwei Anlieferungen desselben Landwirts am selben Tag mit gleichem Betrag sind zwei Gutschriften (15.12.2026)."""
    from app.services.docflow_freigabe import DocflowFreigabe

    db, t, konten = sitzung
    landwirt = f"bp-{uuid.uuid4().hex[:8]}"
    erste, _ = _gutschrift(db, t, konten)
    zweite, _ = _gutschrift(db, t, konten, status="open", gebucht=False)
    db.execute(text("UPDATE domain_docflow.document_headers SET supplier_id = :s WHERE id IN (:a, :b)"),
               {"s": landwirt, "a": erste, "b": zweite})
    freigabe = DocflowFreigabe(db, t)

    def kopf(doc_id):
        return dict(db.execute(text("SELECT * FROM domain_docflow.document_headers WHERE id = :id"),
                               {"id": doc_id}).mappings().one())

    assert freigabe._dublette(kopf(zweite)) is None  # gleicher Tag, gleicher Betrag, andere Annahme
    db.execute(text("UPDATE domain_docflow.document_headers SET source_ref = (SELECT source_ref FROM "
                    "domain_docflow.document_headers WHERE id = :a) WHERE id = :b"), {"a": erste, "b": zweite})
    nummer = kopf(erste)["doc_number"]
    assert freigabe._dublette(kopf(zweite)) == nummer  # dieselbe Annahme ein zweites Mal: Dublette
    db.execute(text("UPDATE domain_docflow.document_headers SET source_system = 'manual', source_ref = NULL "
                    "WHERE id IN (:a, :b)"), {"a": erste, "b": zweite})
    assert freigabe._dublette(kopf(zweite)) == nummer  # gewoehnliche Eingangsrechnung: Betrag und Tag reichen
