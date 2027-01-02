"""Dienstankuendigungen per Mail: Empfaenger je Mandant, Sammelmail, Versandnachweis.

Versendet wird echt bis an die ``smtplib``-Grenze (Plattformkonto); ``sende_mail`` wird nie ersetzt.
"""

from __future__ import annotations

import os
import uuid

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

import rls_domain_support as support
from app.api.v1.endpoints import dienst_ankuendigungen as wege, personal_lohnparameter
from app.auth.deps import get_current_user
from app.core.database import get_db
from app.core.screen_definitions import get_screen_definition
from app.core.tenant import get_tenant_id
from app.services import dienst_ankuendigung_versand as versand
from rls_domain_support import A, B, SYSTEM

DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe")
MANDANT = "00000000-0000-0000-0000-00000000a002"

ERFASSER = {"sub": "erfasser-1", "roles": ["admin"]}
PRUEFER = {"sub": "pruefer-2", "roles": ["admin"]}
LOHN = {"sub": "lohn-3", "roles": ["PERSONAL_BEARBEITEN"]}
FIBU_LESEN = {"sub": "fibu-4", "roles": ["FINANCE_LESEN"]}
OHNE = {"sub": "lager-5", "roles": ["LAGER_BEARBEITEN"]}
EMPFAENGER = "/api/v1/dienst-ankuendigungen/empfaenger"


@pytest.fixture
def db():
    from testgrenze import pruefstand_erlaubt

    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    try:
        yield s
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


@pytest.fixture
def client(db):
    app = FastAPI()
    for router in (wege.router, personal_lohnparameter.router):
        app.include_router(router, prefix="/api/v1")
    wer = {"nutzer": LOHN}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: wer["nutzer"]
    app.dependency_overrides[get_tenant_id] = lambda: MANDANT

    def als(nutzer: dict) -> TestClient:
        wer["nutzer"] = nutzer
        return TestClient(app)

    return als


class _Postausgang:
    def __init__(self):
        self.gesendet: list[dict] = []
        self.fehler: Exception | None = None
        self.bei_versand = None  # wird nach jeder angenommenen Nachricht aufgerufen


@pytest.fixture
def smtp(monkeypatch):
    import smtplib

    from app.core.config import settings

    ausgang = _Postausgang()

    class Server:
        def __init__(self, host, port, timeout=None):
            self.host = host

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def ehlo(self):
            return None

        def has_extn(self, name):
            return name == "starttls"

        def starttls(self):
            return None

        def login(self, _benutzer, _passwort):
            return None

        def send_message(self, nachricht):
            if ausgang.fehler is not None:
                raise ausgang.fehler
            ausgang.gesendet.append({"to": nachricht["To"], "betreff": nachricht["Subject"],
                                     "text": nachricht.get_content()})
            if ausgang.bei_versand is not None:
                ausgang.bei_versand(nachricht["To"])
            return {}

    monkeypatch.setattr(smtplib, "SMTP", Server)
    monkeypatch.setattr(settings, "EMAIL_SMTP_SERVER", "smtp.plattform.test")
    monkeypatch.setattr(settings, "EMAIL_SMTP_PORT", 587)
    monkeypatch.setattr(settings, "EMAIL_USERNAME", None)
    monkeypatch.setattr(settings, "EMAIL_FROM", "valeo@plattform.test")
    return ausgang


def _eintragen(client, email: str, funktion: str = "lohn", name: str | None = None) -> dict:
    antwort = client(LOHN).post(EMPFAENGER, json={"email": email, "funktion": funktion, "name": name})
    assert antwort.status_code == 201, antwort.text
    return antwort.json()


def _freigegeben(client, **werte) -> dict:
    daten = {"schluessel": "kv_additional_rate_avg", "wert": "0.0325", "gueltig_ab": "2027-09-01",
             "status": "enacted", "szenario": "verbindlich", "quelle_fundstelle": "BMG-Bekanntmachung (Test)"}
    daten.update(werte)
    zeile = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json=daten)
    assert zeile.status_code == 201, zeile.text
    frei = client(PRUEFER).post(f"/api/v1/personal/lohn/parameter/{zeile.json()['id']}/freigeben")
    assert frei.status_code == 200, frei.text
    return frei.json()


def _offen(db) -> int:
    return db.execute(sa.text("""
        SELECT count(*) FROM domain_shared.dienst_ankuendigungen a
         WHERE NOT EXISTS (SELECT 1 FROM domain_shared.dienst_ankuendigung_kenntnisnahmen k
                            WHERE k.ankuendigung_id = a.id AND k.tenant_id = :t)
    """), {"t": MANDANT}).scalar_one()


@pytest.mark.integration
def test_empfaenger_eintragen_beenden_und_rechte(client):
    lohn = _eintragen(client, "lohn@mandant.test", name="Lohnbuero")
    assert (lohn["stand"], lohn["funktion"], lohn["angelegt_von"]) == ("aktiv", "lohn", "lohn-3")
    doppelt = client(LOHN).post(EMPFAENGER, json={"email": "LOHN@mandant.test", "funktion": "steuerberater"})
    assert doppelt.status_code == 422 and "bereits" in doppelt.text
    for schlecht in ("ohne-at", "a@b", "a b@c.de"):
        assert client(LOHN).post(EMPFAENGER, json={"email": schlecht, "funktion": "lohn"}).status_code == 422
    assert client(FIBU_LESEN).get(EMPFAENGER).status_code == 200
    assert client(FIBU_LESEN).post(EMPFAENGER, json={"email": "x@y.de", "funktion": "lohn"}).status_code == 403
    assert client(OHNE).get(EMPFAENGER).status_code == 403

    beendet = client(LOHN).post(f"{EMPFAENGER}/{lohn['id']}/beenden")
    assert beendet.status_code == 200 and beendet.json()["stand"] == "beendet"
    nochmal = client(LOHN).post(f"{EMPFAENGER}/{lohn['id']}/beenden").json()
    assert nochmal["beendet_am"] == beendet.json()["beendet_am"], "zweites Beenden aendert nichts"
    assert client(LOHN).post(f"{EMPFAENGER}/{uuid.uuid4()}/beenden").status_code == 404
    # Nach dem Beenden darf dieselbe Adresse wieder eingetragen werden.
    assert _eintragen(client, "lohn@mandant.test")["stand"] == "aktiv"


@pytest.mark.integration
def test_sammelmail_je_empfaenger_genau_einmal(client, db, smtp):
    _eintragen(client, "lohn@mandant.test", "lohn")
    _eintragen(client, "kanzlei@steuer.test", "steuerberater", "Kanzlei Muster")
    offen = _offen(db)
    assert offen >= 4, "Startbestand: vier Aenderungen zum Jahreswechsel, beim neuen Mandanten nicht zur Kenntnis"

    assert versand.versende_mandant(db, MANDANT) == {"versendet": 2, "fehlgeschlagen": 0}
    an = {m["to"]: m for m in smtp.gesendet}
    assert set(an) == {"lohn@mandant.test", "kanzlei@steuer.test"}
    assert "zur Kenntnis nehmen" in an["lohn@mandant.test"]["text"]
    assert "Zur Information" in an["kanzlei@steuer.test"]["text"]
    assert "Guten Tag Kanzlei Muster" in an["kanzlei@steuer.test"]["text"]
    assert f"{offen} geänderte Lohnparameter" in an["lohn@mandant.test"]["betreff"]
    protokoll = client(FIBU_LESEN).get("/api/v1/dienst-ankuendigungen/versand").json()
    assert len(protokoll) == 2 * offen and {p["status"] for p in protokoll} == {"versendet"}
    assert all(p["message_id"] for p in protokoll)

    # Zweiter Lauf: nichts Neues, keine Mail.
    assert versand.versende_mandant(db, MANDANT) == {"versendet": 0, "fehlgeschlagen": 0}
    # Eine neue Aenderung geht allein an beide.
    smtp.gesendet.clear()
    _freigegeben(client)
    assert versand.versende_mandant(db, MANDANT)["versendet"] == 2
    assert all("1 geänderter Lohnparameter" in m["betreff"] for m in smtp.gesendet)
    assert all("kv_additional_rate_avg" in m["text"] for m in smtp.gesendet)


@pytest.mark.integration
def test_fehlschlag_ist_nachweis_ohne_serverinhalte_und_ruht_nach_max_versuchen(client, db, smtp, caplog):
    import smtplib

    _eintragen(client, "lohn@mandant.test")
    smtp.fehler = smtplib.SMTPResponseException(552, b"geheim@kunde.test: Postfach voll, Kennung xyz-123")
    for _ in range(versand.MAX_VERSUCHE):
        assert versand.versende_mandant(db, MANDANT) == {"versendet": 0, "fehlgeschlagen": 1}
    antwort = client(LOHN).get("/api/v1/dienst-ankuendigungen/versand")
    protokoll = antwort.json()
    assert {p["status"] for p in protokoll} == {"fehlgeschlagen"}
    assert {p["fehler"] for p in protokoll} == {"Mailserver hat abgelehnt (SMTP 552)"}
    assert all(p["message_id"] is None for p in protokoll)
    for geheim in ("geheim@kunde.test", "xyz-123"):
        assert geheim not in antwort.text and geheim not in caplog.text
    # Nach MAX_VERSUCHE ruht es - auch wenn der Server wieder annimmt, bis jemand eingreift.
    smtp.fehler = None
    assert versand.versende_mandant(db, MANDANT) == {"versendet": 0, "fehlgeschlagen": 0}
    assert smtp.gesendet == []


@pytest.mark.integration
def test_waehrend_des_laufs_beendeter_empfaenger_erhaelt_nichts(client, db, smtp):
    """Review Codex: die Empfaengerliste wurde vorab geladen; ein zwischenzeitlich Beendeter bekam trotzdem Post."""
    erster = _eintragen(client, "a-lohn@mandant.test")
    zweiter = _eintragen(client, "b-kanzlei@steuer.test", "steuerberater")

    def beende_den_zweiten(an: str):
        if an == erster["email"]:
            client(LOHN).post(f"{EMPFAENGER}/{zweiter['id']}/beenden")

    smtp.bei_versand = beende_den_zweiten
    assert versand.versende_mandant(db, MANDANT) == {"versendet": 1, "fehlgeschlagen": 0}
    assert [m["to"] for m in smtp.gesendet] == [erster["email"]]
    protokoll = client(LOHN).get("/api/v1/dienst-ankuendigungen/versand").json()
    assert {p["email"] for p in protokoll} == {erster["email"]}


@pytest.mark.integration
def test_scheitert_das_protokoll_nach_angenommener_mail_geht_sie_erneut_hinaus(client, db, smtp, monkeypatch):
    """Bewusst mindestens einmal: lieber eine doppelte Mitteilung als eine fehlende Pflichtinformation."""
    _eintragen(client, "lohn@mandant.test")
    echt = versand._protokollieren
    monkeypatch.setattr(versand, "_protokollieren", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db weg")))
    with pytest.raises(RuntimeError):
        versand.versende_mandant(db, MANDANT)
    db.rollback()
    assert len(smtp.gesendet) == 1
    monkeypatch.setattr(versand, "_protokollieren", echt)
    assert versand.versende_mandant(db, MANDANT) == {"versendet": 1, "fehlgeschlagen": 0}
    assert [m["to"] for m in smtp.gesendet] == ["lohn@mandant.test"] * 2


@pytest.mark.integration
def test_beendeter_empfaenger_erhaelt_nichts(client, db, smtp):
    e = _eintragen(client, "weg@mandant.test")
    client(LOHN).post(f"{EMPFAENGER}/{e['id']}/beenden")
    assert versand.versende_mandant(db, MANDANT) == {"versendet": 0, "fehlgeschlagen": 0}
    assert smtp.gesendet == []


@pytest.mark.integration
def test_versandnachweis_ist_unveraenderlich(client, db, smtp):
    _eintragen(client, "lohn@mandant.test")
    versand.versende_mandant(db, MANDANT)
    for sql in ("UPDATE domain_shared.dienst_ankuendigung_versand SET fehler = 'x' WHERE tenant_id = :t",
                "DELETE FROM domain_shared.dienst_ankuendigung_versand WHERE tenant_id = :t"):
        with pytest.raises(DBAPIError, match="Nachweise"):
            with db.begin_nested():
                db.execute(sa.text(sql), {"t": MANDANT})


@pytest.mark.integration
def test_zeitplaner_aufgabe_laeuft_je_mandant_und_meldet_summen(monkeypatch):
    gesehen: list[tuple[str, str | None]] = []
    from app.core import tenant_registry
    from app.core.tenant_context import current_tenant_or_none

    monkeypatch.setattr(tenant_registry, "active_tenant_ids", lambda _db: ["t-1", "t-2"])

    def mandant(_db, tenant_id):
        gesehen.append((tenant_id, current_tenant_or_none()))
        if tenant_id == "t-2":
            raise RuntimeError("kaputt")
        return {"versendet": 3, "fehlgeschlagen": 1}

    monkeypatch.setattr(versand, "versende_mandant", mandant)
    ergebnis = versand.execute_dienst_ankuendigungen_versand()
    assert gesehen == [("t-1", "t-1"), ("t-2", "t-2")]
    assert ergebnis == {"success": False, "versendet": 3, "fehlgeschlagen": 1, "mandanten_fehler": 1}


_EMPF = "domain_shared.dienst_ankuendigung_empfaenger"
_VERS = "domain_shared.dienst_ankuendigung_versand"


def _empf_werte() -> dict:
    return {"email": f"{uuid.uuid4().hex[:10]}@rls.test", "funktion": "lohn", "angelegt_von": "test", "aktiv": True,
            "beendet_am": None, "beendet_von": None}


@pytest.fixture(scope="module")
def rls_probe():
    with support.probe((_EMPF, _VERS)) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        ankuendigung = conn.execute(sa.text(
            "SELECT id FROM domain_shared.dienst_ankuendigungen ORDER BY veroeffentlicht_am LIMIT 1")).scalar_one()
        empf = {t: str(support.seed_row(conn, _EMPF, t, **_empf_werte())["id"]) for t in (A, B, SYSTEM)}
        vers = {t: str(support.seed_row(conn, _VERS, t, empfaenger_id=empf[t], ankuendigung_id=ankuendigung,
                                        status="versendet", message_id="<m@test>", fehler=None)["id"])
                for t in (A, B, SYSTEM)}
        support.as_app(conn)
        yield conn, empf, vers, ankuendigung


@pytest.mark.integration
def test_empfaenger_nur_im_eigenen_mandanten(rls_probe):
    conn, empf, _vers, _a = rls_probe
    support.assert_tenant_isolation(
        conn, _EMPF, empf[A], empf[B], empf[SYSTEM],
        new_row=lambda t: support.insert_row(conn, _EMPF, t, "id", **_empf_werte()), values=_empf_werte())


@pytest.mark.integration
def test_versandnachweis_nur_im_eigenen_mandanten(rls_probe):
    """Wie support.assert_tenant_isolation, ohne Aendern und Loeschen: der Versuch ist ein Nachweis."""
    conn, empf, vers, ankuendigung = rls_probe
    with support.tenant_scope(A, "test"):
        sichtbar = support.keys(conn, _VERS, "id")
        assert vers[A] in sichtbar and not sichtbar & {vers[B], vers[SYSTEM]}
        for fremd in (B, SYSTEM):
            assert "row-level security" in support.rejected_insert_with(
                conn, _VERS, fremd, "id", empfaenger_id=empf[fremd], ankuendigung_id=ankuendigung,
                status="fehlgeschlagen", message_id=None, fehler="x")
    assert not support.keys(conn, _VERS, "id")


@pytest.mark.unit
def test_masken_fuehren_eintragen_beenden_und_protokoll():
    import json

    empf = get_screen_definition("personal/dienst-ankuendigung-empfaenger")
    assert '"/api/v1/dienst-ankuendigungen/empfaenger"' in json.dumps(empf)
    beenden = {a["key"]: a for a in empf["tables"][0]["rowActions"]}["beenden"]
    assert beenden["commandEndpoint"] == "/api/v1/dienst-ankuendigungen/empfaenger/{entity_id}/beenden"
    assert beenden["forbiddenForAgents"] and beenden["visibleWhen"] == {"field": "stand", "values": ["aktiv"]}
    prot = get_screen_definition("personal/dienst-ankuendigung-versand")
    assert '"/api/v1/dienst-ankuendigungen/versand"' in json.dumps(prot)
