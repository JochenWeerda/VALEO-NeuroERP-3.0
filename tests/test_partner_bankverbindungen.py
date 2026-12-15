"""Kanonische Partner-Bankverbindung (Z1, 07.12.2026): Vier-Augen-Freigabe, unveraenderliche IBAN, Sperre, Gueltigkeit,
Mandantentrennung - und der Zahlungslauf zahlt nur an freigegebene Verbindungen. Pruefstand, zurueckgerollt."""
from __future__ import annotations

import os
import uuid
from datetime import date

import pytest


@pytest.fixture()
def stamm():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t = f"pb-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            partner = f"{t}-bp-1"
            db.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                            "status, country, created_at, updated_at) VALUES (:p, :t, :p, 'Testlieferant', 'active', 'DE', "
                            "now(), now())"), {"p": partner, "t": t})
            lieferant = db.execute(text("INSERT INTO domain_einkauf.lieferanten (id, tenant_id, lieferantennummer, "
                                        "firmenname, partner_id) VALUES (gen_random_uuid(), :t, 'L-1', 'Testlieferant', "
                                        ":p) RETURNING id::text"), {"t": t, "p": partner}).scalar()
            db.commit()
            yield db, t, partner, lieferant
        finally:
            tx.rollback()


IBAN = "DE89370400440532013000"


def _neu(db, t, partner, **mehr):
    from app.finance import bankverbindungen as bv

    return bv.erfassen(db, t, bv.BankverbindungIn(partner_id=partner, iban=mehr.pop("iban", IBAN), **mehr), "erfasser")


def test_vier_augen_freigabe_macht_zahlbar(stamm):
    from app.core.exceptions import ConflictError, ValidationFailedError
    from app.finance import bankverbindungen as bv

    db, t, partner, lieferant = stamm
    with pytest.raises(ValidationFailedError, match="Mod-97"):
        _neu(db, t, partner, iban="DE89370400440532013001")
    verbindung = _neu(db, t, partner, iban="DE89 3704 0044 0532 0130 00")
    assert (verbindung.status, verbindung.iban) == ("entwurf", IBAN)
    assert not bv.zahlbar(db, t, partner, IBAN, date.today())
    with pytest.raises(ConflictError, match="Vier-Augen"):
        bv.freigeben(db, t, verbindung.id, "erfasser")
    assert bv.freigeben(db, t, verbindung.id, "zweite-person").status == "freigegeben"
    assert bv.zahlbar(db, t, bv.partner_des_kreditors(db, t, lieferant), IBAN, date.today())
    assert not bv.zahlbar(db, "fremder-mandant", partner, IBAN, date.today())


def test_iban_unveraenderlich_sperre_endgueltig_gueltigkeit(stamm):
    from sqlalchemy import text

    from app.core.exceptions import ConflictError
    from app.finance import bankverbindungen as bv

    db, t, partner, _ = stamm
    verbindung = bv.freigeben(db, t, _neu(db, t, partner).id, "zweite-person")
    db.commit()
    for sql in ("UPDATE domain_crm.partner_bankverbindungen SET iban = 'NL91ABNA0417164300' WHERE id = :id",
                "DELETE FROM domain_crm.partner_bankverbindungen WHERE id = :id"):
        with pytest.raises(Exception, match="unveraenderlich|nicht geloescht"):
            with db.begin_nested():
                db.execute(text(sql), {"id": verbindung.id})
    bv.sperren(db, t, verbindung.id, "Betrugsverdacht", "pruefer")
    assert not bv.zahlbar(db, t, partner, IBAN, date.today())
    with pytest.raises(ConflictError):
        bv.freigeben(db, t, verbindung.id, "dritte-person")
    abgelaufen = bv.freigeben(db, t, _neu(db, t, partner, iban="NL91ABNA0417164300",
                                          gueltig_von=date(2025, 1, 1)).id, "zweite-person")
    db.execute(text("UPDATE domain_crm.partner_bankverbindungen SET gueltig_bis = DATE '2025-12-31' WHERE id = :id"),
               {"id": abgelaufen.id})
    assert bv.zahlbar(db, t, partner, "NL91ABNA0417164300", date(2025, 6, 1))
    assert not bv.zahlbar(db, t, partner, "NL91ABNA0417164300", date(2026, 1, 1))


def test_zahlungslauf_nur_an_freigegebene_bankverbindung(stamm):
    from app.api.v1.endpoints.payment_runs import PaymentItem
    from app.core.exceptions import ValidationFailedError
    from app.finance import bankverbindungen as bv

    db, t, partner, lieferant = stamm
    posten = [PaymentItem(creditor_id=lieferant, creditor_name="Testlieferant", iban=IBAN, amount=500, purpose="ER-1")]
    with pytest.raises(ValidationFailedError, match="nicht als freigegebene"):
        bv.pruefe_zahlungsempfaenger(db, t, posten, date.today())
    verbindung = _neu(db, t, partner)
    with pytest.raises(ValidationFailedError):  # Entwurf zahlt nicht
        bv.pruefe_zahlungsempfaenger(db, t, posten, date.today())
    bv.freigeben(db, t, verbindung.id, "zweite-person")
    bv.pruefe_zahlungsempfaenger(db, t, posten, date.today())
    untergeschoben = [posten[0].model_copy(update={"iban": "NL91ABNA0417164300"})]
    with pytest.raises(ValidationFailedError, match="NL91ABNA0417164300"):
        bv.pruefe_zahlungsempfaenger(db, t, untergeschoben, date.today())
