"""Z2d-2 unter echter Konkurrenz (Review PR #321, 08.12.2026): zwei unabhaengige, committende PostgreSQL-Verbindungen.

Zwei Eingangsrechnungen auf dieselbe bestaetigte Streckenlieferung werden **gleichzeitig** gebucht: genau eine
verrechnet WE/RE, die andere wartet auf die Zeilensperre der WE/RE-Position und scheitert danach als moegliche
Doppelrechnung. Dazu der eindeutige Verrechnungsindex unter gleichzeitigen Einfuegungen. Die Daten werden committet
(sonst gibt es keine Konkurrenz) und am Ende vollstaendig fuer den Testmandanten entfernt.

Ersetzt sind nur die Freigabepruefung und die Kontenfindung (feste synthetische Konten) - geprueft wird die
WE/RE-Schicht unter Konkurrenz; Freigabe und Kontierung prueft tests/test_we_re_strecke.py echt. Freigegebene
Kontierungsregeln sind unveraenderlich und liessen sich nach einem committenden Test nicht mehr entfernen.
"""
from __future__ import annotations

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

import pytest

D = Decimal


def _url() -> str:
    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    return url


def _aufraeumen(engine, t: str) -> None:
    """Entfernt alle Zeilen des Testmandanten - Tabellen mit tenant_id, in Abhaengigkeitsreihenfolge per Wiederholung."""
    from sqlalchemy import text

    with engine.connect() as c:
        tabellen = [f'"{s}"."{n}"' for s, n in c.execute(text(
            "SELECT table_schema, table_name FROM information_schema.columns WHERE column_name = 'tenant_id' "
            "AND table_schema NOT IN ('pg_catalog', 'information_schema') "
            "AND table_name IN (SELECT table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE')"))]
    offen = list(tabellen)
    for _ in range(6):
        rest = []
        for tabelle in offen:
            with engine.begin() as c:
                c.execute(text("SELECT set_config('valeo.docflow_wartung', 'loeschen', true)"))
                try:
                    with c.begin_nested():
                        c.execute(text(f"DELETE FROM {tabelle} WHERE tenant_id = :t"), {"t": t})  # nosec B608 - Tabellen aus dem Katalog
                except Exception:  # noqa: BLE001 - Fremdschluessel: in der naechsten Runde erneut
                    rest.append(tabelle)
        offen = rest
        if not offen:
            break
    with engine.begin() as c:
        c.execute(text("DELETE FROM domain_shared.tenants WHERE id = :t"), {"t": t})


@pytest.fixture()
def committet(monkeypatch):
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.finance.steuerschluessel import richte_skr03_ein
    from app.finance import we_re
    from app.services import docflow_service

    engine = create_engine(_url(), pool_size=4)
    t = f"wrp-{uuid.uuid4().hex[:8]}"
    monkeypatch.setattr(docflow_service.DocflowService, "_freigabe_vor_buchung", lambda *a, **k: None)
    monkeypatch.setattr(we_re, "_konten", lambda *a, **k: ("9300", "9310"))
    try:
        with Session(engine) as db:
            db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            richte_skr03_ein(db, t)
            konten = {}
            for nr, art in (("9300", "expense"), ("9310", "liability")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, "
                                "account_name, account_type, category, is_active, posting_blocked) VALUES (:id, :t, "
                                ":nr, :nr, :a, 'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, "
                            "warengruppe, lagerorte, is_active) VALUES (:id, :t, 'DUENGER-1', 'KAS', 't', 'KAS', '[]', "
                            "true)"), {"id": f"{t}-a", "t": t})
            lieferant = str(uuid.uuid4())
            db.execute(text("INSERT INTO domain_einkauf.lieferanten (id, tenant_id, lieferantennummer, firmenname) "
                            "VALUES (:id, :t, 'L-1', 'Testlieferant')"), {"id": lieferant, "t": t})
            db.commit()
        yield engine, t, lieferant
    finally:
        _aufraeumen(engine, t)
        engine.dispose()


def _zwei_rechnungen_auf_eine_lieferung(engine, t, lieferant) -> tuple[str, str]:
    from datetime import date

    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    with Session(engine) as db:
        svc = DocflowService(db, t, "einkauf")
        bestellung = svc.create_document(DocflowCreateRequest.model_validate({
            "doc_type": "purchase_order", "doc_number": f"PO-{uuid.uuid4().hex[:6]}", "supplier_id": lieferant,
            "document_date": "2026-11-20T10:00:00", "bestellfall__bestellfall": "direktlieferung",
            "items": [{"article_number": "DUENGER-1", "quantity": 25, "unit": "t", "unit_price": 320,
                       "tax_code": "9"}]}))
        svc.release(bestellung, f"r-{uuid.uuid4().hex}", None, "einkauf")
        eingang = str(svc.convert(bestellung, DocflowConvertRequest(
            target_doc_type="goods_receipt", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
        svc.strecke_bestaetigen(eingang, date(2026, 11, 25), f"s-{uuid.uuid4().hex}", None, "disposition")
        erste = str(svc.convert(eingang, DocflowConvertRequest(
            target_doc_type="purchase_invoice", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
        # Zweite Rechnung mit demselben Lieferbezug (z. B. doppelt importiert) - Docflow selbst liesse sie per
        # Umwandlung nicht zu; hier zaehlt, dass die WE/RE-Schicht unter Konkurrenz haelt.
        zweite = str(uuid.uuid4())
        db.execute(text("""
            INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, status, source_system,
                supplier_id, currency, total_net, total_tax, total_gross, document_date, version, created_by,
                updated_by, created_at, updated_at, bausteine)
            SELECT :neu, tenant_id, doc_type, doc_number || '-B', status, 'test.parallel', supplier_id, currency,
                   total_net, total_tax, total_gross, document_date, 1, created_by, updated_by, now(), now(), bausteine
            FROM domain_docflow.document_headers WHERE id = :alt
        """), {"neu": zweite, "alt": erste})
        db.execute(text("""
            INSERT INTO domain_docflow.document_items (id, tenant_id, header_id, line_number, source_line_id,
                article_number, quantity, unit, unit_price, tax_code, tax_rate, line_total_net, line_total_tax,
                line_total_gross, created_at, updated_at)
            SELECT gen_random_uuid()::text, tenant_id, :neu, line_number, source_line_id, article_number, quantity,
                   unit, unit_price, tax_code, tax_rate, line_total_net, line_total_tax, line_total_gross, now(), now()
            FROM domain_docflow.document_items WHERE header_id = :alt
        """), {"neu": zweite, "alt": erste})
        db.commit()
    return erste, zweite


def test_zwei_gleichzeitige_rechnungen_verrechnen_die_lieferung_nur_einmal(committet):
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.core.exceptions import ConflictError
    from app.services.docflow_service import DocflowService

    engine, t, lieferant = committet
    rechnungen = _zwei_rechnungen_auf_eine_lieferung(engine, t, lieferant)
    start = Barrier(2)

    def buchen(rechnung: str) -> str:
        with Session(engine) as db:
            db.execute(text("SET lock_timeout = '30s'"))
            start.wait()
            try:
                DocflowService(db, t, "einkauf").post_document(
                    rechnung, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}", posted_by="einkauf"))
                return "gebucht"
            except ConflictError as abgelehnt:
                db.rollback()
                return f"abgelehnt: {abgelehnt}"

    with ThreadPoolExecutor(max_workers=2) as pool:
        ergebnisse = sorted(pool.map(buchen, rechnungen))
    assert ergebnisse[0] == "abgelehnt: " + ergebnisse[0].split(": ", 1)[1]
    assert ergebnisse[1] == "gebucht" and "bereits vollstaendig berechnet" in ergebnisse[0]
    with engine.connect() as c:
        verrechnet = c.execute(text("SELECT count(*), sum(betrag) FROM domain_erp.we_re_verrechnungen "
                                    "WHERE tenant_id = :t AND NOT aufgehoben"), {"t": t}).one()
        assert verrechnet == (1, D("8000.00"))
        assert c.execute(text("SELECT status, verrechnet FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                         {"t": t}).one() == ("verrechnet", D("8000.00"))
        assert c.execute(text("SELECT count(*) FROM domain_erp.journal_entries WHERE tenant_id = :t "
                              "AND source = 'purchase_invoice'"), {"t": t}).scalar() == 1


def test_eindeutiger_verrechnungsindex_unter_gleichzeitigen_einfuegungen(committet):
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    engine, t, lieferant = committet
    erste, _ = _zwei_rechnungen_auf_eine_lieferung(engine, t, lieferant)
    with engine.connect() as c:
        position = c.execute(text("SELECT id FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                             {"t": t}).scalar()
        rechnungsposition = c.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"),
                                      {"h": erste}).scalar()
    start = Barrier(2)

    def einfuegen(_nr: int) -> str:
        with engine.connect() as c:
            tx = c.begin()
            c.execute(text("SET LOCAL lock_timeout = '30s'"))
            start.wait()
            try:
                c.execute(text("""
                    INSERT INTO domain_erp.we_re_verrechnungen (tenant_id, position_id, rechnung_id,
                        rechnung_position_id, rechnung_nr, menge, betrag, journal_entry_id)
                    VALUES (:t, :p, :r, :rp, 'X', 1, 1, 'j')
                """), {"t": t, "p": position, "r": erste, "rp": rechnungsposition})
                tx.commit()
                return "eingefuegt"
            except IntegrityError:
                tx.rollback()
                return "abgewiesen"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(einfuegen, (1, 2))) == ["abgewiesen", "eingefuegt"]
