"""Kundenerklaerungen (Auftrag 27.12.2026) gegen die echte Datenbank.

Erklaerungsart mit Fassung, Abgabe im Portal mit Bestaetigung des Wortlauts, Eingang als Scan und Papier durch den
Innendienst, Ersetzen und Widerruf, Unveraenderlichkeit, Kunden- und Mandantengrenze, Vordruck, und die Wirkung an
der Ernte: Hinweis an der Annahme, Sperre der endgueltigen Abrechnung mit Gutschrift.

Abgegebene Erklaerungen und Arten lassen sich nicht loeschen (Nachweis); sie bleiben unter eigenen Testmandanten.
"""
from __future__ import annotations

import base64
import uuid
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.api.v1.endpoints.kundenerklaerungen import router as erklaerungen_router
from app.auth.deps import get_current_user
from app.core.database import SessionLocal
from app.core.exceptions import ValidationFailedError
from app.core.tenant import get_tenant_id

pytestmark = [pytest.mark.integration, pytest.mark.needs_live_db]

WORTLAUT = ("Hiermit erklaere ich, dass das angelieferte Erntegut die Anforderungen erfuellt.\n\n"
            "Diese Erklaerung gilt fuer das angegebene Erntejahr.")
BIOMASSE = {"erntejahr": 2026, "kulturen": "Raps", "nuts2": "de94", "nachhaltigkeitskriterien": True,
            "gute_praxis": True}


def _id(praefix: str) -> str:
    return f"{praefix}-{uuid.uuid4().hex[:10]}"


@pytest.fixture
def welt():
    a, b = _id("ke-a"), _id("ke-b")
    k1, k2, kb = f"K1:{a}", f"K2:{a}", f"K1:{b}"
    with SessionLocal() as db:
        for t in (a, b):
            db.execute(text("INSERT INTO domain_shared.tenants (id, name, domain, is_active) VALUES (:i, :i, :i, TRUE)"),
                       {"i": t})
        for t, k in ((a, k1), (a, k2), (b, kb)):
            db.execute(text("INSERT INTO domain_crm.customers (id, customer_number, company_name, address, postal_code, "
                            "city, tenant_id) VALUES (:k, :k, 'Hof ' || :k, CAST(:adr AS jsonb), '26789', 'Leer', :t)"),
                       {"k": k, "t": t, "adr": '{"street": "Dorfstr. 1"}'})
        for t, subject, k, rolle in ((a, "hof-1", k1, "inhaber"), (a, "hof-2", k2, "inhaber"),
                                     (a, "helfer-1", k1, "mitarbeiter"), (b, "hof-b", kb, "inhaber")):
            db.execute(text(
                "INSERT INTO domain_portal.kundenzugaenge (id, tenant_id, subject, customer_id, rolle, angelegt_von) "
                "VALUES (:id, :t, :s, :c, :r, 'test')"),
                {"id": str(uuid.uuid4()), "t": t, "s": subject, "c": k, "r": rolle})
        db.commit()

    from app.main import app as haupt

    intern = TestClient(haupt, raise_server_exceptions=False)

    def kopf(t: str) -> dict[str, str]:
        return {"Authorization": "Bearer dev-token", "X-Tenant-ID": t, "Content-Type": "application/json"}

    portal_app = FastAPI()
    portal_app.include_router(erklaerungen_router, prefix="/api/v1")
    portal = TestClient(portal_app, raise_server_exceptions=False)

    def als(t: str, subject: str) -> TestClient:
        portal_app.dependency_overrides[get_tenant_id] = lambda: t
        portal_app.dependency_overrides[get_current_user] = lambda: {"sub": subject, "name": subject, "roles": []}
        return portal

    def art(t: str, **felder) -> dict:
        antwort = intern.post("/api/v1/kundenerklaerungen/arten", headers=kopf(t),
                              json={"wortlaut": WORTLAUT, **felder})
        assert antwort.status_code == 201, antwort.text
        return antwort.json()

    with intern:
        yield {"a": a, "b": b, "k1": k1, "k2": k2, "intern": intern, "kopf": kopf, "als": als, "art": art}

    with SessionLocal() as db:
        db.execute(text("DELETE FROM domain_inventory.harvest_acceptances WHERE tenant_id IN (:a, :b)"), {"a": a, "b": b})
        db.commit()


def _stand(client: TestClient, pfad: str = "/api/v1/portal/erklaerungen") -> dict[str, dict]:
    antwort = client.get(pfad)
    assert antwort.status_code == 200, antwort.text
    return {z["schluessel"]: z for z in antwort.json()}


def test_erklaerungsart_mit_vorgaben_des_vordrucks_und_neuer_fassung(welt):
    bio = welt["art"](welt["a"], vordruck="biomasse")
    assert (bio["schluessel"], bio["fassung"], bio["gueltigkeit"], bio["wirkung"]) == ("biomasse", 1, "erntejahr",
                                                                                        "sperre")
    assert [f["key"] for f in bio["felder"]][:2] == ["kulturen", "nuts2"]
    neu = welt["art"](welt["a"], vordruck="biomasse", wortlaut=WORTLAUT + " Neue Fassung.", erneut_einholen=True)
    assert neu["fassung"] == 2
    alle = welt["intern"].get("/api/v1/kundenerklaerungen/arten?alle_fassungen=true",
                              headers=welt["kopf"](welt["a"])).json()
    assert sorted((z["fassung"], z["stand"]) for z in alle) == [(1, "abgeloest"), (2, "aktiv")]
    falsch = welt["intern"].post("/api/v1/kundenerklaerungen/arten", headers=welt["kopf"](welt["a"]),
                                 json={"vordruck": "qualitaet", "schluessel": "biomasse", "wortlaut": WORTLAUT})
    assert falsch.status_code == 409 and "Vordruck" in falsch.text
    kurz = welt["intern"].post("/api/v1/kundenerklaerungen/arten", headers=welt["kopf"](welt["a"]),
                               json={"vordruck": "qualitaet", "wortlaut": "zu kurz zu kurz zu"})
    assert kurz.status_code == 422
    with SessionLocal() as db:
        with pytest.raises(DBAPIError, match="unveraenderlich"):
            db.execute(text("UPDATE domain_portal.erklaerungsarten SET wortlaut = wortlaut || 'x' WHERE id = :i"),
                       {"i": neu["id"]})
        db.rollback()


def test_portalabgabe_mit_bestaetigung_nur_fuer_das_eigene_konto(welt):
    welt["art"](welt["a"], vordruck="biomasse")
    welt["art"](welt["a"], vordruck="sortenschutz")
    c1 = welt["als"](welt["a"], "hof-1")
    stand = _stand(c1)
    assert {s: z["stand_anzeige"] for s, z in stand.items()} == {"biomasse": "Fehlt", "sortenschutz": "Fehlt"}

    ohne = c1.post("/api/v1/portal/erklaerungen/biomasse/abgeben",
                   json={**BIOMASSE, "unterzeichner": "Hans Hof", "bestaetigt": False})
    assert ohne.status_code == 409 and "bestaetigen" in ohne.text
    nein = c1.post("/api/v1/portal/erklaerungen/biomasse/abgeben",
                   json={**BIOMASSE, "gute_praxis": False, "unterzeichner": "Hans Hof", "bestaetigt": True})
    assert nein.status_code == 409 and "ohne Ja" in nein.text
    fremd = c1.post("/api/v1/portal/erklaerungen/sortenschutz/abgeben",
                    json={"besteuerung": "regel", "unterzeichner": "Hans Hof", "bestaetigt": True})
    assert fremd.status_code == 409 and "Unbekannte Angaben" in fremd.text

    ok = c1.post("/api/v1/portal/erklaerungen/biomasse/abgeben",
                 json={**BIOMASSE, "unterzeichner": "Hans Hof", "bestaetigt": True})
    assert ok.status_code == 201, ok.text
    erkl = ok.json()
    assert (erkl["eingang"], erkl["erfasst_von"], erkl["erntejahr"], erkl["angaben"]["nuts2"]) == (
        "portal", "hof-1", 2026, "DE94")
    assert _stand(c1, "/api/v1/portal/erklaerungen?erntejahr=2026")["biomasse"]["vorliegend"] is True
    # Fuer das naechste Erntejahr gilt sie nicht.
    assert _stand(c1, "/api/v1/portal/erklaerungen?erntejahr=2027")["biomasse"]["vorliegend"] is False
    assert _stand(welt["als"](welt["a"], "hof-2"), "/api/v1/portal/erklaerungen?erntejahr=2026")[
        "biomasse"]["vorliegend"] is False
    assert _stand(welt["als"](welt["b"], "hof-b")) == {}

    c1 = welt["als"](welt["a"], "hof-1")  # als() bindet die eine Portal-App um
    pdf = c1.get("/api/v1/portal/erklaerungen/biomasse/vordruck?erntejahr=2026")
    assert pdf.status_code == 200, pdf.text
    assert base64.b64decode(pdf.json()["pdf"]).startswith(b"%PDF-")
    assert pdf.json()["dateiname"].endswith("_2026.pdf")

    # Betriebsmitarbeiter: weder sehen noch abgeben.
    helfer = welt["als"](welt["a"], "helfer-1")
    assert helfer.get("/api/v1/portal/erklaerungen").status_code == 403
    assert helfer.post("/api/v1/portal/erklaerungen/sortenschutz/abgeben",
                       json={"unterzeichner": "x", "bestaetigt": True}).status_code == 403

    c1 = welt["als"](welt["a"], "hof-1")
    weg = c1.post("/api/v1/portal/erklaerungen/biomasse/widerrufen?erntejahr=2026", json={"grund": "Fehler"})
    assert weg.status_code == 200, weg.text
    assert _stand(c1, "/api/v1/portal/erklaerungen?erntejahr=2026")["biomasse"]["vorliegend"] is False


def test_innendienst_erfasst_scan_und_papier_ersetzt_und_widerruft(welt):
    welt["art"](welt["a"], vordruck="umsatzsteuer")
    i, kopf, k1 = welt["intern"], welt["kopf"](welt["a"]), welt["k1"]
    stand = {z["schluessel"]: z for z in i.get(f"/api/v1/crm/customers/{k1}/erklaerungen", headers=kopf).json()}
    kennung = stand["umsatzsteuer"]["id"]
    assert kennung == f"{k1}~umsatzsteuer"
    pfad = f"/api/v1/crm/kundenerklaerungen/{kennung}/actions/eingang-erfassen"

    ohne_steuer = i.post(pfad, headers=kopf, json={"eingang": "papier", "unterzeichner": "Hans Hof",
                                                    "besteuerung": "regel"})
    assert ohne_steuer.status_code == 409 and "Steuernummer oder USt-IdNr." in ohne_steuer.text
    ohne_scan = i.post(pfad, headers=kopf, json={"eingang": "scan", "unterzeichner": "Hans Hof",
                                                 "besteuerung": "regel", "ust_idnr": "DE123456789"})
    assert ohne_scan.status_code == 409
    scan = base64.b64encode(b"%PDF-1.4\n% unterschrieben\n%%EOF\n").decode()
    erste = i.post(pfad, headers=kopf, json={"eingang": "scan", "unterzeichner": "Hans Hof", "besteuerung": "regel",
                                             "ust_idnr": "de123456789", "scan": scan,
                                             "erklaert_am": "2026-08-01"})
    assert erste.status_code == 201, erste.text
    assert (erste.json()["erfasst_von"], erste.json()["hat_scan"]) == ("dev", True)
    datei = i.get(f"/api/v1/crm/kundenerklaerungen/{erste.json()['id']}/scan", headers=kopf)
    assert base64.b64decode(datei.json()["pdf"]) == base64.b64decode(scan)

    zweite = i.post(pfad, headers=kopf, json={"eingang": "papier", "unterzeichner": "Hans Hof",
                                              "besteuerung": "durchschnitt", "steuernummer": "55/123/45678"})
    assert zweite.status_code == 201, zweite.text
    verlauf = i.get(f"/api/v1/crm/customers/{k1}/erklaerungen/verlauf", headers=kopf).json()
    assert [(z["eingang"], z["stand"], z["widerrufen_grund"]) for z in verlauf] == [
        ("papier", "gueltig", None), ("scan", "widerrufen", "Durch neue Erklaerung ersetzt")]

    zukunft = i.post(pfad, headers=kopf, json={"eingang": "papier", "unterzeichner": "x", "besteuerung": "regel",
                                               "steuernummer": "55/123/45678", "erklaert_am": "2099-01-01"})
    assert zukunft.status_code == 409
    fremder_mandant = i.post(pfad, headers=welt["kopf"](welt["b"]),
                             json={"eingang": "papier", "unterzeichner": "x", "besteuerung": "regel",
                                   "steuernummer": "55/123/45678"})
    assert fremder_mandant.status_code == 404

    with SessionLocal() as db:
        with pytest.raises(DBAPIError, match="unveraenderlich"):
            db.execute(text("UPDATE domain_portal.kundenerklaerungen SET unterzeichner = 'anders' WHERE id = :i"),
                       {"i": zweite.json()["id"]})
        db.rollback()
        with pytest.raises(DBAPIError, match="nicht geloescht"):
            db.execute(text("DELETE FROM domain_portal.kundenerklaerungen WHERE id = :i"), {"i": zweite.json()["id"]})
        db.rollback()

    weg = i.post(f"/api/v1/crm/kundenerklaerungen/{zweite.json()['id']}/actions/widerrufen", headers=kopf,
                 json={"grund": "Schriftlicher Widerruf"})
    assert weg.status_code == 200, weg.text
    stand = {z["schluessel"]: z for z in i.get(f"/api/v1/crm/customers/{k1}/erklaerungen", headers=kopf).json()}
    assert stand["umsatzsteuer"]["vorliegend"] is False
    pdf = i.get(f"/api/v1/crm/kundenerklaerungen/{kennung}/vordruck", headers=kopf)
    assert pdf.status_code == 200 and base64.b64decode(pdf.json()["pdf"]).startswith(b"%PDF-")


def test_fehlende_erklaerung_weist_an_der_annahme_hin_und_sperrt_die_abrechnung(welt):
    from app.api.v1.endpoints.harvest_acceptance import HarvestAcceptanceCreate
    from app.services.harvest_acceptance_service import HarvestAcceptanceService

    welt["art"](welt["a"], vordruck="biomasse")
    welt["art"](welt["a"], vordruck="sortenschutz")
    with SessionLocal() as db:
        svc = HarvestAcceptanceService(db, welt["a"])
        annahme = svc.create_acceptance(HarvestAcceptanceCreate(
            acceptance_number=_id("KE"), delivery_date=date(2026, 8, 3), customer_id=welt["k1"]), "test")
        assert annahme["erklaerungshinweise"] == [
            "Erklaerung fehlt, die Abrechnung ist gesperrt: Selbsterklärung nachhaltige Biomasse 2026",
            "Erklaerung fehlt: Erklärung zum angelieferten Erntegut (Sortenschutz)"]
        assert svc.get_acceptance(str(annahme["id"]))["erklaerungshinweise"] == annahme["erklaerungshinweise"]
        with pytest.raises(ValidationFailedError, match="Abrechnung gesperrt.*Biomasse 2026"):
            svc._release_acceptance(str(annahme["id"]), "final", False, True, "test", commit=False)
        db.rollback()

    abgabe = welt["als"](welt["a"], "hof-1").post("/api/v1/portal/erklaerungen/biomasse/abgeben",
                                                  json={**BIOMASSE, "unterzeichner": "Hans Hof", "bestaetigt": True})
    assert abgabe.status_code == 201, abgabe.text
    with SessionLocal() as db:
        svc = HarvestAcceptanceService(db, welt["a"])
        assert svc.get_acceptance(str(annahme["id"]))["erklaerungshinweise"] == [
            "Erklaerung fehlt: Erklärung zum angelieferten Erntegut (Sortenschutz)"]
        # Die Sperre ist weg; die Freigabe scheitert jetzt an fehlenden Abrechnungsdaten, nicht an der Erklaerung.
        with pytest.raises(ValidationFailedError) as fehler:
            svc._release_acceptance(str(annahme["id"]), "final", False, True, "test", commit=False)
        assert "Abrechnung gesperrt" not in str(fehler.value)
        db.rollback()


def _pdf(text_: str, seiten: int = 1) -> bytes:
    from io import BytesIO

    from reportlab.pdfgen import canvas

    stream = BytesIO()
    leinwand = canvas.Canvas(stream)
    for nr in range(seiten):
        leinwand.drawString(72, 760, f"{text_} Seite {nr + 1}")
        leinwand.showPage()
    leinwand.save()
    return stream.getvalue()


def test_originalschreiben_des_mandanten_haengt_am_vordruck_und_gehoert_zur_fassung(welt):
    """Entscheidung 27.12.2026: das eigene Schreiben des Mandanten folgt dem vorbefuellten Vordruck; keine
    Formularfelder. Ein neues Schreiben ist eine neue Fassung; ohne neues Schreiben haengt nichts mehr an."""
    from io import BytesIO

    from pypdf import PdfReader

    original = _pdf("Schreiben des Landhandels", seiten=2)
    art = welt["art"](welt["a"], vordruck="sortenschutz", original=base64.b64encode(original).decode())
    assert art["hat_original"] is True
    assert art["original_dateiname"] == "Erklaerung_zum_angelieferten_Erntegut_Sortenschutz_Fassung_1_Original.pdf"

    intern = welt["intern"].get(f"/api/v1/kundenerklaerungen/arten/{art['id']}/original", headers=welt["kopf"](welt["a"]))
    assert intern.status_code == 200 and base64.b64decode(intern.json()["pdf"]) == original
    fremd = welt["intern"].get(f"/api/v1/kundenerklaerungen/arten/{art['id']}/original", headers=welt["kopf"](welt["b"]))
    assert fremd.status_code == 404

    vordruck = welt["als"](welt["a"], "hof-1").get("/api/v1/portal/erklaerungen/sortenschutz/vordruck")
    assert vordruck.status_code == 200, vordruck.text
    leser = PdfReader(BytesIO(base64.b64decode(vordruck.json()["pdf"])))
    assert len(leser.pages) == 3  # eigener Vordruck + zwei Seiten Original
    assert "Schreiben des Landhandels Seite 2" in leser.pages[-1].extract_text()
    assert "Dahinter folgt das Schreiben" in leser.pages[0].extract_text()

    neu = welt["art"](welt["a"], vordruck="sortenschutz", wortlaut=WORTLAUT + " Fassung zwei.")
    assert (neu["fassung"], neu["hat_original"]) == (2, False)
    ohne = welt["als"](welt["a"], "hof-1").get("/api/v1/portal/erklaerungen/sortenschutz/vordruck")
    assert len(PdfReader(BytesIO(base64.b64decode(ohne.json()["pdf"]))).pages) == 1

    for kaputt in (base64.b64encode(b"kein pdf").decode(), base64.b64encode(b"%PDF-1.4 kaputt").decode(), "@@"):
        antwort = welt["intern"].post("/api/v1/kundenerklaerungen/arten", headers=welt["kopf"](welt["a"]),
                                      json={"vordruck": "qualitaet", "wortlaut": WORTLAUT, "original": kaputt})
        assert antwort.status_code in (409, 422), antwort.text
    with SessionLocal() as db:
        with pytest.raises(DBAPIError, match="unveraenderlich"):
            db.execute(text("UPDATE domain_portal.erklaerungsarten SET original_dateiname = 'x.pdf' WHERE id = :i"),
                       {"i": art["id"]})
        db.rollback()
