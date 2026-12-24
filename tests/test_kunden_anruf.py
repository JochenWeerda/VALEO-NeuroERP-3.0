"""Waehlen aus der Kundenakte mit Kontaktprotokoll (M4 CRM-Paritaet, 24.12.2026).

Gewaehlt wird nur eine beim Kunden hinterlegte Nummer; der Server protokolliert den Anruf als Aktivitaet "Anruf" und
gibt eine ``tel:``-Adresse zurueck, die die Maske an die Telefonie des Arbeitsplatzes (TAPI/Softphone) uebergibt.
"""
import asyncio

import pytest
from fastapi import HTTPException

from app.services import kunden_anruf

PROFIL = {"phone": "+49 (491) 123-45", "mobile": None}
KONTAKTE = [
    {"firstName": "Erika", "name": "Muster", "phone1": "0491 2", "phone2": "", "mobile": "0170 3"},
    {"firstName": "", "name": "Lager", "phone1": "+49 491 12345", "mobile": "kein Anschluss"},  # doppelt, unlesbar
]


def test_ziffern_lassen_nur_telefonnummern_durch():
    assert kunden_anruf.ziffern("+49 (491) 123-45") == "+4949112345"
    assert kunden_anruf.ziffern("0491/12.34") == "04911234"
    for keine in (None, "", "12", "abc", "0491 2;phone-context=x", "javascript:1", "+49" + "1" * 30):
        assert kunden_anruf.ziffern(keine) == ""


def test_waehlbare_nummern_in_fester_reihenfolge_ohne_doppelte():
    liste = kunden_anruf.nummern(PROFIL, KONTAKTE)
    assert [(n.bezeichnung, n.ziffern, n.kontakt) for n in liste] == [
        ("Zentrale", "+4949112345", ""),
        ("Erika Muster", "04912", "Erika Muster"),
        ("Erika Muster (Mobil)", "01703", "Erika Muster"),
    ]
    assert kunden_anruf.tel_uri(liste[0]) == "tel:+4949112345"
    assert kunden_anruf.betreff(liste[1]) == "Anruf an Erika Muster (0491 2)"


def test_waehlen_nimmt_nur_hinterlegte_nummern():
    liste = kunden_anruf.nummern(PROFIL, KONTAKTE)
    assert kunden_anruf.waehle(liste, None) == liste[0]
    assert kunden_anruf.waehle(liste, " 0170-3 ") == liste[2]
    assert kunden_anruf.waehle(liste, "0800 999") is None
    assert kunden_anruf.waehle(liste, "tel:0491") is None
    assert kunden_anruf.waehle([], None) is None


@pytest.fixture()
def akte(monkeypatch):
    """Endpunkt mit ersetzten Lesewegen; ``geschrieben`` sammelt die Aktivitaeten."""
    from app.api.v1.endpoints import crm_360, crm_360_reads
    from app.services import crm_activity_service, customer_master_profile_service

    geschrieben: list = []
    monkeypatch.setattr(crm_360, "_kunde_finden", lambda db, cid, tid: {
        "id": "K1", "name": "Testhof", "kunden_nr": "10001", "business_partner_id": None} if cid == "K1" else None)
    monkeypatch.setattr(customer_master_profile_service, "read_profile", lambda db, tid, cid: PROFIL)
    monkeypatch.setattr(crm_360_reads, "_fetch_customer_tab_items", lambda db, **kw: (len(KONTAKTE), KONTAKTE))

    def ausfuehren(db, tenant, action, command):
        geschrieben.append(command)
        return {"activity_id": "A1", "auditEntryId": "AU1"}

    monkeypatch.setattr(crm_activity_service, "execute_activity", ausfuehren)
    monkeypatch.setattr(crm_activity_service, "preview_activity", lambda db, t, a, c: {"title": c.title})

    def rufe(body, kunde="K1"):
        return asyncio.run(crm_360.anrufen_action(kunde, body, db=None, tenant_id="T"))

    rufe.geschrieben = geschrieben
    return rufe


def test_anruf_wird_protokolliert_und_liefert_die_waehladresse(akte):
    ergebnis = akte({"_idempotencyKey": "k-1", "nummer": "0170 3", "notiz": "Lieferfenster"})
    assert ergebnis.success and ergebnis.waehlUri == "tel:01703"
    assert ergebnis.affectedIds == ["A1"]
    (befehl,) = akte.geschrieben
    assert (befehl.type, befehl.status, befehl.customer_id) == ("call", "completed", "K1")
    assert befehl.title == "Anruf an Erika Muster (Mobil) (0170 3)"
    assert (befehl.contact_person, befehl.description, befehl.idempotency_key) == ("Erika Muster", "Lieferfenster",
                                                                                   "k-1")


def test_ohne_nummer_waehlt_die_zentrale_und_vorschau_schreibt_nichts(akte):
    vorschau = akte({"_mode": "dryRun"})
    assert vorschau.success and vorschau.waehlUri == "tel:+4949112345"
    assert vorschau.proposedChanges == [{"title": "Anruf an Zentrale (+49 (491) 123-45)"}]
    assert akte.geschrieben == []


def test_fremde_nummer_und_fremde_felder_werden_abgewiesen(akte):
    ergebnis = akte({"_idempotencyKey": "k-2", "nummer": "0900 123456"})
    assert not ergebnis.success and ergebnis.waehlUri is None
    assert ergebnis.validationErrors[0]["field"] == "nummer"
    assert akte.geschrieben == []
    with pytest.raises(HTTPException) as fehler:
        akte({"nummer": "0491 2", "customer_id": "fremd"})
    assert fehler.value.status_code == 422
    with pytest.raises(HTTPException) as fehler:
        akte({}, kunde="unbekannt")
    assert fehler.value.status_code == 404


def test_akte_bietet_anrufen_mit_protokoll_an():
    from app.core.screen_definitions import build_crm_customer_360_screen_definition

    definition = build_crm_customer_360_screen_definition()
    aktion = next(a for a in definition["actions"] if a["key"] == "anrufen")
    assert aktion["commandEndpoint"] == "/api/v1/crm/customers/{entity_id}/actions/anrufen"
    assert aktion["permission"] == "crm.activity.create" and aktion["requiresIdempotencyKey"]
    assert [f["key"] for f in aktion["inputFields"]] == ["nummer", "notiz"]
    assert not any(f.get("required") for f in aktion["inputFields"])
