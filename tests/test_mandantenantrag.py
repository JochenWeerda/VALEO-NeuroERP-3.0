"""Mandanten-Selbstanlage mit Freigabe durch eine Person (M8, 26.11.2026) - gegen den Pruefstand."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.exceptions import ConflictError, PermissionDeniedError, ValidationFailedError
from app.services import mandantenantrag

pytestmark = pytest.mark.integration


def _person(name, **claims):
    return SimpleNamespace(subject=name, claims={"identity_type": "human", "preferred_username": name} | claims)


@pytest.fixture
def domain():
    dom = f"antrag-{uuid.uuid4().hex[:10]}.example"
    yield dom
    with SessionLocal() as db:
        tids = [r[0] for r in db.execute(text(
            "SELECT angelegter_mandant FROM domain_shared.mandantenantraege WHERE domain = :d AND angelegter_mandant IS NOT NULL"),
            {"d": dom})]
        db.execute(text("DELETE FROM domain_shared.mandantenantraege WHERE domain = :d"), {"d": dom})
        for tid in tids:
            db.execute(text("DELETE FROM domain_shared.tenants WHERE id = :t"), {"t": tid})
        db.commit()


def _anlegen(db):
    def anlegen(werte):
        tid = str(uuid.uuid4())
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, domain, is_active, settings) "
                        "VALUES (:id, :n, :d, true, :s)"), {"id": tid, "n": werte["name"], "d": werte["domain"],
                                                            "s": werte["settings"]})
        db.commit()
        return {"id": tid}
    return anlegen


def test_antrag_und_freigabe_durch_zweite_person(domain):
    with SessionLocal() as db:
        antrag = mandantenantrag.beantrage(db, _person("interessent"), firmenname="Muster eG", domain=domain.upper(),
                                           kontakt_email="kontakt@muster.example")
        offen = [a["domain"] for a in mandantenantrag.offene(db)]
        ergebnis = mandantenantrag.entscheide(db, antrag["id"], _person("plattform"), erteilt=True,
                                              anlegen=_anlegen(db))
        name = db.execute(text("SELECT name FROM domain_shared.tenants WHERE id = :t"),
                          {"t": ergebnis["tenant_id"]}).scalar_one()
    assert antrag["domain"] == domain  # kleingeschrieben
    assert domain in offen
    assert ergebnis["status"] == "angelegt"
    assert name == "Muster eG"


def test_antragsteller_gibt_nicht_selbst_frei(domain):
    with SessionLocal() as db:
        antrag = mandantenantrag.beantrage(db, _person("interessent"), firmenname="Muster eG", domain=domain,
                                           kontakt_email="kontakt@muster.example")
        with pytest.raises(ConflictError, match="Vier-Augen"):
            mandantenantrag.entscheide(db, antrag["id"], _person("interessent"), erteilt=True, anlegen=_anlegen(db))


def test_agent_beantragt_und_entscheidet_nicht(domain):
    agent = _person("agent-x", actor_type="agent")
    with SessionLocal() as db:
        with pytest.raises(PermissionDeniedError):
            mandantenantrag.beantrage(db, agent, firmenname="Muster eG", domain=domain,
                                      kontakt_email="kontakt@muster.example")
        antrag = mandantenantrag.beantrage(db, _person("interessent"), firmenname="Muster eG", domain=domain,
                                           kontakt_email="kontakt@muster.example")
        with pytest.raises(PermissionDeniedError):
            mandantenantrag.entscheide(db, antrag["id"], agent, erteilt=True, anlegen=_anlegen(db))
        with pytest.raises(PermissionDeniedError):
            mandantenantrag.entscheide(db, antrag["id"], SimpleNamespace(subject="svc", claims={}), erteilt=True,
                                       anlegen=_anlegen(db))


def test_ablehnung_braucht_grund_und_ist_endgueltig(domain):
    with SessionLocal() as db:
        antrag = mandantenantrag.beantrage(db, _person("interessent"), firmenname="Muster eG", domain=domain,
                                           kontakt_email="kontakt@muster.example")
        with pytest.raises(ValidationFailedError, match="Grund"):
            mandantenantrag.entscheide(db, antrag["id"], _person("plattform"), erteilt=False, anlegen=_anlegen(db))
        ergebnis = mandantenantrag.entscheide(db, antrag["id"], _person("plattform"), erteilt=False,
                                              grund="Kein Landhandel", anlegen=_anlegen(db))
        with pytest.raises(ConflictError, match="abgelehnt"):
            mandantenantrag.entscheide(db, antrag["id"], _person("plattform"), erteilt=True, anlegen=_anlegen(db))
    assert ergebnis["status"] == "abgelehnt"


def test_doppelter_antrag_und_ungueltige_angaben(domain):
    with SessionLocal() as db:
        mandantenantrag.beantrage(db, _person("interessent"), firmenname="Muster eG", domain=domain,
                                  kontakt_email="kontakt@muster.example")
        with pytest.raises(ConflictError, match="offener Antrag"):
            mandantenantrag.beantrage(db, _person("zweiter"), firmenname="Muster eG", domain=domain,
                                      kontakt_email="kontakt@muster.example")
        with pytest.raises(ValidationFailedError, match="Domain"):
            mandantenantrag.beantrage(db, _person("interessent"), firmenname="Muster eG", domain="kein domain!",
                                      kontakt_email="kontakt@muster.example")
        with pytest.raises(ValidationFailedError, match="Kontakt"):
            mandantenantrag.beantrage(db, _person("interessent"), firmenname="Muster eG", domain="b-" + domain,
                                      kontakt_email="keine-adresse")


def test_datenbank_sichert_vier_augen():
    with SessionLocal() as db:
        with pytest.raises(Exception, match="ck_mandantenantrag_vier_augen"):
            db.execute(text("INSERT INTO domain_shared.mandantenantraege (id, firmenname, domain, kontakt_email, "
                            "beantragt_von, entschieden_von) VALUES (:id, 'X eG', 'x.example', 'a@x.example', 'p', 'p')"),
                       {"id": str(uuid.uuid4())})
        db.rollback()
