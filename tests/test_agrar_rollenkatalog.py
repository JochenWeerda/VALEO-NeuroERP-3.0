from app.core.exceptions import ValidationFailedError
from app.finance.agrar_rollenkatalog import katalog_v1, pruefe_kontierung
import pytest
from test_berichtsengine import sitzung  # gemeinsame transaktionale Finanz-Testdaten


def _gruppen(db, tenant, *schluessel):
    """Kontenfindungsgruppen anlegen (Plan 15.12.2026, Paket 2.2): Regeln nennen nur angelegte Gruppen."""
    from app.services.funktionale_gruppen import KONTENFINDUNG, anlegen

    for s in schluessel:
        anlegen(db, tenant, KONTENFINDUNG, s)


def _artikel_in_gruppe(db, tenant, artikel_id, nummer, gruppe):
    from sqlalchemy import text

    from app.services.funktionale_gruppen import KONTENFINDUNG, zuordnen

    db.execute(text("INSERT INTO domain_inventory.articles(id, article_number, name, tenant_id) "
                    "VALUES (:id, :nr, 'Testartikel', :t)"), {"id": artikel_id, "nr": nummer, "t": tenant})
    zuordnen(db, tenant, artikel_id, KONTENFINDUNG, gruppe)


def test_katalog_v1_ist_neutral_und_reproduzierbar():
    katalog = katalog_v1()
    assert len({s["code"] for s in katalog["sparten"]}) == 9
    for sparte in katalog["sparten"]:
        for rolle in sparte["rollen"]:
            pruefe_kontierung(katalog["version"], sparte["code"], rolle)
    assert katalog["genossenschaft"]["fachpruefung_erforderlich"]
    katalog["sparten"].clear()
    assert len(katalog_v1()["sparten"]) == 9


@pytest.mark.parametrize("version,sparte,rolle", [
    (2, "getreide", "umsatz"), (1, "logistik", "bestand"),
    (1, "dienstleistungen", "wareneinsatz"), (1, "getreide", "ruecklagen"),
    (1, "unbekannt", "umsatz"),
])
def test_unzulaessige_kontierung(version, sparte, rolle):
    with pytest.raises(ValidationFailedError):
        pruefe_kontierung(version, sparte, rolle)

def test_regeln_sind_mandantengebunden_zeitlich_eindeutig_und_unveraenderlich(sitzung):
    from datetime import date
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    from app.core.exceptions import ConflictError
    from app.finance.agrar_kontierung import AgrarRegel, aufloesen, freigeben

    db, tenant, konten = sitzung
    am = date(2026, 1, 5)
    _gruppen(db, tenant, "Testgetreide")
    regel = AgrarRegel(artikelgruppe="Testgetreide", belegart="sales_invoice", sparte="getreide",
                       rolle="umsatz", konto_id=konten["8400"], gueltig_von=date(2026, 1, 1),
                       gueltig_bis=date(2026, 12, 31), freigabegrund="synthetische Freigabe")
    rid = freigeben(db, tenant, regel, "test")
    parameter = (regel.artikelgruppe, regel.belegart, regel.rolle)
    assert aufloesen(db, tenant, *parameter, am)["regel_id"] == rid
    with pytest.raises(ConflictError):
        freigeben(db, tenant, regel, "test")
    with pytest.raises(ValidationFailedError):
        aufloesen(db, tenant, *parameter, date(2027, 1, 1))
    with pytest.raises(ValidationFailedError):
        freigeben(db, "fremder-testmandant", regel, "test")
    with pytest.raises(DBAPIError, match="unveraenderlich"), db.begin_nested():
        db.execute(text("DELETE FROM domain_erp.kontierungsregeln_agrar WHERE id = :id"), {"id": rid})
    db.execute(text("SET LOCAL ROLE valeo_app"))
    db.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
    assert db.execute(text("SELECT id FROM domain_erp.kontierungsregeln_agrar WHERE id = :r"), {"r": rid}).scalar() == rid
    db.execute(text("SELECT set_config('app.tenant_id', 'fremder-testmandant', true)"))
    assert db.execute(text("SELECT id FROM domain_erp.kontierungsregeln_agrar WHERE id = :r"), {"r": rid}).scalar() is None

@pytest.mark.parametrize("belegart,rolle", [
    ("sales_invoice", "umsatz"), ("sales_credit_memo", "erloesschmaelerung"),
    ("purchase_invoice", "direkte_kosten"), ("purchase_credit_memo", "direkte_kosten")
])
def test_beleg_ueber_artikelgruppe_kontieren(sitzung, belegart, rolle):
    from datetime import date
    from uuid import uuid4
    from sqlalchemy import text
    from docflow_testbelege import lege_auftrag_an
    from app.finance.agrar_kontierung import AgrarRegel, belegzeilen, freigeben

    db, tenant, konten = sitzung
    am = date(2026, 3, 10)
    _gruppen(db, tenant, "Testgruppe")
    _artikel_in_gruppe(db, tenant, str(uuid4()), "SYN-A", "Testgruppe")
    beleg = lege_auftrag_an(db, tenant, None, "SYN-1", positionen=[{"artikel": "SYN-A", "menge": 2, "preis": 7}])
    db.execute(text("UPDATE domain_docflow.document_headers SET doc_type = :art WHERE tenant_id = :t AND id = :id"),
               {"t": tenant, "id": beleg, "art": belegart})
    assert belegzeilen(db, tenant, beleg, am, belegart) is None
    konto_id = konten["8400" if rolle == "umsatz" else "4120"]
    regel = AgrarRegel(artikelgruppe="Testgruppe", belegart=belegart, sparte="getreide", rolle=rolle,
                       konto_id=konto_id, gueltig_von=am, gueltig_bis=am, freigabegrund="Testfall")
    rid = freigeben(db, tenant, regel, "test")
    zeile, = belegzeilen(db, tenant, beleg, am, belegart)
    assert zeile["account_id"] == konto_id and zeile["agrar_regel_id"] == rid
    assert zeile["credit_amount" if belegart in ("sales_invoice", "purchase_credit_memo") else "debit_amount"] == 14
    with pytest.raises(ValidationFailedError):
        belegzeilen(db, tenant, beleg, date(2026, 3, 11), belegart)

def test_spartenbericht_liest_die_gebuchte_regel(sitzung):
    from datetime import date
    from decimal import Decimal
    from uuid import uuid4

    from sqlalchemy import text
    from app.finance.agrar_kontierung import AgrarRegel, freigeben
    from app.finance.berichtsengine import BWA_AGRAR_ENTWURF, berechne, schema_anlegen

    db, tenant, konten = sitzung
    am = date(2026, 3, 10)
    schema = schema_anlegen(db, tenant, BWA_AGRAR_ENTWURF, date(2026, 1, 1))
    _gruppen(db, tenant, "getreide", "futtermittel")
    for sparte, betrag in (("getreide", 70), ("futtermittel", 30)):
        regel = AgrarRegel(artikelgruppe=sparte, belegart="sales_invoice", rolle="umsatz", sparte=sparte,
                           konto_id=konten["8400"], gueltig_von=am, gueltig_bis=am, freigabegrund="Prüffall")
        rid = freigeben(db, tenant, regel, "test")
        journal_id = str(uuid4())
        db.execute(text("""
            INSERT INTO domain_erp.journal_entries
                (id, tenant_id, entry_number, entry_date, posting_date, description, status, period)
            VALUES (:id, :t, :nr, :am, :am, 'synthetisch', 'posted', '2026-03')
        """), {"id": journal_id, "t": tenant, "nr": sparte, "am": am})
        for i, (konto, regel_id, soll, haben) in enumerate((
            (konten["1200"], None, betrag, 0), (konten["8400"], rid, 0, betrag)
        ), 1):
            db.execute(text("""
                INSERT INTO domain_erp.journal_entry_lines
                    (id, journal_entry_id, tenant_id, account_id, agrar_regel_id, line_number, debit_amount, credit_amount)
                VALUES (:id, :je, :t, :k, :r, :i, :s, :h)
            """), {"id": str(uuid4()), "je": journal_id, "t": tenant, "k": konto, "r": regel_id,
                   "i": i, "s": soll, "h": haben})
    for sparte, erwartet in ((None, 100), ("getreide", 70), ("futtermittel", 30), ("logistik", 0)):
        bericht = berechne(db, tenant, schema, "2026-03", "2026-03", sparte)
        umsatz = next(z for z in bericht["zeilen"] if z["zeile"] == "U")
        assert Decimal(umsatz["wert"]) == erwartet and bericht["sparte"] == sparte

    from sqlalchemy.exc import DBAPIError
    with pytest.raises(DBAPIError, match="unveraenderlich"), db.begin_nested():
        db.execute(text("UPDATE domain_erp.journal_entry_lines SET agrar_regel_id = NULL "
                        "WHERE tenant_id = :t AND agrar_regel_id IS NOT NULL"), {"t": tenant})

def test_lagerabgang_erfordert_bestand_und_wareneinsatz_der_gleichen_sparte(sitzung):
    from datetime import date
    from uuid import uuid4

    from app.finance.agrar_kontierung import AgrarRegel, freigeben, lagerabgang

    db, tenant, konten = sitzung
    am = date(2026, 3, 10)
    artikel = str(uuid4())
    _gruppen(db, tenant, "Testgruppe")
    _artikel_in_gruppe(db, tenant, artikel, "SYN-WA", "Testgruppe")
    assert lagerabgang(db, tenant, artikel, am) is None
    bestand = AgrarRegel(artikelgruppe="Testgruppe", belegart="lagerabgang", rolle="bestand", sparte="getreide",
                         konto_id=konten["1200"], gueltig_von=am, gueltig_bis=am, freigabegrund="Testfall")
    bestand_id = freigeben(db, tenant, bestand, "test")
    with pytest.raises(ValidationFailedError):
        lagerabgang(db, tenant, artikel, am)
    aufwand = bestand.model_copy(update={"rolle": "wareneinsatz", "konto_id": konten["3400"]})
    aufwand_id = freigeben(db, tenant, aufwand, "test")
    soll, haben = lagerabgang(db, tenant, artikel, am)
    assert (soll["regel_id"], haben["regel_id"]) == (aufwand_id, bestand_id)


def test_api_ordnet_freigabe_dem_bearbeiter_zu(sitzung):
    from datetime import date
    from fastapi import HTTPException
    from sqlalchemy import text
    from app.api.v1.endpoints import kontenplan_vorlagen as api
    from app.finance.agrar_kontierung import AgrarRegel

    db, tenant, konten = sitzung
    am = date(2026, 3, 10)
    assert api.agrar_rollenkatalog()["version"] == 1
    _gruppen(db, tenant, "Testgruppe")
    regel = AgrarRegel(artikelgruppe="Testgruppe", belegart="sales_invoice", rolle="umsatz", sparte="getreide",
                       konto_id=konten["8400"], gueltig_von=am, gueltig_bis=am, freigabegrund="Testfall")
    with pytest.raises(HTTPException) as fehler:
        api.agrar_freigabe(regel, {}, tenant, db)
    assert fehler.value.status_code == 403
    rid = api.agrar_freigabe(regel, {"sub": "synthetisch"}, tenant, db)["id"]
    assert api.agrar_belegkonto("Testgruppe", "sales_invoice", "umsatz", am, tenant, db)["regel_id"] == rid
    assert db.execute(text("SELECT freigegeben_von FROM domain_erp.kontierungsregeln_agrar "
                           "WHERE tenant_id = :t AND id = :i"), {"t": tenant, "i": rid}).scalar_one() == "synthetisch"
