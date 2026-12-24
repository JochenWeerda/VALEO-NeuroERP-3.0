"""Unterlagen der Kundenakte: ablegen, ansehen, entfernen (M4 CRM-Paritaet, 24.12.2026).

Gegen den Pruefstand: die Datei bleibt unveraendert (Pruefsumme, Trigger), Entfernen blendet nur aus und haelt fest,
wer warum; ein fremder Mandant sieht und erreicht nichts.
"""
from __future__ import annotations

import base64
import hashlib
import uuid

import pytest

from test_kunden_stamm_pflege import client, stamm  # noqa: F401 - Fixtures

pytestmark = pytest.mark.integration

PDF = b"%PDF-1.4\n% Pachtvertrag Musterhof\n%%EOF\n"


def _kopf(mandant: str) -> dict:
    return {"X-Tenant-Id": mandant, "Authorization": "Bearer dev-token"}


def _ablegen(client, stamm, inhalt: bytes = PDF, **rumpf):  # noqa: F811
    daten = {"art": "vertrag", "bezeichnung": "Pachtvertrag 2027", "inhalt": base64.b64encode(inhalt).decode(), **rumpf}
    return client.post(f"/api/v1/crm/customers/{stamm['kunde']}/unterlagen", json=daten, headers=_kopf(stamm["mandant"]))


def test_ablegen_ansehen_entfernen(client, stamm):  # noqa: F811
    from sqlalchemy import text

    neu = _ablegen(client, stamm, dateiname="../pacht vertrag.PDF")
    assert neu.status_code == 201, neu.text
    zeile = neu.json()
    assert zeile["art_anzeige"] == "Vertrag" and zeile["dateiname"] == "pacht vertrag.pdf"
    assert zeile["sha256"] == hashlib.sha256(PDF).hexdigest() and zeile["angelegt_von"]

    liste = client.get(f"/api/v1/crm/customers/{stamm['kunde']}/unterlagen", headers=_kopf(stamm["mandant"]))
    assert [z["id"] for z in liste.json()] == [zeile["id"]]

    ansicht = client.get(f"/api/v1/crm/kunden-unterlagen/{zeile['id']}/inhalt", headers=_kopf(stamm["mandant"]))
    assert ansicht.status_code == 200, ansicht.text
    assert base64.b64decode(ansicht.json()["pdf"]) == PDF and ansicht.json()["dateiname"] == "pacht vertrag.pdf"

    # Dieselbe Datei liegt je Kunde nur einmal aktiv.
    assert _ablegen(client, stamm).status_code == 409

    weg = client.post(f"/api/v1/crm/kunden-unterlagen/{zeile['id']}/actions/entfernen",
                      json={"grund": "Doppelt abgelegt"}, headers=_kopf(stamm["mandant"]))
    assert weg.status_code == 200, weg.text
    assert client.get(f"/api/v1/crm/customers/{stamm['kunde']}/unterlagen", headers=_kopf(stamm["mandant"])).json() == []
    assert client.get(f"/api/v1/crm/kunden-unterlagen/{zeile['id']}/inhalt",
                      headers=_kopf(stamm["mandant"])).status_code == 404
    assert client.post(f"/api/v1/crm/kunden-unterlagen/{zeile['id']}/actions/entfernen", json={"grund": "nochmal"},
                       headers=_kopf(stamm["mandant"])).status_code == 404

    # Aufbewahrt, nicht geloescht: Inhalt und Vermerk liegen weiter in der Datenbank.
    with stamm["engine"].connect() as v:
        rest = v.execute(text("SELECT inhalt, entfernt_von, entfernt_grund FROM domain_crm.kunden_unterlagen "
                              "WHERE id = :id"), {"id": zeile["id"]}).one()
    assert bytes(rest[0]) == PDF and rest[1] and rest[2] == "Doppelt abgelegt"
    # Nach dem Entfernen darf dieselbe Datei erneut abgelegt werden.
    assert _ablegen(client, stamm).status_code == 201


def test_nur_pdf_und_bekannte_kunden(client, stamm):  # noqa: F811
    assert _ablegen(client, stamm, inhalt=b"GIF89a-kein-pdf").status_code == 409
    assert _ablegen(client, stamm, bezeichnung="   ").status_code in (409, 422)
    fremd = client.post(f"/api/v1/crm/customers/{uuid.uuid4()}/unterlagen", headers=_kopf(stamm["mandant"]),
                        json={"art": "vertrag", "bezeichnung": "X", "inhalt": base64.b64encode(PDF + b"x").decode()})
    assert fremd.status_code == 404


def test_fremder_mandant_sieht_und_erreicht_nichts(client, stamm):  # noqa: F811
    zeile = _ablegen(client, stamm, inhalt=PDF + b"% fremd\n", art="nachweis", bezeichnung="Nachweis").json()
    andere = str(uuid.uuid4())
    liste = client.get(f"/api/v1/crm/customers/{stamm['kunde']}/unterlagen", headers=_kopf(andere))
    assert liste.status_code >= 400 or liste.json() == []
    assert client.get(f"/api/v1/crm/kunden-unterlagen/{zeile['id']}/inhalt", headers=_kopf(andere)).status_code >= 400
    assert client.post(f"/api/v1/crm/kunden-unterlagen/{zeile['id']}/actions/entfernen", json={"grund": "x"},
                       headers=_kopf(andere)).status_code >= 400
    eigene = client.get(f"/api/v1/crm/customers/{stamm['kunde']}/unterlagen", headers=_kopf(stamm["mandant"])).json()
    assert zeile["id"] in [z["id"] for z in eigene]


def test_inhalt_ist_in_der_datenbank_unveraenderlich(stamm):  # noqa: F811
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    from app.services import kunden_unterlagen

    from sqlalchemy.orm import Session

    with stamm["engine"].connect() as v:
        with Session(bind=v) as db:
            zeile = kunden_unterlagen.ablegen(db, stamm["mandant"], stamm["kunde"], "pruefer", art="sonstiges",
                                              bezeichnung="Trigger", inhalt=PDF + b"% trigger\n")
            with pytest.raises(DBAPIError, match="unveraenderlich"):
                db.execute(text("UPDATE domain_crm.kunden_unterlagen SET inhalt = :neu WHERE id = :id"),
                           {"neu": PDF + b"% manipuliert\n", "id": zeile["id"]})
            db.rollback()
