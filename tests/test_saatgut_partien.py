"""Saatgutpartien: Anlage, Anerkennung, die bleibt, Sperre (Schritt S1b, 17.12.2026).

Gegen den Pruefstand, zurueckgerollt, nur synthetische Partien (SYN...).
"""
from __future__ import annotations

import os
import uuid
from datetime import timedelta
from decimal import Decimal as D

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.business_time import business_today

pytestmark = pytest.mark.integration


@pytest.fixture
def s(require_db, monkeypatch):
    from testgrenze import pruefstand_erlaubt

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool,
                              connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
    verbindung = engine.connect()
    aussen = verbindung.begin()
    db = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(db, "commit", db.flush)
    monkeypatch.setattr(db, "rollback", lambda: None)  # Ablehnungen fallen vor jedem Schreiben
    t = f"sgp-{uuid.uuid4().hex[:8]}"
    try:
        db.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        yield {"db": db, "t": t}
    finally:
        db.close()
        aussen.rollback()
        verbindung.close()


def _partie(s, **mehr):
    from app.services import saatgut_partien

    angaben = {"sorte_bezeichnung": "Synthetica", "art_code": "WW", "z_stufe": "Z1", "vermehrungsbetrieb": "SYN-Hof",
               "anbauflaeche_ha": D("10.5"), "saatgutmenge_kg": D("5000"), **mehr}
    return saatgut_partien.anlegen(s["db"], s["t"], **angaben)


def test_anlage_mit_fortlaufender_nummer_je_mandant(s):
    from app.core.exceptions import ValidationFailedError

    jahr = business_today().year
    erste, zweite = _partie(s), _partie(s)
    assert (erste["partie_nr"], zweite["partie_nr"]) == (f"SZ-{jahr}-00001", f"SZ-{jahr}-00002")
    assert erste["status"] == "ANBAU"
    with pytest.raises(ValidationFailedError, match="bereits vergeben"):
        _partie(s, partie_nr=erste["partie_nr"])
    with pytest.raises(ValidationFailedError, match="beginnt nicht anerkannt"):
        _partie(s, status="ANERKANNT")
    with pytest.raises(ValidationFailedError, match="Kategorie"):
        _partie(s, z_stufe="Z9")
    with pytest.raises(ValidationFailedError, match="Keimfaehigkeit"):
        _partie(s, keimfaehigkeit_prozent=D("101"))


def test_anerkennung_einmal_und_unveraenderlich(s):
    from app.core.exceptions import ValidationFailedError
    from app.services import saatgut_partien as sp

    partie = _partie(s, status="AUFBEREITUNG")
    with pytest.raises(ValidationFailedError, match="Zukunft"):
        sp.anerkennen(s["db"], s["t"], partie["id"], "SYN-AN-1", business_today() + timedelta(days=1))
    with pytest.raises(ValidationFailedError, match="Anerkennungsnummer fehlt"):
        sp.anerkennen(s["db"], s["t"], partie["id"], "  ")
    anerkannt = sp.anerkennen(s["db"], s["t"], partie["id"], "SYN-AN-1")
    assert (anerkannt["status"], anerkannt["anerkennungsnr"], anerkannt["anerkennungsdatum"]) == (
        "ANERKANNT", "SYN-AN-1", business_today())
    with pytest.raises(ValidationFailedError, match="bereits anerkannt"):
        sp.anerkennen(s["db"], s["t"], partie["id"], "SYN-AN-2")
    with pytest.raises(ValidationFailedError, match="nur noch verkauft oder gesperrt"):
        sp.aendern(s["db"], s["t"], partie["id"], status="AUFBEREITUNG")
    with pytest.raises(ValidationFailedError, match="Nicht aenderbar"):
        sp.aendern(s["db"], s["t"], partie["id"], z_stufe="Z2")
    assert sp.aendern(s["db"], s["t"], partie["id"], status="VERKAUFT", keimfaehigkeit_prozent=D("93"))[
        "keimfaehigkeit_prozent"] == D("93")
    # Auch an der Datenbank vorbei bleibt die Anerkennung, und die Partie wird nicht geloescht.
    for sql in ("UPDATE domain_agrar.saatgut_partien SET anerkennungsnr = 'X' WHERE id = :id",
                "UPDATE domain_agrar.saatgut_partien SET z_stufe = 'Z2' WHERE id = :id",
                "DELETE FROM domain_agrar.saatgut_partien WHERE id = :id"):
        with pytest.raises(DBAPIError, match="bleibt unveraendert|nicht geloescht"):
            with s["db"].begin_nested():
                s["db"].execute(sa.text(sql), {"id": partie["id"]})


def test_gesperrte_partie_wird_nicht_anerkannt_und_status_geprueft(s):
    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.services import saatgut_partien as sp

    partie = _partie(s)
    sp.aendern(s["db"], s["t"], partie["id"], status="GESPERRT")
    with pytest.raises(ValidationFailedError, match="GESPERRT"):
        sp.anerkennen(s["db"], s["t"], partie["id"], "SYN-AN-3")
    with pytest.raises(ValidationFailedError, match="nur die Anerkennung"):
        sp.aendern(s["db"], s["t"], partie["id"], status="ANERKANNT")
    with pytest.raises(EntityNotFoundError):
        sp.lesen(s["db"], s["t"], str(uuid.uuid4()))
    with pytest.raises(DBAPIError):
        with s["db"].begin_nested():
            s["db"].execute(sa.text("UPDATE domain_agrar.saatgut_partien SET status = 'irgendwas' WHERE id = :id"),
                            {"id": partie["id"]})


def test_rest_ohne_speicher_rueckfall_und_mandantentrennung(s):
    from fastapi import HTTPException

    from app.api.v1.endpoints import saatzucht as wege

    db, t = s["db"], s["t"]
    neu = wege.create_partie(wege.SaatgutPartieCreate(
        sorte_bezeichnung="Synthetica", art_code="WW", z_stufe="Z1", vermehrungsbetrieb="SYN-Hof",
        anbauflaeche_ha=D("8"), saatgutmenge_kg=D("4000"), keimfaehigkeit_prozent=D("92")), db, t)
    wege.SaatgutPartieOut.model_validate(neu)
    assert [p["id"] for p in wege.list_partien(None, "Z1", None, db, t)] == [neu["id"]]
    assert wege.list_partien(None, None, None, db, f"{t}-fremd") == []  # kein Rueckfall ueber Mandanten
    with pytest.raises(HTTPException) as fehler:
        wege.get_partie(neu["id"], db, f"{t}-fremd")
    assert fehler.value.status_code == 404
    with pytest.raises(HTTPException) as fehler:
        wege.create_partie(wege.SaatgutPartieCreate(
            sorte_bezeichnung="X", art_code="WW", z_stufe="Z1", vermehrungsbetrieb="Y", anbauflaeche_ha=D("1"),
            saatgutmenge_kg=D("1"), status="ANERKANNT"), db, t)
    assert fehler.value.status_code == 409

    geaendert = wege.update_partie(neu["id"], wege.SaatgutPartieUpdate(status="AUFBEREITUNG"), db, t)
    assert geaendert["status"] == "AUFBEREITUNG"
    anerkannt = wege.anerkennung(neu["id"], wege.AnerkennungIn(anerkennungsnr="SYN-AN-9"), db, t)
    assert anerkannt["anerkennungsnr"] == "SYN-AN-9"
    with pytest.raises(HTTPException) as fehler:
        wege.anerkennung(neu["id"], wege.AnerkennungIn(anerkennungsnr="SYN-AN-10"), db, t)
    assert fehler.value.status_code == 409
    with pytest.raises(HTTPException) as fehler:
        wege.update_partie(str(uuid.uuid4()), wege.SaatgutPartieUpdate(status="GESPERRT"), db, t)
    assert fehler.value.status_code == 404

    etikett = wege.etikett(neu["id"], db, t)
    assert (etikett["anerkennungsnr"], etikett["netto_kg"]) == ("SYN-AN-9", D("4000"))
    assert wege.kontrollprotokoll(neu["id"], db, t)["bewertung"] == "BESTANDEN"
    assert wege.statistik(db, t) == {"total_partien": 1, "total_kg": 4000.0, "total_ha": 8.0, "nach_z_stufe": {"Z1": 1}}
