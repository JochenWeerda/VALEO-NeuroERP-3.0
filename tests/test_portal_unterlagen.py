"""Unterlagen im Kundenportal (Auftrag 27.12.2026): Zertifikate, Merkblaetter und Rundschreiben des Mandanten fuer
alle seine Kunden, dazu freigegebene Unterlagen der Kundenakte nur fuer das eigene Konto.

Geprueft gegen die echte Datenbank: Ablage und Zurueckziehen durch den Innendienst, Unveraenderlichkeit der Datei,
Gueltigkeit der Zertifikate, Mandanten- und Kundengrenze in Liste und Download, Portalrecht ``unterlagen``.
"""
from __future__ import annotations

import base64
import uuid
from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.api.v1.endpoints.portal_kundenwege import router as kundenwege_router
from app.auth.deps import get_current_user
from app.core.business_time import business_today
from app.core.database import SessionLocal
from app.core.tenant import get_tenant_id

pytestmark = [pytest.mark.integration, pytest.mark.needs_live_db]


def _id(praefix: str) -> str:
    return f"{praefix}-{uuid.uuid4().hex[:10]}"


def _pdf(kennung: str) -> str:
    return base64.b64encode(f"%PDF-1.4\n% {kennung}\n%%EOF\n".encode()).decode()


@pytest.fixture
def welt():
    """Mandanten A und B; in A die Kunden K1 (Portalzugang hof-1) und K2 (Portalzugang hof-2)."""
    a, b = _id("pu-a"), _id("pu-b")
    k1, k2, kb = f"K1:{a}", f"K2:{a}", f"K1:{b}"
    with SessionLocal() as db:
        for t in (a, b):
            db.execute(text("INSERT INTO domain_shared.tenants (id, name, domain, is_active) VALUES (:i, :i, :i, TRUE)"),
                       {"i": t})
        for t, k in ((a, k1), (a, k2), (b, kb)):
            db.execute(text("INSERT INTO domain_crm.customers (id, customer_number, company_name, tenant_id) "
                            "VALUES (:k, :k, :k, :t)"), {"k": k, "t": t})
        for t, subject, k, rolle in ((a, "hof-1", k1, "inhaber"), (a, "hof-2", k2, "inhaber"),
                                     (a, "helfer-1", k1, "mitarbeiter"), (b, "hof-b", kb, "inhaber")):
            db.execute(text(
                "INSERT INTO domain_portal.kundenzugaenge (id, tenant_id, subject, customer_id, rolle, angelegt_von) "
                "VALUES (:id, :t, :s, :c, :r, 'test')"), {"id": str(uuid.uuid4()), "t": t, "s": subject, "c": k,
                                                          "r": rolle})
        db.commit()

    from app.main import app as haupt

    intern = TestClient(haupt, raise_server_exceptions=False)

    def innendienst(t: str) -> dict[str, str]:
        return {"Authorization": "Bearer dev-token", "X-Tenant-ID": t, "Content-Type": "application/json"}

    portal_app = FastAPI()
    portal_app.include_router(kundenwege_router, prefix="/api/v1")
    portal = TestClient(portal_app, raise_server_exceptions=False)

    def als(t: str, subject: str) -> TestClient:
        portal_app.dependency_overrides[get_tenant_id] = lambda: t
        portal_app.dependency_overrides[get_current_user] = lambda: {"sub": subject, "name": subject, "roles": []}
        return portal

    with intern:
        yield {"a": a, "b": b, "k1": k1, "k2": k2, "intern": intern, "innendienst": innendienst, "als": als}

    with SessionLocal() as db:
        db.execute(text("DELETE FROM domain_portal.mandant_unterlagen WHERE tenant_id IN (:a, :b)"), {"a": a, "b": b})
        db.execute(text("DELETE FROM domain_crm.kunden_unterlagen WHERE tenant_id IN (:a, :b)"), {"a": a, "b": b})
        db.execute(text("DELETE FROM domain_crm.customers WHERE tenant_id IN (:a, :b)"), {"a": a, "b": b})
        db.execute(text("DELETE FROM domain_shared.tenants WHERE id IN (:a, :b)"), {"a": a, "b": b})
        db.commit()


def _einstellen(welt, t: str, **felder) -> dict:
    antwort = welt["intern"].post("/api/v1/portal-unterlagen", headers=welt["innendienst"](t), json=felder)
    assert antwort.status_code == 201, antwort.text
    return antwort.json()


def test_zertifikate_und_merkblaetter_stehen_allen_kunden_des_mandanten_zur_verfuegung(welt):
    heute = business_today()
    zert = _einstellen(welt, welt["a"], art="zertifikat", bezeichnung="REDcert-EU-Zertifikat Landwirte 2026-2027",
                       inhalt=_pdf("redcert"), system="REDcert-EU", nummer="EU-REDcert-506-1",
                       aussteller="Zertifizierungsstelle", gueltig_von=str(heute - timedelta(days=10)),
                       gueltig_bis=str(heute + timedelta(days=30)))
    assert zert["stand"] == "laeuft_ab" and zert["angelegt_von"] == "dev"
    alt = _einstellen(welt, welt["a"], art="zertifikat", bezeichnung="QS-Zertifikat 2023-2025", inhalt=_pdf("qs-alt"),
                      system="QS", gueltig_bis=str(heute - timedelta(days=1)))
    merk = _einstellen(welt, welt["a"], art="merkblatt", bezeichnung="Qualitätsstandards Ernte 2026",
                       inhalt=_pdf("qualitaet"), erntejahr=2026)
    _einstellen(welt, welt["b"], art="merkblatt", bezeichnung="Merkblatt Haus B", inhalt=_pdf("haus-b"))

    for subject in ("hof-1", "hof-2"):
        c = welt["als"](welt["a"], subject)
        zertifikate = c.get("/api/v1/portal/zertifikate")
        assert zertifikate.status_code == 200, zertifikate.text
        stand = {z["bezeichnung"]: z["status"] for z in zertifikate.json()}
        assert stand == {"REDcert-EU-Zertifikat Landwirte 2026-2027": "Läuft bald ab",
                         "QS-Zertifikat 2023-2025": "Abgelaufen"}
        dokumente = c.get("/api/v1/portal/dokumente").json()
        assert [(d["name"], d["erntejahr"], d["herkunft"]) for d in dokumente] == [
            ("Qualitätsstandards Ernte 2026", 2026, "Alle Kunden")]
        datei = c.get(f"/api/v1/portal/unterlagen/m:{merk['id']}/inhalt")
        assert datei.status_code == 200, datei.text
        assert base64.b64decode(datei.json()["pdf"]).startswith(b"%PDF-")

    # Haus B sieht nichts aus Haus A, auch nicht ueber die Kennung.
    b = welt["als"](welt["b"], "hof-b")
    assert [d["name"] for d in b.get("/api/v1/portal/dokumente").json()] == ["Merkblatt Haus B"]
    assert b.get("/api/v1/portal/zertifikate").json() == []
    assert b.get(f"/api/v1/portal/unterlagen/m:{zert['id']}/inhalt").status_code == 404

    # Zurueckziehen blendet aus; die Datei bleibt (intern mit auch_zurueckgezogene sichtbar).
    weg = welt["intern"].post(f"/api/v1/portal-unterlagen/{alt['id']}/actions/zurueckziehen",
                              headers=welt["innendienst"](welt["a"]), json={"grund": "abgelaufen, ersetzt"})
    assert weg.status_code == 200, weg.text
    c = welt["als"](welt["a"], "hof-1")
    assert [z["nummer"] for z in c.get("/api/v1/portal/zertifikate").json()] == ["EU-REDcert-506-1"]
    assert c.get(f"/api/v1/portal/unterlagen/m:{alt['id']}/inhalt").status_code == 404
    intern = welt["intern"].get("/api/v1/portal-unterlagen?auch_zurueckgezogene=true",
                                headers=welt["innendienst"](welt["a"])).json()
    assert {z["bezeichnung"]: z["stand"] for z in intern}["QS-Zertifikat 2023-2025"] == "zurueckgezogen"


def test_freigegebene_kontounterlage_sieht_nur_das_eigene_konto(welt):
    abgelegt = welt["intern"].post(f"/api/v1/crm/customers/{welt['k1']}/unterlagen",
                                   headers=welt["innendienst"](welt["a"]),
                                   json={"art": "vertrag", "bezeichnung": "Rahmenvertrag Ernte 2026",
                                         "inhalt": _pdf("vertrag-k1")})
    assert abgelegt.status_code == 201, abgelegt.text
    unterlage = abgelegt.json()
    assert unterlage["portal_sichtbar"] is False

    c1, c2 = welt["als"](welt["a"], "hof-1"), welt["als"](welt["a"], "hof-2")
    assert welt["als"](welt["a"], "hof-1").get("/api/v1/portal/dokumente").json() == []

    frei = welt["intern"].post(f"/api/v1/crm/kunden-unterlagen/{unterlage['id']}/actions/portal-zeigen",
                               headers=welt["innendienst"](welt["a"]))
    assert frei.status_code == 200, frei.text
    c1 = welt["als"](welt["a"], "hof-1")
    assert [(d["name"], d["herkunft"]) for d in c1.get("/api/v1/portal/dokumente").json()] == [
        ("Rahmenvertrag Ernte 2026", "Ihr Konto")]
    assert c1.get(f"/api/v1/portal/unterlagen/k:{unterlage['id']}/inhalt").status_code == 200
    c2 = welt["als"](welt["a"], "hof-2")
    assert c2.get("/api/v1/portal/dokumente").json() == []
    assert c2.get(f"/api/v1/portal/unterlagen/k:{unterlage['id']}/inhalt").status_code == 404
    with SessionLocal() as db:
        wer = db.execute(text("SELECT portal_freigabe_von FROM domain_crm.kunden_unterlagen WHERE id = :i"),
                         {"i": unterlage["id"]}).scalar()
    assert wer == "dev"

    zu = welt["intern"].post(f"/api/v1/crm/kunden-unterlagen/{unterlage['id']}/actions/portal-verbergen",
                             headers=welt["innendienst"](welt["a"]))
    assert zu.status_code == 200, zu.text
    assert welt["als"](welt["a"], "hof-1").get("/api/v1/portal/dokumente").json() == []


def test_portalrecht_unterlagen_und_ungueltige_kennungen(welt):
    _einstellen(welt, welt["a"], art="rundschreiben", bezeichnung="Erntehinweise", inhalt=_pdf("rund"))
    # Betriebsmitarbeiter haben kein Recht "unterlagen" (Rolle mitarbeiter: Feldbuch, Lohndienst).
    assert welt["als"](welt["a"], "helfer-1").get("/api/v1/portal/dokumente").status_code == 403
    c = welt["als"](welt["a"], "hof-1")
    for kennung in ("ohne-quelle", "x:123", "m:", "k:gibt-es-nicht"):
        assert c.get(f"/api/v1/portal/unterlagen/{kennung}/inhalt").status_code == 404


def test_ablage_regeln_und_unveraenderliche_datei(welt):
    kopf = welt["innendienst"](welt["a"])
    ohne_ende = welt["intern"].post("/api/v1/portal-unterlagen", headers=kopf, json={
        "art": "zertifikat", "bezeichnung": "VLOG", "inhalt": _pdf("vlog"), "system": "VLOG"})
    assert ohne_ende.status_code == 409 and "Gueltigkeit" in ohne_ende.text
    kein_pdf = welt["intern"].post("/api/v1/portal-unterlagen", headers=kopf, json={
        "art": "merkblatt", "bezeichnung": "Text", "inhalt": base64.b64encode(b"kein pdf").decode()})
    assert kein_pdf.status_code == 409
    merk = _einstellen(welt, welt["a"], art="merkblatt", bezeichnung="DRV-Merkblatt", inhalt=_pdf("drv"))
    doppelt = welt["intern"].post("/api/v1/portal-unterlagen", headers=kopf, json={
        "art": "merkblatt", "bezeichnung": "DRV-Merkblatt nochmal", "inhalt": _pdf("drv")})
    assert doppelt.status_code == 409 and "bereits" in doppelt.text

    with SessionLocal() as db:
        with pytest.raises(DBAPIError, match="unveraenderlich"):
            db.execute(text("UPDATE domain_portal.mandant_unterlagen SET bezeichnung = 'anders' WHERE id = :i"),
                       {"i": merk["id"]})
        db.rollback()
