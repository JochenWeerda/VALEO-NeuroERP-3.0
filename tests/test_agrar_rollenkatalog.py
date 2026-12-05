from app.core.exceptions import ValidationFailedError
from app.finance.agrar_rollenkatalog import katalog_v1, pruefe_kontierung
import pytest
from test_berichtsengine import sitzung  # gemeinsame transaktionale Finanz-Testdaten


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
        db.execute(text("DELETE FROM domain_erp.agrar_kontierungsregeln WHERE id = :id"), {"id": rid})
    db.execute(text("SET LOCAL ROLE valeo_app"))
    db.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
    assert db.execute(text("SELECT id FROM domain_erp.agrar_kontierungsregeln WHERE id = :r"), {"r": rid}).scalar() == rid
    db.execute(text("SELECT set_config('app.tenant_id', 'fremder-testmandant', true)"))
    assert db.execute(text("SELECT id FROM domain_erp.agrar_kontierungsregeln WHERE id = :r"), {"r": rid}).scalar() is None

@pytest.mark.parametrize("belegart,rolle", [("sales_invoice", "umsatz"), ("purchase_invoice", "direkte_kosten")])
def test_beleg_ueber_artikelgruppe_kontieren(sitzung, belegart, rolle):
    from datetime import date
    from uuid import uuid4
    from sqlalchemy import text
    from docflow_testbelege import lege_auftrag_an
    from app.finance.agrar_kontierung import AgrarRegel, belegzeilen, freigeben

    db, tenant, konten = sitzung
    am = date(2026, 3, 10)
    db.execute(text("INSERT INTO domain_inventory.articles(id, article_number, name, warengruppe, tenant_id) "
                    "VALUES (:id, 'SYN-A', 'Testartikel', 'Testgruppe', :t)"), {"id": str(uuid4()), "t": tenant})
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
    assert zeile["credit_amount" if rolle == "umsatz" else "debit_amount"] == 14
    with pytest.raises(ValidationFailedError):
        belegzeilen(db, tenant, beleg, date(2026, 3, 11), belegart)
