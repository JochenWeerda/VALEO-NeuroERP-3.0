"""Saatgut nach EH: Abnahmetests 3-8 und 10-13 (Spec preisbezug-saatguteinheiten-20261210, Abschnitt 4, PR 4).

Gegen den Pruefstand, zurueckgerollt, nur synthetische Daten. Rechenweg bei keimfaehigem Bezug (Spec Regel 6):
Gewicht je EH = Koerner je EH / Keimfaehigkeit x TKG / 10^6 kg, z. B. 900.000 / 0,95 x 42 g / 10^6 = 39,79 kg.
Die EH bleibt die fuehrende Menge, das Gewicht ergaenzt sie; ohne Partiewerte bleibt es offen.
"""
from __future__ import annotations

import os
import uuid
from decimal import Decimal as D

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


@pytest.fixture
def s(require_db, monkeypatch):
    from app.services.mengeneinheiten_grund import richte_grundeinheiten_ein
    from stammsaetze import lege_kunden_an, lege_lieferanten_an
    from testgrenze import pruefstand_erlaubt

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool,
                              connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
    verbindung = engine.connect()
    aussen = verbindung.begin()
    db = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(db, "commit", db.flush)
    t = f"sg-{uuid.uuid4().hex[:8]}"
    try:
        db.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        kunde, lieferant = str(uuid.uuid4()), str(uuid.uuid4())
        lege_kunden_an(db, t, kunde)
        lege_lieferanten_an(db, t, lieferant)
        richte_grundeinheiten_ein(db, t)
        gruppen = {}
        for nr, bestand, preis in (("EH-EH", "eh", "eh"), ("KG-DT", "kg", "dt")):
            gruppen[nr] = str(uuid.uuid4())
            db.execute(sa.text(
                "INSERT INTO domain_shared.artikel_mengeneinheitengruppen (id, tenant_id, gruppe_nr, bezeichnung, "
                "bestand_einheit, ek_einheit, vk_einheit, preis_einheit, aktiv) VALUES (:id, :t, :nr, :nr, :b, :b, :b, "
                ":p, true)"), {"id": gruppen[nr], "t": t, "nr": nr, "b": bestand, "p": preis})
        # Gebinde: Sack 25 kg und Big Bag 500 kg fest an der Mengeneinheit; Big Bag in EH mit Faktor am Artikel.
        for kz, herkunft, ergebnis, faktor in (("SA25", 1, "kg", 25), ("BB500", 1, "kg", 500), ("BBEH", 3, "eh", None)):
            db.execute(sa.text(
                "INSERT INTO domain_shared.artikel_mengeneinheiten (id, tenant_id, einheit_kuerzel, bezeichnung, aktiv, "
                "gebindetyp, faktorherkunft, ergebniseinheit, dezimalstellen, faktor1) "
                "VALUES (:id, :t, :kz, :kz, true, 1, :h, :e, 3, :f)"),
                {"id": str(uuid.uuid4()), "t": t, "kz": kz, "h": herkunft, "e": ergebnis, "f": faktor})
        yield {"db": db, "t": t, "kunde": kunde, "lieferant": lieferant, "gruppen": gruppen}
    finally:
        db.close()
        aussen.rollback()
        verbindung.close()


def _artikel(s, nr: str, gruppe: str, koerner: int | None = None, bezug: str | None = None, vk: int = 100) -> str:
    aid = f"{s['t']}-{nr}"
    s["db"].execute(sa.text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, category, "
        "mengeneinheitengruppe_id, saatgut_koerner_je_eh, saatgut_kornbezug, lagerorte, is_active) "
        "VALUES (:id, :t, :nr, :nr, :u, :vk, 'Saatgut', :g, :k, :b, '[]', true)"),
        {"id": aid, "t": s["t"], "nr": nr, "u": "EH" if gruppe == "EH-EH" else "kg", "vk": vk,
         "g": s["gruppen"][gruppe], "k": koerner, "b": bezug})
    return aid


def _partie(s, artikel_id: str, charge: str, *, tkg=None, kf=None, netto=None) -> None:
    s["db"].execute(sa.text(
        "INSERT INTO domain_inventory.inventory_lots (id, tenant_id, article_id, warehouse_id, lot_number, initial_qty, "
        "current_qty, unit, tkg_gramm, keimfaehigkeit_prozent, netto_kg_je_eh) "
        "VALUES (:id, :t, :a, 'LAGER-1', :c, 100, 100, 'EH', :tkg, :kf, :n)"),
        {"id": str(uuid.uuid4()), "t": s["t"], "a": artikel_id, "c": charge, "tkg": tkg, "kf": kf, "n": netto})


def _abbild(s, artikel: str, menge, einheit: str = "EH", charge: str | None = None) -> dict | None:
    from app.services.saatgut_position import abbild_der_position

    return abbild_der_position(s["db"], s["t"], {"article_number": artikel, "quantity": D(str(menge)),
                                                  "unit": einheit, "charge": charge})


def _kg(abbild: dict) -> D:
    return D(abbild["kg"]).quantize(D("0.01"))


def test_3_hybridgerste_900000_keimfaehige_koerner_je_eh(s):
    aid = _artikel(s, "HYVIDO-1", "EH-EH", 900_000, "keimfaehig")
    _partie(s, aid, "P-42", tkg=D(42), kf=D(95))
    a = _abbild(s, "HYVIDO-1", 10, charge="P-42")
    assert a["eh"] == "10" and a["garantierte_keimfaehige_koerner"] == "9000000"
    assert (D(a["kg"]) / 10).quantize(D("0.01")) == D("39.79")  # Spec-Beispiel je EH
    assert a["deklaration"] == {"koerner_je_eh": 900000, "kornbezug": "keimfaehig"}
    ohne = _abbild(s, "HYVIDO-1", 10)  # ohne Partie: EH und Garantie stehen, Gewicht offen - kein Raten
    assert ohne["eh"] == "10" and ohne["kg"] is None and "keine Partie" in ohne["hinweis"]


def test_4_hybridgerste_anderer_lieferant_500000_physische_koerner(s):
    aid = _artikel(s, "GERSTE-B", "EH-EH", 500_000, "physisch")
    _partie(s, aid, "P-45", tkg=D(45))  # physisch: TKG genuegt, Keimfaehigkeit nicht noetig
    a = _abbild(s, "GERSTE-B", 4, charge="P-45")
    assert _kg(a) == D("90.00")  # 500.000 x 45 g / 10^6 = 22,5 kg je EH
    assert a["garantierte_keimfaehige_koerner"] is None  # physische Kornzahl ist keine Keimzahlgarantie


def test_5_zwei_partien_desselben_artikels(s):
    aid = _artikel(s, "HYVIDO-2", "EH-EH", 900_000, "keimfaehig")
    _partie(s, aid, "A", tkg=D(42), kf=D(95))
    _partie(s, aid, "B", tkg=D(48), kf=D(90))
    a, b = _abbild(s, "HYVIDO-2", 1, charge="A"), _abbild(s, "HYVIDO-2", 1, charge="B")
    assert a["eh"] == b["eh"] == "1" and a["garantierte_keimfaehige_koerner"] == b["garantierte_keimfaehige_koerner"]
    assert (_kg(a), _kg(b)) == (D("39.79"), D("48.00"))
    # Gemessenes Netto hat Vorrang vor der Rechnung aus TKG und Keimfaehigkeit.
    _partie(s, aid, "C", tkg=D(42), kf=D(95), netto=D("40.10"))
    assert _kg(_abbild(s, "HYVIDO-2", 1, charge="C")) == D("40.10")


def test_6_einkauf_und_verkauf_in_eh_mit_ergaenzendem_gewicht(s):
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    aid = _artikel(s, "MAIS-1", "EH-EH", 50_000, "keimfaehig")
    _partie(s, aid, "M-1", netto=D("16.50"))
    for doc_type, partner, kennung_partner in (("purchase_order", "supplier_id", s["lieferant"]),
                                               ("sales_order", "customer_id", s["kunde"])):
        kennung = DocflowService(s["db"], s["t"], "pruefer").create_document(DocflowCreateRequest.model_validate({
            "doc_type": doc_type, partner: kennung_partner,
            "items": [{"article_number": "MAIS-1", "quantity": 20, "unit": "EH", "unit_price": 95, "charge": "M-1"}]}))
        menge, einheit, abbild = s["db"].execute(sa.text(
            "SELECT quantity, unit, saatgut FROM domain_docflow.document_items WHERE header_id = :h"),
            {"h": kennung}).one()
        assert (menge, einheit) == (D(20), "EH")  # die Position bleibt in EH
        assert abbild["eh"] == "20" and _kg(abbild) == D("330.00") and abbild["partie"]["charge"] == "M-1"
        assert abbild["garantierte_keimfaehige_koerner"] == "1000000"


def test_7_hybridraps_und_hybridroggen_eigene_eh_definitionen(s):
    raps = _artikel(s, "RAPS-H", "EH-EH", 1_500_000, "keimfaehig")
    roggen = _artikel(s, "ROGGEN-H", "EH-EH", 1_000_000, "keimfaehig")
    _partie(s, raps, "R-1", tkg=D("5.5"), kf=D(95))
    _partie(s, roggen, "G-1", tkg=D(35), kf=D(96))
    r, g = _abbild(s, "RAPS-H", 2, charge="R-1"), _abbild(s, "ROGGEN-H", 2, charge="G-1")
    assert (r["garantierte_keimfaehige_koerner"], g["garantierte_keimfaehige_koerner"]) == ("3000000", "2000000")
    assert (_kg(r), _kg(g)) == (D("17.37"), D("72.92"))  # je EH 8,684 und 36,458 kg - keine globale Kornzahl


def test_8_big_bag_mit_mehreren_eh(s):
    aid = _artikel(s, "MAIS-BB", "EH-EH", 50_000, "keimfaehig")
    s["db"].execute(sa.text(
        "INSERT INTO domain_shared.artikel_gebindefaktoren (id, tenant_id, einheit_kuerzel, stufe, artikel_id, faktor1) "
        "VALUES (:id, :t, 'BBEH', 3, :a, 11)"), {"id": str(uuid.uuid4()), "t": s["t"], "a": aid})
    _partie(s, aid, "BB-1", netto=D("16"))
    a = _abbild(s, "MAIS-BB", 2, "BBEH", charge="BB-1")
    assert (a["menge"], a["einheit"], a["faktor"], a["eh"]) == ("2", "BBEH", "11", "22")
    assert a["garantierte_keimfaehige_koerner"] == "1100000" and _kg(a) == D("352.00")


def test_10_gebuchtes_saatgutabbild_bleibt(strecke):  # noqa: F811 - Fixture
    from app.services.saatgut_position import schreibe_saatgut
    from test_qualitaetsabrechnung import _buchen, _entwurf

    db, t, lieferant = strecke
    rechnung, ware = _entwurf(db, t, lieferant)
    _buchen(db, t, rechnung)
    vorher = db.execute(sa.text("SELECT saatgut FROM domain_docflow.document_items WHERE id = :id"), {"id": ware}).scalar()
    assert schreibe_saatgut(db, t, rechnung) == 0  # gebucht: nicht angefasst
    with pytest.raises(DBAPIError, match="festgeschrieben"), db.begin_nested():
        db.execute(sa.text("UPDATE domain_docflow.document_items SET saatgut = '{}'::jsonb WHERE id = :id"),
                   {"id": ware})
    assert db.execute(sa.text("SELECT saatgut FROM domain_docflow.document_items WHERE id = :id"),
                      {"id": ware}).scalar() == vorher


def test_11_z_liniengetreide_vier_saecke_ergeben_ein_dt(s):
    aid = _artikel(s, "WW-Z", "KG-DT")  # ohne Deklaration: Bestand nach Gewicht
    _partie(s, aid, "Z-1", tkg=D(48), kf=D(92))  # Partiewerte fuer Qualitaet und Beratung, nicht fuer die Menge
    a = _abbild(s, "WW-Z", 4, "SA25", charge="Z-1")
    assert (a["kg"], a["dt"], a["eh"]) == ("100", "1", None)
    assert "deklaration" not in a and a["partie"]["tkg_gramm"] == "48"
    assert _abbild(s, "WW-Z", 4, "SA25") is None  # ohne Partie kein Saatgutfall: das Gewicht traegt der Preisbezug


def test_12_big_bag_und_saecke_gleiche_menge_gleicher_warenwert(s):
    from app.core.preisbezug import Preis, normiere
    from app.services.preisbezug_position import StammUmrechnung

    aid = _artikel(s, "WW-Z2", "KG-DT")
    _partie(s, aid, "Z-2", tkg=D(48))
    bb, sack = _abbild(s, "WW-Z2", 1, "BB500", charge="Z-2"), _abbild(s, "WW-Z2", 20, "SA25", charge="Z-2")
    assert bb["dt"] == sack["dt"] == "5"
    profil = StammUmrechnung(s["db"], s["t"], aid)
    preis_bb = normiere(Preis(D(150), "BB500"), "dt", profil).ergebnis.betrag  # 150 EUR je Big Bag
    preis_sack = normiere(Preis(D("7.50"), "SA25"), "dt", profil).ergebnis.betrag  # 7,50 EUR je Sack
    assert preis_bb == preis_sack == D(30)
    assert 1 * D(150) == 20 * D("7.50")  # gleicher Warenwert bei gleichem EUR/dt


def test_13_zwei_eh_garantie_unabhaengig_vom_partiegewicht(s):
    aid = _artikel(s, "HYVIDO-3", "EH-EH", 900_000, "keimfaehig")
    _partie(s, aid, "L", tkg=D(40), kf=D(96))
    _partie(s, aid, "S", tkg=D(50), kf=D(88))
    leicht, schwer = _abbild(s, "HYVIDO-3", 1, charge="L"), _abbild(s, "HYVIDO-3", 1, charge="S")
    assert _kg(leicht) != _kg(schwer)
    assert D(leicht["garantierte_keimfaehige_koerner"]) + D(schwer["garantierte_keimfaehige_koerner"]) == 1_800_000


def test_deklaration_nur_bei_bestand_in_eh_und_vollstaendig(s):
    from app.services.saatgut_position import deklaration_pruefen

    eh, kg = s["gruppen"]["EH-EH"], s["gruppen"]["KG-DT"]
    assert deklaration_pruefen(s["db"], s["t"], eh, 900_000, "Keimfaehig") == (900_000, "keimfaehig")
    assert deklaration_pruefen(s["db"], s["t"], kg, None, "") == (None, None)
    for gruppe, koerner, bezug, text in ((kg, 900_000, "keimfaehig", "Bestand in EH"),
                                         (eh, 900_000, None, "zusammen"),
                                         (eh, 900_000, "gezaehlt", "weder physisch")):
        with pytest.raises(HTTPException, match=text):
            deklaration_pruefen(s["db"], s["t"], gruppe, koerner, bezug)
    with pytest.raises(DBAPIError), s["db"].begin_nested():  # die Datenbank haelt die Paarung ebenfalls
        s["db"].execute(sa.text("UPDATE domain_inventory.articles SET saatgut_kornbezug = NULL WHERE id = :id"),
                        {"id": _artikel(s, "HALB", "EH-EH", 1, "physisch")})


from test_we_re_strecke import strecke  # noqa: E402,F401 - Fixture fuer Test 10


def test_positionen_der_belegmaske_zeigen_das_gewicht_ergaenzend(s):
    """Lieferschein in EH: die Positionen-Tabelle der Belegmaske fuehrt das Gewicht aus dem Abbild mit."""
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_belegadapter import lies_beleg
    from app.services.docflow_service import DocflowService

    aid = _artikel(s, "HYVIDO-L", "EH-EH", 900_000, "keimfaehig")
    _partie(s, aid, "P-42", tkg=D(42), kf=D(95))
    svc = DocflowService(s["db"], s["t"], "pruefer")
    kennung = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_delivery", "customer_id": s["kunde"],
        "items": [{"article_number": "HYVIDO-L", "quantity": 10, "unit": "EH", "charge": "P-42"},
                  {"article_number": "HYVIDO-L", "quantity": 1, "unit": "EH"}]}))
    positionen = lies_beleg(svc, kennung).positionen
    assert [(p.menge, p.einheit, p.gewicht_kg) for p in positionen] == [
        (D(10), "EH", D("397.89")), (D(1), "EH", None)]  # ohne Partie kein Gewicht - kein Raten
