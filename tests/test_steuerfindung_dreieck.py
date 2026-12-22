"""Innergemeinschaftliches Dreiecksgeschaeft (§ 25b UStG) - Vorgabe 06.12.2026, synthetische USt-IdNrn.

Beispiel: NL-Lieferant (A) -> deutscher Landhandel (B, erster Abnehmer) -> daenischer Abnehmer (C), Ware direkt
NL -> DK. Fehlende Angaben sind nie erfuellt (Klaerung), verletzte Voraussetzungen nie still umgedeutet.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import ValidationFailedError
from app.finance.steuerfindung import Steuerfall, bestimme

TAG = date(2026, 11, 28)
A, B, C = "NL123456789B01", "DE123456789", "DK12345678"


def saetze(satzart: str, am: date):
    return {"regel": Decimal("19"), "ermaessigt": Decimal("7")}.get(satzart)


def angaben(**mehr) -> dict:
    return {"rolle": "erster_abnehmer", "ust_id_erster_lieferer": A, "ust_id_erster_abnehmer": B,
            "ust_id_letzter_abnehmer": C, "transport_durch": "erster_lieferer", "unmittelbarer_warenfluss": "ja",
            "ansaessig_im_bestimmungsland": "nein", "gegenbeleg": "EK-1", **mehr}


class AlleGueltig(dict):
    """VIES hat jede auslaendische Nummer bestaetigt (synthetisch)."""

    def get(self, key, default=None):
        return "VALID"


def beleg(**mehr) -> dict:
    return {"anzahl": 1, "doc_type": "purchase_invoice", "status": "open", "doc_number": "EK-1",
            "eigene_nummer": "VK-1", "rueckverweis_fremd": False, "abgangsland": "NL", "bestimmungsland": "DK",
            "artikel": {"W-1": "10"}, "eigene_artikel": {"W-1": "10"}, "texte": {}, **mehr}


def gegenbeleg(angaben_mehr=None, **beleg_mehr) -> dict:
    return {**angaben(gegenbeleg="VK-1", **(angaben_mehr or {})), "_beleg": beleg(**beleg_mehr)}


def ausgangsrechnung(**mehr) -> dict:
    from app.finance.steuerfindung.dreieck import HINWEIS_DREIECK, HINWEIS_STEUERSCHULDNER

    texte = {"fusstext": f"{HINWEIS_DREIECK}. {HINWEIS_STEUERSCHULDNER}. {B} {C}"}
    return gegenbeleg(**{"doc_type": "sales_invoice", "doc_number": "VK-1", "eigene_nummer": "EK-1", "texte": texte,
                         "entscheidungen": ["EU_TRIANGULAR_INTERMEDIARY_SALE"], "abweichungen": 0, "steuer": "0",
                         **mehr})


def fall(richtung="verkauf", gegen=None, **mehr) -> Steuerfall:
    werte = {"richtung": richtung, "leistungsdatum": TAG, "abgangsland": "NL", "bestimmungsland": "DK",
             "warenklasse": "regel", "partner_land": "DK", "partner_unternehmer": True, "ust_id_status": "VALID",
             "dreieck": angaben(), "dreieck_gegenbeleg": gegenbeleg() if gegen is None else gegen,
             "dreieck_ust_status": AlleGueltig()}
    werte.update(mehr)
    return Steuerfall(**werte)


def test_01_gueltiges_dreieck_nl_de_dk_erster_abnehmer_verkauf():
    e = bestimme(fall(), saetze)
    assert (e.kategorie, e.satz, e.steuerschuldner) == ("EU_TRIANGULAR_INTERMEDIARY_SALE", Decimal("0"), "empfaenger")
    assert "§ 25b Abs. 2" in e.rechtsgrundlage and any("§ 14a Abs. 7" in h for h in e.hinweise)


def test_02_03_transport_durch_ersten_lieferer_oder_ersten_abnehmer_als_abnehmer():
    for wer in ("erster_lieferer", "erster_abnehmer_als_abnehmer"):
        assert bestimme(fall(dreieck=angaben(transport_durch=wer)), saetze).kategorie == \
            "EU_TRIANGULAR_INTERMEDIARY_SALE"


@pytest.mark.parametrize("aenderung,grund", [
    ({"transport_durch": "letzter_abnehmer"}, "erste Lieferung ist nicht die bewegte"),            # 4 Abholung durch C
    ({"transport_durch": "erster_abnehmer_als_lieferer"}, "erste Lieferung ist nicht die bewegte"),
    ({"ust_id_letzter_abnehmer": "NL987654321B01"}, "drei verschiedenen"),                       # 5 zwei gleiche Laender
    ({"ust_id_erster_abnehmer": "NL111111111B01"}, "Abgangs- oder Bestimmungsland"),
    ({"ansaessig_im_bestimmungsland": "ja"}, "im Bestimmungsland ansaessig"),                     # 7
    ({"unmittelbarer_warenfluss": "nein"}, "unmittelbarer Warenfluss"),
])
def test_verletzte_voraussetzung_ist_klaerung_nie_umdeutung(aenderung, grund):
    e = bestimme(fall(dreieck=angaben(**aenderung)), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED" and "nicht anwendbar" in e.begruendung and grund in e.begruendung


def test_06_unterschiedliche_ust_id_bei_einkauf_und_verkauf():
    e = bestimme(fall(gegen={"ust_id_erster_abnehmer": "DE999999999"}), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED" and "unterschiedliche USt-IdNrn." in e.begruendung
    ohne = bestimme(fall(gegen={}), saetze)
    assert ohne.kategorie == "TAX_REVIEW_REQUIRED" and "Dreiecksangaben im verknuepften" in ohne.begruendung


def test_10_unvollstaendiger_sachverhalt_ist_klaerung():
    teilweise = {"rolle": "erster_abnehmer", "ust_id_erster_abnehmer": B}
    e = bestimme(fall(dreieck=teilweise, gegen=False), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED" and "unvollstaendig" in e.begruendung
    for fehlt in ("USt-IdNr. erster lieferer", "Transportveranlasser", "unmittelbarer Warenfluss",
                  "verknuepfter Einkauf/Verkauf"):
        assert fehlt in e.begruendung
    assert bestimme(fall(dreieck={"ust_id_erster_abnehmer": B}), saetze).kategorie == "TAX_REVIEW_REQUIRED"


def test_18_einkauf_des_ersten_abnehmers_ohne_erwerbsteuer():
    e = bestimme(fall(richtung="einkauf", partner_land="NL", gegen=ausgangsrechnung()), saetze)
    assert e.kategorie == "EU_TRIANGULAR_INTERMEDIARY_PURCHASE" and e.satz == Decimal("0")
    assert e.steuerschuldner is None and "§ 25b Abs. 3" in e.rechtsgrundlage
    # Ohne Baustein waere es ein regulaerer ig. Erwerb mit deutscher Erwerbsteuer.
    assert bestimme(fall(richtung="einkauf", partner_land="NL", dreieck=None), saetze).kategorie != \
        "EU_TRIANGULAR_INTERMEDIARY_PURCHASE"


@pytest.mark.parametrize("abzug", ["voll", "keiner"])
def test_16_17_letzter_abnehmer_im_inland(abzug):
    letzter = angaben(rolle="letzter_abnehmer", ust_id_erster_abnehmer="ATU12345678",
                      ust_id_letzter_abnehmer="DE123456789", gegenbeleg=None)
    e = bestimme(fall(richtung="einkauf", bestimmungsland="DE", partner_land="AT", dreieck=letzter,
                      vorsteuerabzug=abzug, gegen=None), saetze)
    assert (e.kategorie, e.satz, e.steuerschuldner, e.vorsteuerabzug) == (
        "EU_TRIANGULAR_FINAL_CUSTOMER", Decimal("19"), "empfaenger", abzug)
    unbekannt = bestimme(fall(richtung="einkauf", bestimmungsland="DE", dreieck=letzter, warenklasse="unbekannt"),
                         saetze)
    assert unbekannt.kategorie == "TAX_REVIEW_REQUIRED"


def test_erster_lieferer_bleibt_regulaere_ig_lieferung_und_rolle_passt_zur_richtung():
    erster = angaben(rolle="erster_lieferer", ust_id_erster_lieferer="DE123456789", ust_id_erster_abnehmer="ATU12345678")
    e = bestimme(fall(abgangsland="DE", dreieck=erster), saetze)
    assert e.kategorie == "EU_INTRA_COMMUNITY_SUPPLY"
    # Review 07.12.: die eigene Lieferung ist nur bei passendem Transportveranlasser die bewegte.
    for transport, grund in ((None, "Transportveranlasser fehlt"), ("letzter_abnehmer", "nicht die bewegte"),
                             ("erster_abnehmer_als_lieferer", "nicht die bewegte")):
        ruhend = bestimme(fall(abgangsland="DE", dreieck={**erster, "transport_durch": transport}), saetze)
        assert ruhend.kategorie == "TAX_REVIEW_REQUIRED" and grund in ruhend.begruendung
    assert bestimme(fall(dreieck=angaben(rolle="letzter_abnehmer")), saetze).kategorie == "TAX_REVIEW_REQUIRED"


def test_08_09_rechnungsangaben_und_freigabe():
    from app.finance.steuerfindung.dreieck import (HINWEIS_DREIECK, HINWEIS_STEUERSCHULDNER, rechnung_freigabefaehig,
                                                   rechnungsangaben_fehlen)

    voll = {"fusstext": f"{HINWEIS_DREIECK}. {HINWEIS_STEUERSCHULDNER}. USt-IdNr. {B}, Kunde DK 1234 5678"}
    assert rechnungsangaben_fehlen(voll, angaben()) == []
    ohne_schuldner = {"fusstext": f"{HINWEIS_DREIECK}. {B} {C}"}
    assert rechnungsangaben_fehlen(ohne_schuldner, angaben()) == [HINWEIS_STEUERSCHULDNER]
    ohne_dreieck = {"kopftext": f"{HINWEIS_STEUERSCHULDNER} {B} {C}"}
    assert rechnungsangaben_fehlen(ohne_dreieck, angaben()) == [HINWEIS_DREIECK]
    assert rechnungsangaben_fehlen({"fusstext": f"{HINWEIS_DREIECK} {HINWEIS_STEUERSCHULDNER} {B}"}, angaben()) == [
        "USt-IdNr. letzter abnehmer"]

    pos = [{"pos": 1, "kategorie": "EU_TRIANGULAR_INTERMEDIARY_SALE", "abweichung": False}]
    kopf = {"doc_type": "sales_invoice", "bausteine": {"dreiecksgeschaeft": angaben(), "texte": ohne_schuldner}}
    with pytest.raises(ValidationFailedError, match="Steuerschuldnerschaft"):
        rechnung_freigabefaehig(kopf, pos)
    kopf["bausteine"]["texte"] = voll
    rechnung_freigabefaehig(kopf, pos)
    with pytest.raises(ValidationFailedError, match="Position 1"):
        rechnung_freigabefaehig(kopf, [{**pos[0], "abweichung": True}])  # Steuer ausgewiesen
    rechnung_freigabefaehig({"doc_type": "sales_order"}, pos)  # nur die Rechnung


def test_20_ustva_kz42_kz69_kz66_ueber_freigegebene_zuordnungen():
    """Konsistenz Steuerentscheidung -> Zuordnung -> Buchung -> UStVA (synthetische Konten, Pruefstand)."""
    import os
    import uuid

    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.finance.steuerfindung import voranmeldung
    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t = f"dr-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            konten = {}
            for nr, art in (("1400", "asset"), ("1600", "liability"), ("8126", "revenue"), ("3426", "expense"),
                            ("1787", "liability"), ("1587", "asset")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            for kat, richtung, felder in (
                    ("EU_TRIANGULAR_INTERMEDIARY_SALE", "verkauf", {"erloes_konto": "8126", "kz_bemessung": "42"}),
                    ("EU_TRIANGULAR_FINAL_CUSTOMER", "einkauf",
                     {"aufwand_konto": "3426", "steuer_konto": "1787", "vorsteuer_konto": "1587", "kz_steuer": "69",
                      "kz_vorsteuer": "66"})):
                spalten = ["tenant_id", "kontenrahmen", "kategorie", "richtung", "gueltig_von", "quelle", "freigabe",
                           *felder]
                db.execute(text(f"INSERT INTO domain_erp.steuerzuordnungen ({', '.join(spalten)}) VALUES "
                                f"({', '.join(':' + s for s in spalten)})"),
                           {"tenant_id": t, "kontenrahmen": "SKR03", "kategorie": kat, "richtung": richtung,
                            "gueltig_von": date(2026, 1, 1), "quelle": "test", "freigabe": "freigegeben", **felder})
            for nummer, zeilen in (("DR-VK", [("1400", "1000", "0"), ("8126", "0", "1000")]),
                                   ("DR-EK", [("3426", "500", "0"), ("1587", "95", "0"), ("1600", "0", "500"),
                                              ("1787", "0", "95")])):
                je = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, "
                                "posting_date, description, status, period, document_number) VALUES (:id, :t, :nr, "
                                "DATE '2026-11-28', DATE '2026-11-28', 'Test', 'posted', '2026-11', :nr)"),
                           {"id": je, "t": t, "nr": nummer})
                for i, (konto, soll, haben) in enumerate(zeilen, 1):
                    db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, "
                                    "line_number, tenant_id, debit_amount, credit_amount) VALUES (:id, :je, :k, :n, "
                                    ":t, :s, :h)"), {"id": str(uuid.uuid4()), "je": je, "k": konten[konto], "n": i,
                                                     "t": t, "s": Decimal(soll), "h": Decimal(haben)})
            va = voranmeldung.berechne(db, t, "2026-11")
            kz = {z.kennzahl: z for z in va.zeilen}
            # Handbuchung ohne Beleg und Ausfuehrungsnachweis: Meldemonat unbekannt (§ 18b Satz 3 UStG), also Klaerung.
            # Den Betrag in Kz 42 mit Nachweis prueft tests/test_e2e_steuerkette.py.
            assert "42" not in kz and va.umsatz_netto == Decimal("0.00")
            (klaerung,) = va.klaerungen
            assert "Kennzahl 42" in klaerung and "1000.00" in klaerung and "ohne Beleg" in klaerung
            assert kz["69"].steuer == Decimal("95.00") and kz["66"].steuer == Decimal("95.00")
            assert va.zahllast == Decimal("0.00")  # Steuer nach § 25b Abs. 2 und Vorsteuer heben sich auf
        finally:
            tx.rollback()


# --- Haertung nach dem Code-Review vom 07.12.2026 -------------------------------------------------------------------

@pytest.mark.parametrize("feld,wert", [("unmittelbarer_warenfluss", "unbekannt"),
                                       ("ansaessig_im_bestimmungsland", "vielleicht"),
                                       ("unmittelbarer_warenfluss", True), ("ansaessig_im_bestimmungsland", "Nein")])
def test_auswahlfelder_nur_mit_genau_ja_oder_nein(feld, wert):
    e = bestimme(fall(dreieck=angaben(**{feld: wert})), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED" and "unvollstaendig" in e.begruendung and "unzulaessig" in e.begruendung


def test_vies_pruefung_fuer_alle_auslaendischen_beteiligten():
    ungueltig = bestimme(fall(dreieck_ust_status={A: "VALID", C: "INVALID"}), saetze)
    assert ungueltig.kategorie == "TAX_REVIEW_REQUIRED" and "nicht anwendbar" in ungueltig.begruendung
    assert C in ungueltig.begruendung
    for status in ({A: "VALID"}, {A: "SERVICE_UNAVAILABLE", C: "VALID"}, None):
        offen = bestimme(fall(dreieck_ust_status=status), saetze)
        assert offen.kategorie == "TAX_REVIEW_REQUIRED" and "bestaetigte USt-IdNr.-Pruefung" in offen.begruendung
    # Die eigene deutsche Nummer prueft VIES nicht (wie bei jeder EU-Lieferung).
    assert bestimme(fall(dreieck_ust_status={A: "VALID", C: "QUALIFIED_MATCH"}), saetze).kategorie == \
        "EU_TRIANGULAR_INTERMEDIARY_SALE"


@pytest.mark.parametrize("gegen,grund", [
    (gegenbeleg(anzahl=2), "mehrfach vergeben"),
    (gegenbeleg(doc_number="VK-1"), "verweist auf den Beleg selbst"),
    (gegenbeleg(rueckverweis_fremd=True), "auf einen anderen Einkauf/Verkauf"),
    (gegenbeleg({"rolle": "letzter_abnehmer"}), "andere Rolle"),
    (gegenbeleg({"ust_id_erster_lieferer": "BE0123456789"}), "anderen erster lieferer"),
    (gegenbeleg({"ust_id_letzter_abnehmer": "DK87654321"}), "anderen letzter abnehmer"),
    (gegenbeleg(bestimmungsland="SE"), "andere Warenbewegung"),
    (gegenbeleg(artikel={"W-2": "10"}), "Liefergegenstaende nicht im verknuepften Beleg: W-1"),
    (gegenbeleg(eigene_artikel={"W-1": "12"}), "uebersteigt die Einkaufsmenge"),
    ({**angaben(), "ust_id_erster_abnehmer": B}, "Belegdaten des verknuepften"),
])
def test_gegenbeleg_muss_dieselbe_kette_und_ware_betreffen(gegen, grund):
    e = bestimme(fall(gegen=gegen), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED" and grund in e.begruendung


def test_teillieferung_aus_dem_einkauf_ist_zulaessig():
    teil = gegenbeleg(eigene_artikel={"W-1": "4"})
    assert bestimme(fall(gegen=teil), saetze).kategorie == "EU_TRIANGULAR_INTERMEDIARY_SALE"


@pytest.mark.parametrize("gegen,grund", [
    (gegenbeleg(doc_type="sales_order", doc_number="AU-1", eigene_nummer="EK-1"), "noch nicht freigegeben"),
    (ausgangsrechnung(status="draft"), "noch nicht freigegeben"),
    (ausgangsrechnung(texte={"fusstext": "ohne Angaben"}), "Pflichtangaben nach § 14a Abs. 7"),
])
def test_einkauf_des_ersten_abnehmers_bleibt_vorlaeufig_ohne_ordnungsgemaesse_ausgangsrechnung(gegen, grund):
    e = bestimme(fall(richtung="einkauf", partner_land="NL", gegen=gegen), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED" and "vorlaeufig" in e.begruendung and grund in e.begruendung


def test_klaerung_sperrt_nur_rechnungen_im_dreiecksgeschaeft():
    from app.finance.steuerfindung.dreieck import rechnung_freigabefaehig

    offen = [{"pos": 1, "kategorie": "TAX_REVIEW_REQUIRED", "abweichung": False, "begruendung": "vorlaeufig"}]
    for art in ("purchase_invoice", "sales_invoice"):
        with pytest.raises(ValidationFailedError, match="braucht steuerliche Klaerung"):
            rechnung_freigabefaehig({"doc_type": art, "bausteine": {"dreiecksgeschaeft": angaben()}}, offen)
    # Ohne Dreiecksbaustein bleibt es beim Grundsatz "Hinweis statt Sperre"; Bestellungen sperren nie.
    rechnung_freigabefaehig({"doc_type": "purchase_invoice", "bausteine": {}}, offen)
    rechnung_freigabefaehig({"doc_type": "purchase_order", "bausteine": {"dreiecksgeschaeft": angaben()}}, offen)


# --- Randfaelle nach dem zweiten Review vom 07.12.2026 --------------------------------------------------------------

def _m(mengen, einheit="kg", ohne=0):
    return {"mengen": mengen, "einheiten": {a: einheit for a in mengen}, "ohne_artikel": ohne, "unvergleichbar": []}


def test_mengen_in_kanonischer_einheit():
    from app.finance.steuerfindung.beleg import _mengen

    m = _mengen([{"article_number": "W-1", "quantity": 10, "unit": "dt"},
                 {"article_number": "W-1", "quantity": 1, "unit": "t"},
                 {"article_number": "S-1", "quantity": 3, "unit": "Stk"},
                 {"article_number": "", "quantity": 2, "unit": "kg"}])
    assert m["mengen"]["W-1"] == "2000" and m["einheiten"]["W-1"] == "kg" and m["ohne_artikel"] == 1
    assert _mengen([{"article_number": "W-1", "quantity": 1, "unit": "t"},
                    {"article_number": "W-1", "quantity": 1, "unit": "Stk"}])["unvergleichbar"] == ["W-1"]


@pytest.mark.parametrize("gegen,ergebnis", [
    (gegenbeleg(artikel=_m({"W-1": "1000"}), eigene_artikel=_m({"W-1": "1000"})), "EU_TRIANGULAR_INTERMEDIARY_SALE"),
    (gegenbeleg(artikel=_m({"W-1": "1000"}), eigene_artikel=_m({"W-1": "1000"}, "stk")), "umrechenbare Mengeneinheiten"),
    (gegenbeleg(artikel=_m({"W-1": "1000"}), eigene_artikel=_m({"W-1": "1000"}, ohne=1)), "Artikelidentitaet"),
    (gegenbeleg(artikel=_m({"W-1": "1000"}), eigene_artikel=_m({"W-1": "400"}), weitere_artikel=_m({"W-1": "700"})),
     "kumuliert"),
    (gegenbeleg(artikel=_m({"W-1": "1000"}), eigene_artikel=_m({"W-1": "400"}), weitere_artikel=_m({"W-1": "600"})),
     "EU_TRIANGULAR_INTERMEDIARY_SALE"),
])
def test_mengenabgleich_einheiten_artikelidentitaet_und_teilverkaeufe(gegen, ergebnis):
    e = bestimme(fall(gegen=gegen), saetze)
    assert e.kategorie == ergebnis if ergebnis.startswith("EU_") else (
        e.kategorie == "TAX_REVIEW_REQUIRED" and ergebnis in e.begruendung), e.begruendung


@pytest.mark.parametrize("mehr,grund", [
    ({"status": "confirmed"}, "noch nicht freigegeben"),           # nur ausdruecklich zugelassene Status
    ({"entscheidungen": ["TAX_REVIEW_REQUIRED"]}, "festgehaltene Steuerentscheidung"),
    ({"entscheidungen": []}, "festgehaltene Steuerentscheidung"),
    ({"steuer": "190.00"}, "weist Steuer aus"),
    ({"abweichungen": 1}, "weist Steuer aus"),
])
def test_einkauf_endgueltig_nur_mit_historisierter_entscheidung_ohne_steuerausweis(mehr, grund):
    e = bestimme(fall(richtung="einkauf", partner_land="NL", gegen=ausgangsrechnung(**mehr)), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED" and "vorlaeufig" in e.begruendung and grund in e.begruendung


def test_abgelaufene_ust_id_pruefung_traegt_nicht():
    e = bestimme(fall(dreieck_ust_status={A: "VALID", C: "ABGELAUFEN"}), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED" and "ABGELAUFEN" in e.begruendung
