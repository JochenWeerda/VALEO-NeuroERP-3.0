"""Gutschrift, Inventur, Bestandskorrektur: kein „gebucht“ ohne Buchung.

Bis zum 12.10.2026:
- Die Gutschrift schrieb den Buchungskopf fest und danach Zeilen mit Kontonummern statt Konto-IDs;
  sie scheiterten am Fremdschluessel, der Fehler wurde verschluckt. Waeren die Zeilen durchgegangen,
  haette die OP-Minderung jeden offenen Posten des Kunden um den vollen Betrag gekuerzt.
- Inventur und Bestandskorrektur protokollierten einen Fehler der Hauptbuchbuchung und meldeten
  Erfolg, obwohl die abgebrochene Transaktion auch die Bestandsaenderung verwarf.

Geprueft gegen die echte Datenbank.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.v1.endpoints import inventory_counts, inventory_operations
from app.core.database import SessionLocal
from app.core.exceptions import register_domain_exception_handlers
from testgrenze import ersetze_mandant, ersetze_nutzer

AUFRAEUMEN = (
    "DELETE FROM domain_erp.journal_entry_lines WHERE journal_entry_id IN "
    "(SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t)",
    "DELETE FROM domain_erp.journal_entries WHERE tenant_id = :t",
    "DELETE FROM domain_erp.offene_posten WHERE tenant_id = :t",
    "DELETE FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t",
    "DELETE FROM domain_inventory.inventory_count_lines WHERE tenant_id = :t",
    "DELETE FROM domain_inventory.inventory_counts WHERE tenant_id = :t",
    "DELETE FROM domain_erp.chart_of_accounts WHERE tenant_id = :t",
    "DELETE FROM domain_inventory.articles WHERE tenant_id = :t",
    "DELETE FROM domain_inventory.warehouses WHERE tenant_id = :t",
    "DELETE FROM domain_shared.users WHERE id = :nutzer",
    "DELETE FROM domain_shared.tenants WHERE id = :t",
)


@pytest.fixture
def haus(monkeypatch):
    lauf = uuid.uuid4().hex[:6]
    mandant = f"bs-{lauf}"
    with SessionLocal() as db:
        db.execute(text(
            "INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"), {"id": mandant})
        db.execute(text(
            "INSERT INTO domain_inventory.articles (id, article_number, name, tenant_id, unit) "
            "VALUES (:id, :nr, 'Testware', :t, 'kg')"), {"id": f"bs-{lauf}-art", "nr": f"BS-{lauf}", "t": mandant})
        db.execute(text(
            "INSERT INTO domain_inventory.warehouses (id, warehouse_code, name, tenant_id) "
            "VALUES (:id, :nr, 'Testlager', :t)"), {"id": f"bs-{lauf}-lag", "nr": f"BS-{lauf}", "t": mandant})
        db.commit()

    # Die Kundensperre ist hier nicht Gegenstand.
    app = FastAPI()
    register_domain_exception_handlers(app)
    app.include_router(inventory_operations.router, prefix="/lager")
    app.include_router(inventory_counts.router, prefix="/inventur")
    ersetze_mandant(app, mandant)
    ersetze_nutzer(app, "admin")
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            yield {"lauf": lauf, "mandant": mandant, "client": client}
    finally:
        with SessionLocal() as db:
            for sql in AUFRAEUMEN:
                db.execute(text(sql), {"t": mandant, "nutzer": f"bs-{lauf}-nutzer"} if ":nutzer" in sql else {"t": mandant})
            db.commit()


def _zahl(sql: str, **werte) -> int:
    with SessionLocal() as db:
        return db.execute(text(sql), werte).scalar()


# Die Gutschrift prueft ``tests/test_gutschrift_umsatzsteuer.py``.


# --- Bestandskorrektur und Inventur ------------------------------------------------------------

def _meldungen(monkeypatch) -> list[tuple[str, str]]:
    gemeldet: list[tuple[str, str]] = []
    monkeypatch.setattr(inventory_operations, "melde_fehlende_bewertung", lambda vorgang, beleg: gemeldet.append((vorgang, beleg)))
    return gemeldet


def _journalzeilen(mandant: str) -> int:
    return _zahl("SELECT count(*) FROM domain_erp.journal_entry_lines l JOIN domain_erp.journal_entries e "
                 "ON e.id = l.journal_entry_id WHERE e.tenant_id = :t", t=mandant)


def test_bestandskorrektur_bucht_keine_menge_als_betrag(haus, monkeypatch):
    """Bis 19.11.2026 ging die Menge (t) als Eurobetrag ins Journal. Ohne Bewertung: Bestand ja, Buchung nein."""
    gemeldet = _meldungen(monkeypatch)
    weg = next(r.path for r in inventory_operations.router.routes
               if getattr(r, "name", "") == "create_bestandskorrektur")
    antwort = haus["client"].post("/lager" + weg, json={
        "article_id": f"bs-{haus['lauf']}-art", "warehouse_id": f"bs-{haus['lauf']}-lag",
        "menge": 1.0, "grund": "messdifferenz"})
    assert antwort.status_code == 201, antwort.text
    assert antwort.json()["journal_entry_id"] is None
    assert _zahl("SELECT count(*) FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t",
                 t=haus["mandant"]) == 1
    assert _journalzeilen(haus["mandant"]) == 0
    assert [vorgang for vorgang, _ in gemeldet] == ["inventory_operations_gl"]


@pytest.fixture
def inventur(haus):
    lauf, mandant = haus["lauf"], haus["mandant"]
    with SessionLocal() as db:
        db.execute(text(
            "INSERT INTO domain_shared.users (id, keycloak_id, username, email, tenant_id) "
            "VALUES (:id, :id, :id, :mail, :t)"),
            {"id": f"bs-{lauf}-nutzer", "mail": f"bs-{lauf}@example.invalid", "t": mandant})
        db.execute(text(
            "INSERT INTO domain_inventory.inventory_counts (id, warehouse_id, counted_by, tenant_id, status) "
            "VALUES (:id, :lag, :nutzer, :t, 'draft')"),
            {"id": f"bs-{lauf}-inv", "lag": f"bs-{lauf}-lag", "nutzer": f"bs-{lauf}-nutzer", "t": mandant})
        db.execute(text(
            "INSERT INTO domain_inventory.inventory_count_lines "
            "(id, inventory_count_id, article_id, expected_qty, counted_qty, warehouse_id, tenant_id) "
            "VALUES (:id, :inv, :art, 10, 12, :lag, :t)"),
            {"id": f"bs-{lauf}-zeile", "inv": f"bs-{lauf}-inv", "art": f"bs-{lauf}-art",
             "lag": f"bs-{lauf}-lag", "t": mandant})
        db.commit()
    return {**haus, "id": f"bs-{lauf}-inv"}


def test_inventur_wird_verbucht_ohne_menge_als_betrag(inventur, monkeypatch):
    gemeldet = _meldungen(monkeypatch)
    antwort = inventur["client"].post(f"/inventur/{inventur['id']}/post")
    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["journal_entry_id"] is None
    assert _zahl("SELECT count(*) FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t",
                 t=inventur["mandant"]) == 1
    assert _zahl("SELECT count(*) FROM domain_inventory.inventory_stock_movements "
                 "WHERE tenant_id = :t AND unit = 'kg' AND quantity = 2", t=inventur["mandant"]) == 1
    assert _journalzeilen(inventur["mandant"]) == 0
    assert _zahl("SELECT count(*) FROM domain_inventory.inventory_counts WHERE id = :id AND status = 'posted'",
                 id=inventur["id"]) == 1
    assert [vorgang for vorgang, _ in gemeldet] == ["inventory_counts_gl"]


def test_inventur_ohne_lagereinheit_bleibt_ungebucht(inventur):
    with SessionLocal() as db:
        db.execute(text("UPDATE domain_inventory.articles SET unit = ' ' WHERE tenant_id = :t"),
                   {"t": inventur["mandant"]})
        db.commit()
    antwort = inventur["client"].post(f"/inventur/{inventur['id']}/post")
    assert antwort.status_code == 422
    assert "Lagereinheit" in antwort.json()["detail"]
    assert _zahl("SELECT count(*) FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t",
                 t=inventur["mandant"]) == 0
    assert _journalzeilen(inventur["mandant"]) == 0
    assert _zahl("SELECT count(*) FROM domain_inventory.inventory_counts WHERE id = :id AND status = 'draft'",
                 id=inventur["id"]) == 1


# --- Inventur: Mandant aus der Anmeldung -------------------------------------------------------

def test_fremde_inventur_gibt_es_nicht(inventur):
    """Vorher: Mandant aus ``?tenant_id=``; lesen, loeschen und verbuchen filterten gar nicht."""
    from app.core.tenant import get_tenant_id

    client = inventur["client"]
    client.app.dependency_overrides[get_tenant_id] = lambda: "bs-anderes-haus"
    weg = f"/inventur/{inventur['id']}"
    assert client.get(weg).status_code == 404
    assert client.get(weg + "/lines").status_code == 404
    assert client.post(weg + "/post").status_code == 404
    assert client.delete(weg).status_code == 404
    zeile = f"/inventur/lines/bs-{inventur['lauf']}-zeile"
    assert client.patch(zeile, json={"counted_qty": 99}).status_code == 404
    assert client.delete(zeile).status_code == 404
    assert _zahl("SELECT count(*) FROM domain_inventory.inventory_count_lines WHERE id = :id AND counted_qty = 12",
                 id=f"bs-{inventur['lauf']}-zeile") == 1
    assert client.get("/inventur/", params={"tenant_id": inventur["mandant"]}).json()["total"] == 0
    assert _zahl("SELECT count(*) FROM domain_inventory.inventory_counts WHERE id = :id AND status = 'draft'",
                 id=inventur["id"]) == 1


def test_inventurpositionen_zeigen_einheit_des_artikels(inventur):
    client = inventur["client"]
    count = inventur["id"]
    article = f"bs-{inventur['lauf']}-extra"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_inventory.articles (id, article_number, name, tenant_id, unit) "
                        "VALUES (:id, :id, 'Zusatzartikel', :t, 't')"),
                   {"id": article, "t": inventur["mandant"]})
        db.commit()

    created = client.post("/inventur/lines", params={"count_id": count}, json={
        "article_id": article, "warehouse_id": f"bs-{inventur['lauf']}-lag",
        "expected_qty": 3, "counted_qty": 4,
    })
    assert created.status_code == 201, created.text
    assert created.json()["unit"] == "t"
    changed = client.patch(f"/inventur/lines/{created.json()['id']}", json={"counted_qty": 5})
    assert changed.status_code == 200, changed.text
    assert changed.json()["unit"] == "t"
    assert changed.json()["difference"] == 2
    listed = client.get(f"/inventur/{count}/lines")
    assert listed.status_code == 200, listed.text
    assert {row["article_id"]: row["unit"] for row in listed.json()} == {
        f"bs-{inventur['lauf']}-art": "kg", article: "t",
    }
