"""Zeitplaner: wird gestartet, fuehrt nur in einem Prozess aus und plant nur Wirksames ein.

Bis 02.01.2027 rief niemand ``start_scheduler()`` auf. Die eingeplanten Aufgaben liefen nie, darunter
ein Aufraeumen, das Audit-Protokolle nach 365 Tagen geloescht haette (GoBD: zehn Jahre).
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest
import schedule
from fastapi.testclient import TestClient

from app.services import scheduler_service
from app.services.scheduler_service import (
    NICHT_EINGEPLANT, ZEITPLANER_TAG, Fuehrung, SchedulerService, aufgaben_sperre,
)

ROOT = Path(__file__).resolve().parents[1]

WIRKSAM = {"gap-annual-sync", "wf-trigger-pending", "herd-data-sync", "ration-lifecycle",
           "dienst-ankuendigungen-versand"}


@pytest.fixture
def leerer_plan():
    gesichert = list(schedule.jobs)
    schedule.clear()
    yield
    schedule.clear()
    schedule.jobs.extend(gesichert)


def test_eingeplant_sind_nur_aufgaben_mit_wirkung(leerer_plan):
    dienst = SchedulerService()
    dienst._register_jobs()
    dienst._register_jobs()  # erneuter Start plant nichts doppelt

    assert len(schedule.jobs) == len(WIRKSAM)
    tags = {tag for job in schedule.jobs for tag in job.tags} - {ZEITPLANER_TAG}

    assert tags == WIRKSAM
    assert not tags & set(NICHT_EINGEPLANT)


def test_kein_arbeiter_loescht_audit_protokolle():
    # Der Aufraeumer ist entfernt; keiner darf das Loeschen zurueckbringen.
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("app.workers.cleanup_worker")
    for datei in (ROOT / "app" / "workers").glob("*.py"):
        quelle = datei.read_text(encoding="utf-8")
        assert not ("AuditLog" in quelle and ".delete(" in quelle), datei.name


def test_nur_ein_prozess_fuehrt_und_gibt_die_fuehrung_beim_beenden_ab():
    erster, zweiter = Fuehrung(), Fuehrung()
    try:
        assert erster.halten() is True
        assert erster.halten() is True, "die Fuehrung bleibt beim Inhaber"
        assert zweiter.halten() is False
        erster.abgeben()
        assert zweiter.halten() is True
    finally:
        erster.abgeben()
        zweiter.abgeben()


def test_ohne_fuehrung_laeuft_keine_aufgabe(leerer_plan):
    dienst = SchedulerService()
    gelaufen: list[str] = []
    schedule.every(1).seconds.do(lambda: gelaufen.append("x")).tag("probe")
    for job in schedule.jobs:
        job.next_run = job.next_run.replace(year=2000)  # sofort faellig

    class Fremdgefuehrt:
        def halten(self):
            dienst._halt.set()  # eine Runde, dann Ende
            return False

        def abgeben(self):
            pass

    dienst.fuehrung = Fremdgefuehrt()
    dienst.running = True
    dienst._run_scheduler()

    assert gelaufen == []


def test_stoppen_weckt_den_faden_sofort_und_raeumt_den_plan(leerer_plan):
    import time

    class NieFuehrend:
        def halten(self):
            return False

        def abgeben(self):
            pass

    dienst = SchedulerService()
    dienst.fuehrung = NieFuehrend()
    dienst.start()
    assert len(schedule.jobs) == len(WIRKSAM)
    time.sleep(0.2)  # der Faden schlaeft jetzt in seiner 60-s-Pause
    beginn = time.monotonic()
    dienst.stop()
    assert time.monotonic() - beginn < 5
    assert not dienst.thread.is_alive()
    assert schedule.jobs == []


def test_neustart_waehrend_der_vorgaenger_noch_arbeitet_wird_abgelehnt(leerer_plan, monkeypatch):
    """Review Codex (Nachpruefung 0d648ce): Stop-Zeitgrenze abgelaufen, sofort neu gestartet - zwei Faeden."""
    import threading

    aufgabe_laeuft, aufgabe_darf_enden = threading.Event(), threading.Event()
    ablauf: list[str] = []

    class Fuehrend:
        def halten(self):
            return True

        def abgeben(self):
            ablauf.append("abgegeben")

    def lange_aufgabe():
        aufgabe_laeuft.set()
        aufgabe_darf_enden.wait(10)

    def plane_nur_die_lange_aufgabe(self):
        schedule.clear(ZEITPLANER_TAG)
        job = schedule.every(1).seconds.do(lange_aufgabe).tag("lang", ZEITPLANER_TAG)
        job.next_run = job.next_run.replace(year=2000)

    monkeypatch.setattr(SchedulerService, "_register_jobs", plane_nur_die_lange_aufgabe)
    dienst = SchedulerService()
    dienst.fuehrung = Fuehrend()
    dienst.stop_wartezeit = 0.01
    def lebende_zeitplaner():
        return [t for t in threading.enumerate() if t.is_alive() and getattr(t, "_target", None) == dienst._run_scheduler]

    try:
        dienst.start()
        assert aufgabe_laeuft.wait(5)
        erster = dienst.thread
        dienst.stop()
        assert erster.is_alive(), "Vorgaenger arbeitet noch"

        dienst.start()
        assert lebende_zeitplaner() == [erster], "kein zweiter Faden neben dem Vorgaenger"
        assert dienst.thread is erster and not dienst.running

        aufgabe_darf_enden.set()
        erster.join(5)
        assert not erster.is_alive()
        assert ablauf == ["abgegeben"], "der Vorgaenger gibt die Fuehrung erst nach der Aufgabe ab"

        assert dienst.start() is True
        assert dienst.thread is not erster and lebende_zeitplaner() == [dienst.thread]
        assert dienst.start() is False
        assert lebende_zeitplaner() == [dienst.thread], "genau ein Neustart"
    finally:
        aufgabe_darf_enden.set()
        dienst.stop_wartezeit = 5
        dienst.stop()


def test_laufende_aufgabe_wird_bei_fuehrungswechsel_nicht_doppelt_gestartet():
    """Prozess A fuehrt die Aufgabe noch aus (haelt ihre Sperre), Prozess B hat die Fuehrung uebernommen."""
    gelaufen: list[str] = []
    bei_a = aufgaben_sperre("probe-aufgabe")
    neuer_fuehrer = SchedulerService()
    try:
        assert bei_a.halten() is True
        assert neuer_fuehrer._exklusiv("probe-aufgabe", lambda: gelaufen.append("b")) is None
        assert gelaufen == []
        assert neuer_fuehrer._exklusiv("andere-aufgabe", lambda: gelaufen.append("andere")) is None
        assert gelaufen == ["andere"], "andere Aufgaben sind nicht betroffen"
        bei_a.abgeben()
        neuer_fuehrer._exklusiv("probe-aufgabe", lambda: gelaufen.append("b"))
        assert gelaufen == ["andere", "b"]
    finally:
        bei_a.abgeben()


@pytest.mark.parametrize("eingeschaltet", [True, False])
def test_app_start_startet_den_zeitplaner_nur_wenn_eingeschaltet(monkeypatch, eingeschaltet):
    import main
    from app.core.config import settings

    aufrufe: list[str] = []
    monkeypatch.setattr(settings, "SCHEDULER_ENABLED", eingeschaltet)
    monkeypatch.setattr(scheduler_service, "start_scheduler", lambda: aufrufe.append("start"))
    monkeypatch.setattr(scheduler_service, "stop_scheduler", lambda: aufrufe.append("stop"))

    with TestClient(main.app):
        assert aufrufe == (["start"] if eingeschaltet else [])

    assert aufrufe == (["start", "stop"] if eingeschaltet else [])
