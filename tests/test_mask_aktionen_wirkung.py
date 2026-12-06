"""Mask-Aktionen melden nur Erfolg, wenn etwas geschehen ist.

Bis zum 07.10.2026 schrieb keine der neun ``execute``-Funktionen in
``mask_actions.py`` fachlich: Sie bauten ein Ergebnis-Dict, schrieben Audit und
Outbox und antworteten ``success: true``. Das Ereignis
``finance.payment_run.approved`` speiste die Projektion ``payment_run_cockpit`` —
ein nicht freigegebener Zahlungslauf erschien im Lesemodell als freigegeben.

Was diese Vertraege festhalten:

* Eine Aktion mit Fachweg **delegiert** an ihn. Mutation, Audit und Ereignis
  entstehen in **einem** Commit; scheitert der Fachweg, entsteht nichts davon, und
  die Antwort nennt den fachlichen Grund.
* ``dryRun`` prueft gegen die Datenbank (Objekt da, Zustand passt) und schreibt
  nichts.
* Eine Aktion **ohne** Fachweg hat keinen Endpunkt, sondern einen ``stubReason``
  — die Maske sagt "nicht verfuegbar" statt "erledigt".

Geprueft gegen die gemeinsame, vorhandene Pruefstand-Datenbank.
"""

from __future__ import annotations

import os
import uuid
from datetime import date, timedelta

import pytest
from fastapi import Request  # Modulebene: FastAPI loest die Annotation hier auf

pytestmark = pytest.mark.integration

DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    os.environ.get("DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe"),
)
os.environ.setdefault("DATABASE_URL", DB_URL)
os.environ.setdefault("API_DEV_TOKEN", "dev-token")

HAUS_A = f"mak-a-{uuid.uuid4().hex[:6]}"
HAUS_B = f"mak-b-{uuid.uuid4().hex[:6]}"
PRUEFER = f"pruefer-{uuid.uuid4().hex[:8]}"

ZAHLUNGSLAUF = "/api/v1/finance/payment-runs/{}/actions/freigeben"
REKLAMATION = "/api/v1/reklamationen/{}/actions/abschliessen"
MAHNEN = "/api/v1/finance/open-items/{}/actions/mahnen"
AP_FREIGABE = "/api/v1/finance/ap/invoices/{}/actions/freigeben"

#: Nach expliziter User-Entscheidung implementierte Fachwege.
NEUE_FACHWEGE = {
    "/api/v1/crm/leads/{entity_id}/actions/qualifizieren": "crm/lead",
    "/api/v1/agrar/settlements/{entity_id}/actions/drucken": "agrar/harvest-settlement",
}


@pytest.fixture(scope="module")
def engine():
    from sqlalchemy import create_engine, text

    try:
        motor = create_engine(DB_URL)
        with motor.connect() as conn:
            conn.execute(text("SELECT 1 FROM domain_crm.crm_action_audit_log LIMIT 0"))
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    return motor


def aufraeumen(engine):
    from sqlalchemy import text

    with engine.begin() as v:
        for tabelle in (
            "domain_crm.crm_action_audit_log",
            "public.outbox_events",
            "domain_audit.attestations",
            "domain_erp.payment_runs",
            "domain_ops.reklamationen",
            "domain_erp.dunning_notices",
            "domain_erp.offene_posten",
        ):
            v.execute(text(f"DELETE FROM {tabelle} WHERE tenant_id = ANY(:h)"), {"h": [HAUS_A, HAUS_B]})  # nosec B608


@pytest.fixture(scope="module", autouse=True)
def haeuser(engine):
    from sqlalchemy import text

    with engine.begin() as v:
        for haus in (HAUS_A, HAUS_B):
            v.execute(
                text("INSERT INTO domain_shared.tenants (id, name) VALUES (:id, :n) ON CONFLICT (id) DO NOTHING"),
                {"id": haus, "n": f"Pruefbetrieb {haus}"},
            )
            # Mahnen braucht hinterlegte Mahnregeln (seit 23.11.2026 keine Vorgaberegeln mehr).
            v.execute(
                text("INSERT INTO domain_erp.dunning_rules (id, tenant_id, level, days_overdue_min, fee_amount, "
                     "interest_rate, payment_deadline_days, block_customer, active) "
                     "SELECT gen_random_uuid()::text, :h, s, 1, 5 * s, 0, 14, false, true FROM generate_series(1, 3) s "
                     "WHERE NOT EXISTS (SELECT 1 FROM domain_erp.dunning_rules WHERE tenant_id = :h)"),
                {"h": haus},
            )
        # Seit AUDIT-IDENTITY-INTEGRITY braucht eine Attestierung eine eindeutige lokale Nutzerzuordnung der
        # geprueften Identitaet im Mandanten; der gemeinsame Testnutzer ``dev`` gehoert keinem Testhaus.
        v.execute(
            text("INSERT INTO domain_shared.users (id, keycloak_id, username, email, tenant_id, is_active) "
                 "VALUES (:id, :id, :id, :mail, :t, TRUE) ON CONFLICT DO NOTHING"),
            {"id": PRUEFER, "mail": f"{PRUEFER}@pruefstand.invalid", "t": HAUS_A},
        )
    yield
    aufraeumen(engine)
    with engine.begin() as v:
        v.execute(text("DELETE FROM domain_erp.dunning_rules WHERE tenant_id = ANY(:h)"), {"h": [HAUS_A, HAUS_B]})
        v.execute(text("DELETE FROM domain_shared.users WHERE id = :id"), {"id": PRUEFER})
        v.execute(text("DELETE FROM domain_shared.tenants WHERE id = ANY(:h)"), {"h": [HAUS_A, HAUS_B]})


@pytest.fixture(autouse=True)
def leer(engine):
    aufraeumen(engine)
    yield


@pytest.fixture(autouse=True)
def gepruefte_person():
    """Nach ``tests/conftest.py`` (Identitaet ``dev``): eine Person mit lokalem Nutzer im Testhaus A."""
    from app.auth.deps import get_current_user
    from app.core.security import require_bearer_token
    from app.main import app
    from testgrenze import mandant_aus_kopf

    def geprueft(request: Request) -> str:
        tenant = mandant_aus_kopf(request)
        request.state.tenant_id = tenant
        request.state.tenant_verified = True
        request.state.token_claims = {"sub": PRUEFER, "iss": "https://pruefstand.invalid/realms/valeo", "tenant_id": tenant,
                                      "roles": ["admin"]}
        return "pruefstand"

    app.dependency_overrides[require_bearer_token] = geprueft
    app.dependency_overrides[get_current_user] = lambda: {"sub": PRUEFER, "name": PRUEFER, "roles": ["admin"]}
    yield


@pytest.fixture(scope="module")
def client(engine):
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app, raise_server_exceptions=False)


def kopf(haus: str) -> dict[str, str]:
    return {"X-Tenant-ID": haus, "Authorization": "Bearer dev-token"}


def wert(engine, sql: str, **parameter):
    from sqlalchemy import text

    with engine.connect() as v:
        return v.execute(text(sql), parameter).scalar()


def spuren(engine, haus: str, aktion: str) -> tuple[int, int]:
    """Audit-Zeilen und Ereignisse dieser Aktion im Mandanten."""
    audit = wert(
        engine,
        "SELECT COUNT(*) FROM domain_crm.crm_action_audit_log WHERE tenant_id = :h AND action_key = :a",
        h=haus, a=aktion,
    )
    ereignisse = wert(
        engine,
        "SELECT COUNT(*) FROM public.outbox_events WHERE tenant_id = :h AND payload LIKE :a",
        h=haus, a=f'%"action_key": "{aktion}"%',
    )
    return audit, ereignisse


def zahlungslauf(engine, haus: str, status: str = "draft") -> str:
    from sqlalchemy import text

    kennung = str(uuid.uuid4())
    with engine.begin() as v:
        v.execute(
            text(
                "INSERT INTO domain_erp.payment_runs (id, tenant_id, run_number, execution_date, "
                " initiator_name, initiator_iban, status, created_by) "
                "VALUES (:id, :h, :nr, :d, 'Pruefbetrieb', 'DE02120300000000202051', :s, 'maker')"
            ),
            {"id": kennung, "h": haus, "nr": f"ZL-{kennung[:8]}", "d": date.today(), "s": status},
        )
    return kennung


def reklamation(engine, haus: str, status: str = "anerkannt") -> str:
    from sqlalchemy import text

    kennung = f"REK-{uuid.uuid4().hex[:10]}"
    with engine.begin() as v:
        v.execute(
            text(
                "INSERT INTO domain_ops.reklamationen (id, reklamation_id, reklamation_nr, tenant_id, "
                " lieferant_id, typ, zustaendiger, frist_datum, status) "
                "VALUES (:id, :rid, :nr, :h, 'L-1', 'qualitaet', 'Pruefer', :d, :s)"
            ),
            {"id": str(uuid.uuid4()), "rid": kennung, "nr": kennung, "h": haus, "d": date.today(), "s": status},
        )
    return kennung


def offener_posten(engine, haus: str, rechnungsnr: str | None = "RE-1", ueberfaellig_tage: int = 0) -> str:
    from sqlalchemy import text

    kennung = str(uuid.uuid4())
    with engine.begin() as v:
        v.execute(
            text(
                "INSERT INTO domain_erp.offene_posten (id, tenant_id, rechnungsnr, datum, faelligkeit, betrag, offen, konto_typ, op_status) "
                "VALUES (:id, :h, :nr, :d, :d, 100, 100, 'debitoren', 'offen')"
            ),
            {"id": kennung, "h": haus, "nr": rechnungsnr if rechnungsnr else "",
             "d": date.today() - timedelta(days=ueberfaellig_tage)},
        )
    return kennung


# ── 1. Zahlungslauf freigeben ───────────────────────────────────────────────


class TestZahlungslauf:
    def test_freigabe_aendert_den_lauf_und_hinterlaesst_spuren(self, client, engine):
        lauf = zahlungslauf(engine, HAUS_A)
        antwort = client.post(
            ZAHLUNGSLAUF.format(lauf),
            json={"_mode": "execute", "_auditReason": "Vier-Augen geprueft", "freigegeben_von": "Kasse"},
            headers=kopf(HAUS_A),
        ).json()
        assert antwort["success"] is True, antwort
        assert wert(engine, "SELECT status FROM domain_erp.payment_runs WHERE id = :i", i=lauf) == "approved"
        # Freigeber ist der angemeldete Nutzer (Dev-Token), nicht "freigegeben_von" im Rumpf.
        assert wert(engine, "SELECT approved_by FROM domain_erp.payment_runs WHERE id = :i", i=lauf) == PRUEFER
        assert spuren(engine, HAUS_A, "freigeben") == (1, 1)

    def test_ein_freigegebener_lauf_wird_nicht_nochmals_freigegeben(self, client, engine):
        lauf = zahlungslauf(engine, HAUS_A, status="approved")
        antwort = client.post(
            ZAHLUNGSLAUF.format(lauf), json={"_mode": "execute", "_auditReason": "x"}, headers=kopf(HAUS_A)
        ).json()
        assert antwort["success"] is False
        # Der fachliche Grund, nicht "Aktion konnte nicht gespeichert werden".
        assert "cannot be approved" in antwort["error"] or "nicht" in antwort["error"]
        assert spuren(engine, HAUS_A, "freigeben") == (0, 0)

    def test_ohne_begruendung_geschieht_nichts(self, client, engine):
        lauf = zahlungslauf(engine, HAUS_A)
        antwort = client.post(ZAHLUNGSLAUF.format(lauf), json={"_mode": "execute"}, headers=kopf(HAUS_A)).json()
        assert antwort["success"] is False
        assert wert(engine, "SELECT status FROM domain_erp.payment_runs WHERE id = :i", i=lauf) == "draft"
        assert spuren(engine, HAUS_A, "freigeben") == (0, 0)

    def test_ein_fremder_mandant_gibt_nichts_frei(self, client, engine):
        lauf = zahlungslauf(engine, HAUS_A)
        antwort = client.post(
            ZAHLUNGSLAUF.format(lauf), json={"_mode": "execute", "_auditReason": "x"}, headers=kopf(HAUS_B)
        ).json()
        assert antwort["success"] is False
        assert wert(engine, "SELECT status FROM domain_erp.payment_runs WHERE id = :i", i=lauf) == "draft"
        assert spuren(engine, HAUS_B, "freigeben") == (0, 0)

    def test_trockenlauf_prueft_und_schreibt_nichts(self, client, engine):
        lauf = zahlungslauf(engine, HAUS_A)
        gut = client.post(ZAHLUNGSLAUF.format(lauf), json={"_mode": "dryRun"}, headers=kopf(HAUS_A)).json()
        assert gut["success"] is True, gut
        fehlt = client.post(
            ZAHLUNGSLAUF.format(str(uuid.uuid4())), json={"_mode": "dryRun"}, headers=kopf(HAUS_A)
        ).json()
        # Vorher meldete der Trockenlauf "Validierung erfolgreich" auch fuer einen
        # Lauf, den es nicht gibt.
        assert fehlt["success"] is False
        assert wert(engine, "SELECT status FROM domain_erp.payment_runs WHERE id = :i", i=lauf) == "draft"
        assert spuren(engine, HAUS_A, "freigeben") == (0, 0)


    def test_fachcommit_mit_spaeterer_ablehnung_rollt_die_ganze_einheit_zurueck(self, engine):
        import asyncio
        from fastapi import HTTPException
        from sqlalchemy.orm import Session
        from app.api.v1.endpoints.payment_runs import approve_payment_run, ApprovePaymentRunRequest
        from app.services.mask_action_runtime_service import run_delegated_mask_action

        lauf = zahlungslauf(engine, HAUS_A)

        async def check(session, payload, entity_id, tenant):
            return []

        async def delegate(session, payload, entity_id, tenant):
            await approve_payment_run(entity_id, ApprovePaymentRunRequest(),
                tenant_id=tenant, db=session, user={"sub": "dev", "roles": ["FINANCE_ADMIN"]})
            raise HTTPException(409, "Abnahme: Ablehnung nach echtem Fachcommit")

        with Session(engine) as db:
            result = asyncio.run(run_delegated_mask_action(db, action_key="freigeben",
                entity_type="payment_run", entity_id=lauf, tenant_id=HAUS_A,
                body={"_mode": "execute", "_auditReason": "Atomizitaetsabnahme"},
                check_fn=check, delegate_fn=delegate,
                outbox_event_type="finance.payment_run.approved", require_audit_reason=True))
        assert result.success is False
        assert result.error == "Abnahme: Ablehnung nach echtem Fachcommit"
        assert result.auditEntryId is None and result.outboxEventId is None
        assert wert(engine, "SELECT status FROM domain_erp.payment_runs WHERE id = :i", i=lauf) == "draft"
        assert wert(engine, "SELECT approved_by FROM domain_erp.payment_runs WHERE id = :i", i=lauf) is None
        assert spuren(engine, HAUS_A, "freigeben") == (0, 0)


# ── 2. Lieferschein drucken: seit BELEG-052 Belegdruck mit Druckvermerk (test_belegdruck_druckvermerk) ──


# ── 3. Reklamation abschliessen ─────────────────────────────────────────────


class TestReklamation:
    def test_abschluss_setzt_den_status(self, client, engine):
        rek = reklamation(engine, HAUS_A, status="anerkannt")
        antwort = client.post(REKLAMATION.format(rek), json={"_mode": "execute"}, headers=kopf(HAUS_A)).json()
        assert antwort["success"] is True, antwort
        assert wert(engine, "SELECT status FROM domain_ops.reklamationen WHERE reklamation_id = :i", i=rek) == "geschlossen"
        assert spuren(engine, HAUS_A, "abschliessen") == (1, 1)

    def test_die_zustandsmaschine_gilt(self, client, engine):
        # Eine offene Reklamation ist nicht geprueft — sie darf nicht geschlossen werden.
        rek = reklamation(engine, HAUS_A, status="offen")
        antwort = client.post(REKLAMATION.format(rek), json={"_mode": "execute"}, headers=kopf(HAUS_A)).json()
        assert antwort["success"] is False
        assert "Erlaubt" in antwort["error"]
        assert wert(engine, "SELECT status FROM domain_ops.reklamationen WHERE reklamation_id = :i", i=rek) == "offen"
        assert spuren(engine, HAUS_A, "abschliessen") == (0, 0)

    def test_trockenlauf_kennt_die_zustandsmaschine(self, client, engine):
        rek = reklamation(engine, HAUS_A, status="offen")
        antwort = client.post(REKLAMATION.format(rek), json={"_mode": "dryRun"}, headers=kopf(HAUS_A)).json()
        assert antwort["success"] is False


# ── 3b. Mahnen und Eingangsrechnung ─────────────────────────────────────────


class TestMahnen:
    def test_mahnen_erzeugt_eine_mahnung_und_setzt_die_stufe_am_posten(self, client, engine):
        # Seit 23.11.2026 der eine Mahnweg: Mahnung (dunning_notices) und Stufe am Posten, kein eigener Verlauf.
        nummer = f"RE-{uuid.uuid4().hex[:8]}"
        posten = offener_posten(engine, HAUS_A, nummer, ueberfaellig_tage=20)
        antwort = client.post(MAHNEN.format(posten), json={"_mode": "execute"}, headers=kopf(HAUS_A)).json()
        assert antwort["success"] is True, antwort
        assert wert(engine, "SELECT COUNT(*) FROM domain_erp.dunning_notices WHERE tenant_id = :h AND op_id = :p",
                    h=HAUS_A, p=posten) == 1
        assert wert(engine, "SELECT dunning_level FROM domain_erp.offene_posten WHERE id = :p", p=posten) == 1
        assert spuren(engine, HAUS_A, "mahnen") == (1, 1)

    def test_zweites_mahnen_in_der_frist_wird_abgelehnt(self, client, engine):
        posten = offener_posten(engine, HAUS_A, f"RE-{uuid.uuid4().hex[:8]}", ueberfaellig_tage=20)
        assert client.post(MAHNEN.format(posten), json={"_mode": "execute"}, headers=kopf(HAUS_A)).json()["success"]
        zweite = client.post(MAHNEN.format(posten), json={"_mode": "execute"}, headers=kopf(HAUS_A)).json()
        assert zweite["success"] is False
        assert "Zahlungsfrist" in str(zweite.get("error"))
        assert wert(engine, "SELECT COUNT(*) FROM domain_erp.dunning_notices WHERE op_id = :p", p=posten) == 1
        assert wert(engine, "SELECT dunning_level FROM domain_erp.offene_posten WHERE id = :p", p=posten) == 1

    def test_nicht_ueberfaelliger_posten_wird_nicht_gemahnt(self, client, engine):
        posten = offener_posten(engine, HAUS_A, f"RE-{uuid.uuid4().hex[:8]}")
        antwort = client.post(MAHNEN.format(posten), json={"_mode": "execute"}, headers=kopf(HAUS_A)).json()
        assert antwort["success"] is False
        assert wert(engine, "SELECT COUNT(*) FROM domain_erp.dunning_notices WHERE op_id = :p", p=posten) == 0

    def test_fremder_posten_wird_nicht_gemahnt(self, client, engine):
        posten = offener_posten(engine, HAUS_A, f"RE-{uuid.uuid4().hex[:8]}", ueberfaellig_tage=20)
        antwort = client.post(MAHNEN.format(posten), json={"_mode": "execute"}, headers=kopf(HAUS_B)).json()
        assert antwort["success"] is False
        assert spuren(engine, HAUS_B, "mahnen") == (0, 0)
        assert wert(engine, "SELECT COUNT(*) FROM domain_erp.dunning_notices WHERE op_id = :p", p=posten) == 0


class TestEingangsrechnung:
    def test_unbekannte_rechnung_wird_nicht_freigegeben(self, client, engine):
        antwort = client.post(
            AP_FREIGABE.format(str(uuid.uuid4())), json={"_mode": "execute"}, headers=kopf(HAUS_A)
        ).json()
        # Vorher: "Eingangsrechnung freigegeben." fuer eine Rechnung, die es nicht gibt.
        assert antwort["success"] is False
        assert spuren(engine, HAUS_A, "freigeben") == (0, 0)


# ── 4. Keine Aktion ohne Fachweg ────────────────────────────────────────────


class TestNeueFachwege:
    @pytest.mark.parametrize("pfad", sorted(NEUE_FACHWEGE))
    def test_genau_ein_echter_endpunkt(self, pfad):
        from app.main import app

        treffer = [r for r in app.routes if getattr(r, "path", "") == pfad]
        assert len(treffer) == 1, f"{pfad} muss genau einmal montiert sein"

    @pytest.mark.parametrize("pfad,screen_id", sorted(NEUE_FACHWEGE.items()))
    def test_die_maske_deklariert_den_echten_fachweg(self, pfad, screen_id):
        from app.core.screen_definitions import get_screen_definition

        sd = get_screen_definition(screen_id)
        endpunkte = [a.get("commandEndpoint") for a in sd.get("actions", [])]
        assert pfad in endpunkte
        aktion = pfad.rsplit("/", 1)[-1]
        eintrag = next(a for a in sd["actions"] if a["key"] == aktion)
        assert not eintrag.get("stubReason"), f"{screen_id}/{aktion}: echter Fachweg darf kein Stub sein"


class TestNeueBestellung:
    def test_ein_sprung_statt_eines_vorgetaeuschten_befehls(self):
        from app.core.screen_definitions import get_screen_definition
        from app.main import app

        aktion = next(
            a for a in get_screen_definition("einkauf/supplier")["actions"] if a["key"] == "neue_bestellung"
        )
        assert aktion.get("navigationRoute") == "/einkauf/bestellungen/neu"
        assert "commandEndpoint" not in aktion
        pfad = "/api/v1/einkauf/lieferanten/{entity_id}/actions/neue_bestellung"
        assert [r for r in app.routes if getattr(r, "path", "") == pfad] == []


# ── 5. Statisch: jeder Endpunkt einer Maske existiert ───────────────────────


class TestStatisch:
    def test_jeder_command_endpoint_ist_montiert(self):
        import re

        from app.core.screen_definitions import SCREEN_DEFINITION_BUILDERS, get_screen_definition
        from app.main import app
        from main import app as produktion

        # Ein Routen-Parameter passt auf jedes Segment: `/actions/{action_key}`
        # bedient `/actions/approve`. Montiert ist, was app.main oder die Produktions-App main:app bedient
        # (main:app haengt zusaetzlich z. B. app/crm/router.py ein).
        muster = [
            re.compile("^" + re.sub(r"\\{[^}]+\\}", "[^/]+", re.escape(r.path)) + "$")
            for r in [*app.routes, *produktion.routes]
            if hasattr(r, "path") and getattr(r, "methods", None)
        ]
        fehlend = []
        for screen_id in SCREEN_DEFINITION_BUILDERS:
            for aktion in get_screen_definition(screen_id).get("actions", []):
                ziel = aktion.get("commandEndpoint")
                if not ziel:
                    continue
                konkret = re.sub(r"\{[^}]+\}", "X", ziel.split("?", 1)[0])
                if not any(m.match(konkret) for m in muster):
                    fehlend.append(f"{screen_id}/{aktion['key']}: {ziel}")
        assert fehlend == []

    def test_kein_handler_meldet_erfolg_ohne_fachaufruf(self):
        from pathlib import Path

        quelle = Path("app/api/v1/endpoints/mask_actions.py").read_text(encoding="utf-8")
        # Der alte Baustein baute nur ein Ergebnis-Dict.
        assert "_status_mutation" not in quelle
        # Jeder Weg ruft einen Fachaufruf: ueber run_delegated_mask_action oder - die Opportunity-Aktivitaet seit
        # Runtime46 - direkt den kanonischen Aktivitaetsdienst (eigene Transaktion mit Audit und Outbox).
        fachaufrufe = quelle.count("delegate_fn=") + quelle.count("run_in_threadpool(execute_activity,")
        assert fachaufrufe == quelle.count("@router.post(")

    def test_eingaben_brauchen_einen_befehl_und_gueltige_felder(self):
        from app.core.screen_governance import governance_errors

        from app.core.screen_definitions import get_screen_definition

        sd = get_screen_definition("crm/opportunity")
        assert governance_errors(sd) == []
        kaputt = dict(sd)
        kaputt["actions"] = [dict(a) for a in sd["actions"]]
        aktion = next(a for a in kaputt["actions"] if a["key"] == "create_activity")
        aktion.pop("commandEndpoint")
        aktion["inputFields"] = [{"key": "subject", "label": "Betreff", "type": "zauberfeld"},
                                 {"key": "subject", "label": "Doppelt", "type": "text"}]
        fehler = " | ".join(governance_errors(kaputt))
        assert "inputFields without commandEndpoint" in fehler
        assert "unknown component: zauberfeld" in fehler
        assert "input field is duplicated: subject" in fehler
