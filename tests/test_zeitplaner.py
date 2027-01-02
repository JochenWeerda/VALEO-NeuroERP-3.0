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
from app.services.scheduler_service import NICHT_EINGEPLANT, Fuehrung, SchedulerService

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
    SchedulerService()._register_jobs()

    tags = {tag for job in schedule.jobs for tag in job.tags}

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


def test_ohne_fuehrung_laeuft_keine_aufgabe(leerer_plan, monkeypatch):
    dienst = SchedulerService()
    gelaufen: list[str] = []
    schedule.every(1).seconds.do(lambda: gelaufen.append("x")).tag("probe")
    for job in schedule.jobs:
        job.next_run = job.next_run.replace(year=2000)  # sofort faellig

    class Fremdgefuehrt:
        def halten(self):
            dienst.running = False  # eine Runde, dann Ende
            return False

        def abgeben(self):
            pass

    dienst.fuehrung = Fremdgefuehrt()
    monkeypatch.setattr(scheduler_service.time_module, "sleep", lambda _s: None)
    dienst.running = True
    dienst._run_scheduler()

    assert gelaufen == []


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
