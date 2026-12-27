"""FEED-CHAIN-001 — Produktion→Charge-Durchstich (Mischfutter).

Reine Logik (Verbrauchs-Snapshot, Bestandsprüfung) + Integration gegen echte DB:
Freigabe persistiert Snapshot und zieht Bestand ab; Storno restauriert exakt den
Snapshot (auch nach Rezeptänderung); ``fertig`` erzeugt die Fertigwaren-Charge in
``domain_ops.ops_chargen`` fail-closed; Trace löst die Kette auf.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from feed_identity_fixture import keys, probe, feed_context

from app.services.feed_production_chain_service import (
    compute_verbrauch,
    fehlende_komponenten,
)

TENANT_ID = "00000000-0000-0000-0000-000000000001"
HEADERS = {}


def _komp(name: str, anteil: float, ef_id: str | None, sortierung: int = 0):
    return SimpleNamespace(
        komponente_name=name, anteil=anteil, einzelfutter_id=ef_id, sortierung=sortierung
    )


class TestVerbrauchLogik:
    def test_compute_verbrauch_mengen_und_reihenfolge(self):
        snapshot = compute_verbrauch(
            10,
            [_komp("Mineral", 0.1, "ef-3", sortierung=2), _komp("Weizen", 0.6, "ef-1", sortierung=0), _komp("Soja", 0.3, "ef-2", sortierung=1)],
        )
        assert [r["name"] for r in snapshot] == ["Weizen", "Soja", "Mineral"]
        assert snapshot[0]["menge_t"] == pytest.approx(6.0)
        assert snapshot[1]["menge_t"] == pytest.approx(3.0)
        assert snapshot[2]["menge_t"] == pytest.approx(1.0)

    def test_fehlende_komponenten_fail_closed(self):
        snapshot = compute_verbrauch(10, [_komp("Weizen", 0.6, "ef-1"), _komp("Soja", 0.3, "ef-2")])
        fehlend = fehlende_komponenten(snapshot, {"ef-1": Decimal("5"), "ef-2": Decimal("99")})
        assert len(fehlend) == 1
        assert "Weizen" in fehlend[0]

    def test_fehlende_komponenten_ohne_ef_referenz_ignoriert(self):
        snapshot = compute_verbrauch(10, [_komp("Frei", 1.0, None)])
        assert fehlende_komponenten(snapshot, {}) == []


# ---------------------------------------------------------------------------
# Integration (echte DB + API)
# ---------------------------------------------------------------------------

pytestmark_integration = [pytest.mark.integration, pytest.mark.needs_live_db]


@pytest.fixture
def feed_seed(feed_context, monkeypatch):
    """Own feed/recipe data; the context's outer rollback owns cleanup."""
    monkeypatch.setitem(globals(), 'TENANT_ID', feed_context.tenant)
    monkeypatch.setitem(globals(), 'HEADERS', feed_context.headers)
    from feed_identity_fixture import scoped_session as SessionLocal

    suffix = uuid.uuid4().hex[:8]
    db = SessionLocal()
    ids = {
        "ef1": f"IT-EF1-{suffix}",
        "ef2": f"IT-EF2-{suffix}",
        "rezept": f"IT-REZ-{suffix}",
        "k1": f"IT-RK1-{suffix}",
        "k2": f"IT-RK2-{suffix}",
    }
    try:
        db.execute(
            text(
                "INSERT INTO domain_shared.futtermittel_einzelfutter "
                "(id, tenant_id, artikel_nummer, name, art, verfuegbar_t, gvo_status, aktiv) VALUES "
                "(:ef1, :t, :an1, 'IT Weizen', 'Energiefutter', 100, 'gvo-frei', true), "
                "(:ef2, :t, :an2, 'IT Sojaschrot', 'Eiweißfutter', 100, 'gvo-frei-zertifiziert', true)"
            ),
            {"ef1": ids["ef1"], "ef2": ids["ef2"], "t": TENANT_ID,
             "an1": f"EF1-{suffix}", "an2": f"EF2-{suffix}"},
        )
        db.execute(
            text(
                "INSERT INTO domain_shared.futtermittel_rezepte "
                "(id, tenant_id, rezept_code, name, tierart, aktiv) VALUES "
                "(:r, :t, :code, 'IT Milchleistungsfutter', 'Rind', true)"
            ),
            {"r": ids["rezept"], "t": TENANT_ID, "code": f"REZ-{suffix}"},
        )
        db.execute(
            text(
                "INSERT INTO domain_shared.futtermittel_rezept_komponenten "
                "(id, tenant_id, rezept_id, komponente_name, anteil, einzelfutter_id, sortierung) VALUES "
                "(:k1, :t, :r, 'IT Weizen', 0.6, :ef1, 0), "
                "(:k2, :t, :r, 'IT Sojaschrot', 0.4, :ef2, 1)"
            ),
            {"t": TENANT_ID, "k1": ids["k1"], "k2": ids["k2"],
             "r": ids["rezept"], "ef1": ids["ef1"], "ef2": ids["ef2"]},
        )
        # PM-04: die Freigabe verlangt ein aktives Lager fuer die Komponentenbuchung
        if not db.execute(text("SELECT 1 FROM domain_inventory.warehouses WHERE tenant_id = :t "
                               "AND COALESCE(is_active, true)"), {"t": TENANT_ID}).first():
            db.execute(text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name, is_active, "
                            "created_at) VALUES (:id, :t, :code, 'IT Mischanlage', true, now())"),
                       {"id": f"IT-WH-{suffix}", "t": TENANT_ID, "code": f"WH-{suffix}"})
        db.commit()
        yield ids
    finally:
        db.close()


def _bestand(ef_id: str) -> float:
    from feed_identity_fixture import scoped_session as SessionLocal

    db = SessionLocal()
    try:
        v = db.execute(
            text("SELECT verfuegbar_t FROM domain_shared.futtermittel_einzelfutter WHERE id = :i"),
            {"i": ef_id},
        ).scalar()
        return float(v or 0)
    finally:
        db.close()


@pytest.mark.integration
@pytest.mark.needs_live_db
class TestFeedProductionChainIntegration:
    @pytest.fixture(autouse=True)
    def _client(self, feed_context):
        from main import app

        self.client = TestClient(app, raise_server_exceptions=False, base_url="http://localhost")
        yield
        self.client.close()

    def _create_auftrag(self, rezept_id: str, menge_t: float = 10.0):
        r = self.client.post(
            "/api/v1/produktion/mischfutter/auftrag",
            json={"rezept_id": rezept_id, "menge_t": menge_t},
            headers=HEADERS,
        )
        assert r.status_code == 201, r.text
        return r.json()

    def _patch_status(self, auftrag_id: str, status: str, expected: int = 200):
        r = self.client.patch(
            f"/api/v1/produktion/mischfutter/auftrag/{auftrag_id}/status",
            json={"status": status, "freigegeben_von": "it-test"},
            headers=HEADERS,
        )
        assert r.status_code == expected, r.text
        return r.json()

    def test_freigabe_snapshot_fertig_charge_und_trace(self, feed_seed):
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)

        freigegeben = self._patch_status(auftrag["id"], "freigegeben")
        assert freigegeben["bestands_abzug_erfolgt"] is True
        snapshot = freigegeben["verbrauch"]
        assert snapshot and len(snapshot) == 2
        assert snapshot[0]["menge_t"] == pytest.approx(6.0)
        assert snapshot[1]["menge_t"] == pytest.approx(4.0)
        assert _bestand(feed_seed["ef1"]) == pytest.approx(94.0)
        assert _bestand(feed_seed["ef2"]) == pytest.approx(96.0)

        self._patch_status(auftrag["id"], "in_produktion")
        fertig = self._patch_status(auftrag["id"], "fertig")
        assert fertig["status"] == "fertig"
        assert fertig["charge_id"], "fertig muss die Fertigwaren-Charge anlegen"

        charge = self.client.get(f"/api/v1/chargen/{fertig['charge_id']}", headers=HEADERS)
        assert charge.status_code == 200, charge.text
        body = charge.json()
        assert body["chargenId"] == auftrag["chargen_id"]
        assert len(body["rohstoffe"]) == 2
        assert body["rohstoffe"][0]["gvo_status"] == "gvo-frei"
        assert body["produktionsprozess"]["produktionsauftrag_id"] == auftrag["id"]

        trace = self.client.get(
            f"/api/v1/produktion/mischfutter/auftraege/{auftrag['chargen_id']}/trace",
            headers=HEADERS,
        )
        assert trace.status_code == 200, trace.text
        t = trace.json()
        assert t["kette_geschlossen"] is True
        assert t["charge"]["id"] == fertig["charge_id"]
        assert len(t["komponenten"]) == 2

        # Idempotenz: erneutes fertig ist kein gültiger Übergang (409),
        # aber die Charge bleibt eindeutig.
        self._patch_status(auftrag["id"], "fertig", expected=409)

    def test_storno_restauriert_snapshot_trotz_rezeptaenderung(self, feed_seed):
        from feed_identity_fixture import scoped_session as SessionLocal

        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)
        self._patch_status(auftrag["id"], "freigegeben")
        assert _bestand(feed_seed["ef1"]) == pytest.approx(94.0)

        # Rezept nachträglich ändern — Storno muss trotzdem exakt 6.0/4.0 zurückgeben
        db = SessionLocal()
        try:
            db.execute(
                text(
                    "UPDATE domain_shared.futtermittel_rezept_komponenten "
                    "SET anteil = 0.9 WHERE id = :k"
                ),
                {"k": feed_seed["k1"]},
            )
            db.commit()
        finally:
            db.close()

        storniert = self._patch_status(auftrag["id"], "storniert")
        assert storniert["bestands_abzug_erfolgt"] is False
        assert _bestand(feed_seed["ef1"]) == pytest.approx(100.0)
        assert _bestand(feed_seed["ef2"]) == pytest.approx(100.0)

    def test_auftrag_abgewiesen_wenn_anteile_nicht_100_prozent(self, feed_seed):
        """PM-04: Anteilsumme 130 % wuerde mehr Rohstoff abbuchen als Mischfutter entsteht - kein Auftrag."""
        from feed_identity_fixture import scoped_session as SessionLocal

        db = SessionLocal()
        try:
            db.execute(
                text("UPDATE domain_shared.futtermittel_rezept_komponenten SET anteil = 0.9 WHERE id = :k"),
                {"k": feed_seed["k1"]},
            )
            db.commit()
        finally:
            db.close()
        r = self.client.post(
            "/api/v1/produktion/mischfutter/auftrag",
            json={"rezept_id": feed_seed["rezept"], "menge_t": 10.0},
            headers=HEADERS,
        )
        assert r.status_code == 422, r.text
        assert any("130.000 % statt 100 %" in g for g in r.json()["detail"]["gruende"])
        assert _bestand(feed_seed["ef1"]) == pytest.approx(100.0)

    def test_freigabe_fail_closed_bei_unterdeckung(self, feed_seed):
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)

        from feed_identity_fixture import scoped_session as SessionLocal

        db = SessionLocal()
        try:
            db.execute(
                text(
                    "UPDATE domain_shared.futtermittel_einzelfutter "
                    "SET verfuegbar_t = 1 WHERE id = :i"
                ),
                {"i": feed_seed["ef1"]},
            )
            db.commit()
        finally:
            db.close()

        body = self._patch_status(auftrag["id"], "freigegeben", expected=409)
        assert "fehlend" in body["detail"]
        # Bestand unverändert, kein Snapshot persistiert
        assert _bestand(feed_seed["ef1"]) == pytest.approx(1.0)

    def test_fertig_fail_closed_bei_fremder_chargen_id(self, feed_seed):
        from feed_identity_fixture import scoped_session as SessionLocal

        fremd_chargen_id = f"IT-FREMD-{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        try:
            db.execute(
                text(
                    "INSERT INTO domain_ops.ops_chargen "
                    "(id, tenant_id, chargen_id, artikel, artikel_id, menge, lagerort, eingang, status, produktionsprozess) "
                    "VALUES (:i, :tid, :c, 'Fremdware', 'X', 1, 'Halle 1', NOW(), 'erfasst', "
                    "jsonb_build_object('rezept_id', :r))"
                ),
                {"i": f"CH-IT-{uuid.uuid4().hex[:8]}", "tid": TENANT_ID, "c": fremd_chargen_id, "r": feed_seed["rezept"]},
            )
            db.commit()
        finally:
            db.close()

        r = self.client.post(
            "/api/v1/produktion/mischfutter/auftrag",
            json={"rezept_id": feed_seed["rezept"], "menge_t": 5.0, "chargen_id": fremd_chargen_id},
            headers=HEADERS,
        )
        assert r.status_code == 201, r.text
        auftrag = r.json()
        self._patch_status(auftrag["id"], "freigegeben")
        self._patch_status(auftrag["id"], "in_produktion")
        body = self._patch_status(auftrag["id"], "fertig", expected=409)
        assert "fremde" in body["detail"]


@pytest.mark.integration
@pytest.mark.needs_live_db
class TestFertigwarenzugang:
    """PM-05: die Fertigmeldung bucht den Zugang des Erzeugnisses mit Charge ins Lager der Komponenten."""

    _client = TestFeedProductionChainIntegration._client
    _create_auftrag = TestFeedProductionChainIntegration._create_auftrag
    _patch_status = TestFeedProductionChainIntegration._patch_status

    def _lager(self) -> str:
        from feed_identity_fixture import scoped_session as SessionLocal
        db = SessionLocal()
        try:
            vorhanden = db.execute(
                text("SELECT id FROM domain_inventory.warehouses WHERE tenant_id = :t "
                     "AND COALESCE(is_active, true) ORDER BY created_at NULLS LAST LIMIT 1"),
                {"t": TENANT_ID},
            ).scalar()
            if vorhanden:
                return str(vorhanden)
            lager_id = str(uuid.uuid4())
            db.execute(
                text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name, created_at) "
                     "VALUES (:id, :t, :code, 'IT Mischanlage', now())"),
                {"id": lager_id, "t": TENANT_ID, "code": f"IT-{lager_id[:6]}"},
            )
            db.commit()
            return lager_id
        finally:
            db.close()

    def _zugang(self, auftrag_id: str) -> list:
        from feed_identity_fixture import scoped_session as SessionLocal
        db = SessionLocal()
        try:
            return db.execute(
                text("SELECT m.article_id, m.warehouse_id, m.movement_type, m.quantity, m.charge, a.article_number "
                     "FROM domain_inventory.inventory_stock_movements m "
                     "JOIN domain_inventory.articles a ON a.id = m.article_id AND a.tenant_id = m.tenant_id "
                     "WHERE m.tenant_id = :t AND m.source_document_type = 'feed_production' "
                     "AND m.source_document_id = :doc"),
                {"t": TENANT_ID, "doc": f"{auftrag_id}:erzeugnis"},
            ).all()
        finally:
            db.close()

    def test_fertig_bucht_den_zugang_des_erzeugnisses(self, feed_seed):
        lager = self._lager()
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)
        self._patch_status(auftrag["id"], "freigegeben")
        self._patch_status(auftrag["id"], "in_produktion")
        fertig = self._patch_status(auftrag["id"], "fertig")
        zugang = self._zugang(auftrag["id"])
        assert len(zugang) == 1, zugang
        artikel_id, lager_id, art, menge, charge, nummer = zugang[0]
        assert (lager_id, art, float(menge), charge) == (lager, "in", 10.0, auftrag["chargen_id"])
        assert nummer.startswith("REZ-"), "ohne Mischfutter am Rezept traegt der Erzeugnisartikel den Rezeptcode"
        charge_body = self.client.get(f"/api/v1/chargen/{fertig['charge_id']}", headers=HEADERS).json()
        prozess = charge_body.get("produktionsprozess") or {}
        assert (prozess.get("lagerzugang") or {}).get("article_id") == str(artikel_id)


@pytest.mark.integration
@pytest.mark.needs_live_db
class TestFreigabeFailClosed:
    """PM-04: Komponente ohne Einzelfuttermittel oder ohne Lager - keine Freigabe, kein stiller Bestandsabzug."""

    _client = TestFeedProductionChainIntegration._client
    _create_auftrag = TestFeedProductionChainIntegration._create_auftrag
    _patch_status = TestFeedProductionChainIntegration._patch_status

    def test_komponente_ohne_einzelfutter_blockiert_die_freigabe(self, feed_seed):
        from feed_identity_fixture import scoped_session as SessionLocal
        db = SessionLocal()
        try:
            db.execute(text("INSERT INTO domain_shared.futtermittel_rezept_komponenten "
                            "(id, tenant_id, rezept_id, komponente_name, anteil, einzelfutter_id, sortierung) "
                            "VALUES (:id, :t, :r, 'IT Freie Zutat', 0.0, NULL, 9)"),
                       {"id": f"IT-RK3-{uuid.uuid4().hex[:6]}", "t": TENANT_ID, "r": feed_seed["rezept"]})
            db.commit()
        finally:
            db.close()
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)
        body = self._patch_status(auftrag["id"], "freigegeben", expected=409)
        assert "IT Freie Zutat" in str(body)
        assert _bestand(feed_seed["ef1"]) == pytest.approx(100.0), "kein stiller Bestandsabzug"

    def test_ohne_aktives_lager_keine_freigabe(self, feed_seed, monkeypatch):
        from app.services.feed_inventory_link_service import FeedInventoryLinkService
        monkeypatch.setattr(FeedInventoryLinkService, "resolve_warehouse_id", lambda self: None)
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)
        body = self._patch_status(auftrag["id"], "freigegeben", expected=409)
        assert "Lager" in str(body)
        assert _bestand(feed_seed["ef1"]) == pytest.approx(100.0)
        assert _bestand(feed_seed["ef2"]) == pytest.approx(100.0)


@pytest.mark.integration
@pytest.mark.needs_live_db
class TestLeitstandFuehrtDenAuftrag:
    """PM-07: Leitstand und Mischfutterauftrag laufen nicht mehr auseinander."""

    _client = TestFeedProductionChainIntegration._client
    _create_auftrag = TestFeedProductionChainIntegration._create_auftrag
    _patch_status = TestFeedProductionChainIntegration._patch_status

    def _sync(self) -> None:
        r = self.client.post("/api/v1/production-control/sync", json={"reason": "Test PM-07 Abgleich"},
                             headers=HEADERS)
        assert r.status_code == 200, r.text

    def _vorgang(self, auftrag_id: str) -> tuple[str, str]:
        from feed_identity_fixture import scoped_session as SessionLocal
        db = SessionLocal()
        try:
            zeile = db.execute(text("SELECT id, status FROM domain_ops.production_operations WHERE tenant_id = :t "
                                    "AND source_type = 'mischfutterauftrag' AND source_ref = :r"),
                               {"t": TENANT_ID, "r": auftrag_id}).one()
            return str(zeile[0]), str(zeile[1])
        finally:
            db.close()

    def _auftragsstatus(self, auftrag_id: str) -> str:
        from feed_identity_fixture import scoped_session as SessionLocal
        db = SessionLocal()
        try:
            return str(db.execute(text("SELECT status FROM domain_shared.futtermittel_produktionsauftraege "
                                       "WHERE id = :i"), {"i": auftrag_id}).scalar_one())
        finally:
            db.close()

    def _schalten(self, vorgang: str, ziel: str, expected: int = 200):
        r = self.client.post(f"/api/v1/production-control/operations/{vorgang}/transition",
                             json={"target": ziel, "reason": "Test PM-07 Leitstand"}, headers=HEADERS)
        assert r.status_code == expected, r.text
        return r

    def test_leitstand_freigeben_bucht_und_fertig_meldet_den_auftrag(self, feed_seed):
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)
        self._sync()
        vorgang, stand = self._vorgang(auftrag["id"])
        assert stand == "queued"
        self._schalten(vorgang, "released")
        assert self._auftragsstatus(auftrag["id"]) == "freigegeben"
        assert _bestand(feed_seed["ef1"]) == pytest.approx(94.0), "Freigabe im Leitstand bucht die Komponenten ab"
        self._schalten(vorgang, "running")
        self._schalten(vorgang, "rework")
        self._schalten(vorgang, "released")  # Rueckschritt nach Nacharbeit: der Auftrag bleibt in Produktion
        assert self._auftragsstatus(auftrag["id"]) == "in_produktion"
        self._schalten(vorgang, "running")
        self._schalten(vorgang, "completed")
        assert self._auftragsstatus(auftrag["id"]) == "fertig"

    def test_abgelehnter_auftragsweg_haelt_den_leitstand_an(self, feed_seed):
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)
        self._sync()
        vorgang, _ = self._vorgang(auftrag["id"])
        from feed_identity_fixture import scoped_session as SessionLocal
        db = SessionLocal()
        try:
            db.execute(text("UPDATE domain_shared.futtermittel_einzelfutter SET verfuegbar_t = 1 WHERE id = :i"),
                       {"i": feed_seed["ef1"]})
            db.commit()
        finally:
            db.close()
        self._schalten(vorgang, "released", expected=409)
        assert self._vorgang(auftrag["id"])[1] == "queued"
        assert self._auftragsstatus(auftrag["id"]) == "erstellt"

    def test_sync_uebernimmt_den_status_des_auftrags(self, feed_seed):
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)
        self._sync()
        self._patch_status(auftrag["id"], "freigegeben")
        self._patch_status(auftrag["id"], "in_produktion")
        self._patch_status(auftrag["id"], "fertig")
        self._sync()
        assert self._vorgang(auftrag["id"])[1] == "completed"



@pytest.mark.integration
@pytest.mark.needs_live_db
class TestRohwarenchargen:
    """PM-12: verbrauchte Wareneingangschargen gehen FIFO in die Abbuchung und als Vorgaenger an die Fertigcharge."""

    _client = TestFeedProductionChainIntegration._client
    _create_auftrag = TestFeedProductionChainIntegration._create_auftrag
    _patch_status = TestFeedProductionChainIntegration._patch_status

    def _wareneingaenge(self, ef_id: str, suffix: str) -> tuple[str, str]:
        from feed_identity_fixture import scoped_session as SessionLocal
        from app.services.feed_inventory_link_service import FeedInventoryLinkService

        db = SessionLocal()
        try:
            dienst = FeedInventoryLinkService(db, TENANT_ID)
            artikel, lager = dienst.ensure_article_link(ef_id)["article_id"], dienst.resolve_warehouse_id()
            for charge, menge, tag in ((f"WE-A-{suffix}", 4, "2026-11-01"), (f"WE-B-{suffix}", 10, "2026-11-15")):
                db.execute(text(
                    "INSERT INTO domain_inventory.inventory_stock_movements (id, tenant_id, article_id, warehouse_id, "
                    "movement_type, quantity, unit, previous_stock, new_stock, movement_date, ownership_type, "
                    "storage_fee_relevant, charge) VALUES (:id, :t, :a, :w, 'wareneingang', :m, 't', 0, :m, :d, "
                    "'owned', false, :c)"),
                    {"id": str(uuid.uuid4()), "t": TENANT_ID, "a": artikel, "w": lager, "m": menge, "d": tag,
                     "c": charge})
            db.commit()
            return artikel, lager
        finally:
            db.close()

    def _abgaenge(self, auftrag_id: str, ef_id: str) -> list[tuple]:
        from feed_identity_fixture import scoped_session as SessionLocal

        db = SessionLocal()
        try:
            return [(r[0], float(r[1])) for r in db.execute(text(
                "SELECT charge, quantity FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t "
                "AND source_document_id = :doc AND movement_type = 'out' ORDER BY charge NULLS LAST"),
                {"t": TENANT_ID, "doc": f"{auftrag_id}:{ef_id}"}).all()]
        finally:
            db.close()

    def test_fifo_abbuchung_und_kette_rohware_bis_fertigcharge(self, feed_seed):
        suffix = uuid.uuid4().hex[:6]
        self._wareneingaenge(feed_seed["ef1"], suffix)
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)  # Weizen 6 t, Soja 4 t
        freigegeben = self._patch_status(auftrag["id"], "freigegeben")

        # Aelteste Charge zuerst: 4 t aus WE-A, 2 t aus WE-B; Soja ohne Chargenbestand bleibt ohne Charge.
        assert self._abgaenge(auftrag["id"], feed_seed["ef1"]) == [(f"WE-A-{suffix}", 4.0), (f"WE-B-{suffix}", 2.0)]
        assert self._abgaenge(auftrag["id"], feed_seed["ef2"]) == [(None, 4.0)]
        weizen = next(z for z in freigegeben["verbrauch"] if z["einzelfutter_id"] == feed_seed["ef1"])
        assert [(t["charge"], t["menge_t"]) for t in weizen["chargen"]] == [(f"WE-A-{suffix}", 4.0),
                                                                           (f"WE-B-{suffix}", 2.0)]

        self._patch_status(auftrag["id"], "in_produktion")
        self._patch_status(auftrag["id"], "fertig")
        trace = self.client.get(f"/api/v1/produktion/mischfutter/auftraege/{auftrag['chargen_id']}/trace",
                                headers=HEADERS).json()
        assert {z["charge"] for z in trace["rohwarenchargen"] if z["charge"]} == {f"WE-A-{suffix}", f"WE-B-{suffix}"}
        assert isinstance(trace["verwendung"], list)

        # Chargenkette (LG-10) von der Rohwarencharge vorwaerts bis zur Fertigcharge
        from feed_identity_fixture import scoped_session as SessionLocal
        from app.core.chargen_kette import kette

        db = SessionLocal()
        try:
            vorwaerts = [z for z in kette(db, TENANT_ID, f"WE-A-{suffix}") if z["stufe"] == "Folgecharge"]
            rueckwaerts = [z for z in kette(db, TENANT_ID, auftrag["chargen_id"]) if z["stufe"] == "Vorgaengercharge"]
        finally:
            db.close()
        assert [z["charge"] for z in vorwaerts] == [auftrag["chargen_id"]]
        assert {z["charge"] for z in rueckwaerts} == {f"WE-A-{suffix}", f"WE-B-{suffix}"}
        assert sum(z["menge"] for z in rueckwaerts) == pytest.approx(6.0)


@pytest.mark.integration
@pytest.mark.needs_live_db
class TestEtikettDerCharge:
    """PM-13: das Etikett kommt aus Charge, Snapshot, Produktionsrezept und Firmenangaben - unvollstaendig ist 422."""

    _client = TestFeedProductionChainIntegration._client
    _create_auftrag = TestFeedProductionChainIntegration._create_auftrag
    _patch_status = TestFeedProductionChainIntegration._patch_status

    def _sql(self, sql: str, **werte):
        from feed_identity_fixture import scoped_session as SessionLocal

        db = SessionLocal()
        try:
            db.execute(text(sql), werte)
            db.commit()
        finally:
            db.close()

    def test_etikett_vollstaendig_und_fail_closed(self, feed_seed):
        auftrag = self._create_auftrag(feed_seed["rezept"], 10.0)
        self._patch_status(auftrag["id"], "freigegeben")
        weg = f"/api/v1/produktion/mischfutter/auftraege/{auftrag['chargen_id']}/etikett"

        # Ohne Futtermittelart, Haltbarkeit, Naehrwerte und Firmenangaben: keine Etikettdaten, sondern die Liste.
        self._sql("UPDATE domain_shared.tenants SET settings = COALESCE(settings, '{}'::jsonb) - 'futtermittel' "
                  "WHERE id = :t", t=TENANT_ID)
        r = self.client.get(weg, headers=HEADERS)
        assert r.status_code == 422, r.text
        fehlend = r.json()["detail"]["fehlende_angaben"]
        assert "Art des Futtermittels am Rezept" in fehlend
        assert "Mindesthaltbarkeit am Rezept (Tage ab Herstellung)" in fehlend
        assert "Firmenangaben: Registrier-/Zulassungsnummer des Betriebs" in fehlend
        assert "Rohfett von IT Weizen" in fehlend

        # Pflegen: Firmenangaben ueber den Mandantenweg, Rezept und Einzelfuttermittel direkt.
        firma = self.client.put("/api/v1/mandant/firmenangaben", headers=HEADERS, json={
            "firmenname": "IT Mischfutterwerk eG", "anschrift": {"strasse": "Muehlenweg 1", "plz": "26789",
                                                                 "ort": "Leer"},
            "futtermittel_registriernummer": "DE-NI-0001-IT", "nawaro_zertifizierungssystem": " REDcert-DE "})
        assert firma.status_code == 200, firma.text
        gelesen = self.client.get("/api/v1/mandant/firmenangaben", headers=HEADERS).json()
        assert gelesen["futtermittel_registriernummer"] == "DE-NI-0001-IT"
        # KS-22: das Zertifizierungssystem steht dort, wo die NaWaRo-Selbsterklaerung es liest.
        assert gelesen["nawaro_zertifizierungssystem"] == "REDcert-DE"
        from feed_identity_fixture import scoped_session

        from app.services.nawaro_ernte import zertifizierungssystem
        sitzung = scoped_session()
        try:
            assert zertifizierungssystem(sitzung, TENANT_ID) == "REDcert-DE"
        finally:
            sitzung.close()
        self._sql("UPDATE domain_shared.futtermittel_rezepte SET futtermittelart = 'Ergaenzungsfuttermittel', "
                  "haltbarkeit_tage = 120, gebrauchsanweisung = 'Bis 4 kg je Tier und Tag zum Grundfutter' "
                  "WHERE id = :r", r=feed_seed["rezept"])
        self._sql("UPDATE domain_shared.futtermittel_einzelfutter SET protein = 12, fett = 2, faser = 3, asche = 2 "
                  "WHERE id = :e", e=feed_seed["ef1"])
        self._sql("UPDATE domain_shared.futtermittel_einzelfutter SET protein = 44, fett = 1.5, faser = 7, asche = 6.5 "
                  "WHERE id = :e", e=feed_seed["ef2"])

        r = self.client.get(weg, headers=HEADERS)
        assert r.status_code == 200, r.text
        e = r.json()
        assert e["futtermittelart"] == "Ergaenzungsfuttermittel" and e["charge"] == auftrag["chargen_id"]
        assert e["registriernummer"] == "DE-NI-0001-IT" and e["hersteller"]["ort"] == "Leer"
        assert e["nettomenge_kg"] == 10000.0
        assert [z["einzelfuttermittel"] for z in e["zusammensetzung"]] == ["IT Weizen", "IT Sojaschrot"]
        assert {b["bestandteil"]: b["prozent"] for b in e["analytische_bestandteile"]} == {
            "Rohprotein": 24.8, "Rohfett": 1.8, "Rohfaser": 4.6, "Rohasche": 3.8}
        from datetime import date, timedelta
        assert date.fromisoformat(e["mindestens_haltbar_bis"]) == date.fromisoformat(e["herstelldatum"]) + timedelta(
            days=120)

        # Mandantengrenze: dieselbe Charge aus einem fremden Mandanten ist unbekannt.
        fremd = {**HEADERS, "X-Tenant-ID": f"fremd-{uuid.uuid4().hex[:6]}"}
        assert self.client.get(weg, headers=fremd).status_code in (403, 404)

    def test_zusatzstoff_ohne_gehalt_wird_abgewiesen(self, feed_seed):
        r = self.client.post("/api/v1/futter/rezepte", headers=HEADERS, json={
            "rezept_code": f"Z-{uuid.uuid4().hex[:6]}", "name": "IT Zusatz", "tierart": "Rind",
            "futtermittelart": "Alleinfuttermittel", "komponenten": [
                {"einzelfutter_id": feed_seed["ef1"], "komponente_name": "IT Weizen", "anteil": 1,
                 "zusatzstoff_kennnummer": "3a672a"}]})
        assert r.status_code == 422, r.text
        r = self.client.post("/api/v1/futter/rezepte", headers=HEADERS, json={
            "rezept_code": f"Z-{uuid.uuid4().hex[:6]}", "name": "IT Zusatz", "tierart": "Rind",
            "futtermittelart": "Kraftfutter", "komponenten": [
                {"einzelfutter_id": feed_seed["ef1"], "komponente_name": "IT Weizen", "anteil": 1}]})
        assert r.status_code == 422, r.text
