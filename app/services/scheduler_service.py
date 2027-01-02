"""
Scheduler Service
Manages scheduled tasks for VALEO NeuroERP
"""

import contextlib
import logging
import zlib
from datetime import datetime
from typing import Dict, Any, Callable, Optional
import schedule
import threading
import time as time_module
from uuid import uuid4

from ..core.scheduler_heartbeat import (
    evaluate_scheduler_heartbeats,
    record_worker_heartbeat,
)

logger = logging.getLogger(__name__)


# Bis 02.01.2027 startete niemand den Zeitplaner; diese Aufgaben liefen daher nie. Sie bleiben
# ausgeplant, bis sie etwas bewirken, das jemanden erreicht:
NICHT_EINGEPLANT: dict[str, str] = {
    "cleanup": "loeschte Audit-Protokolle nach 365 Tagen, die GoBD zehn Jahre aufbewahrt sehen; "
               "die uebrigen Schritte loeschten nichts und meldeten Erfolg",
    "daily-reports": "schrieb Vertriebsberichte mit Namen ins Serverprotokoll statt sie zu versenden",
    "weekly-reports": "zaehlte Buchungen und meldete einen erzeugten Bericht, den es nicht gibt",
    "monthly-reports": "zaehlte Buchungen und meldete einen erzeugten Bericht, den es nicht gibt",
    "price-monitoring": "Preishinweise landeten nur im Serverprotokoll",
    "compliance": "Fristhinweise (QS, Zertifikate) landeten nur im Serverprotokoll",
    "dunning-auto": "zaehlte ueberfaellige Posten, ohne zu mahnen",
}

# Schluessel der Fuehrungssperre (pg_advisory_lock): mit mehreren Uvicorn-Prozessen fuehrt genau
# einer die faelligen Aufgaben aus, sonst liefe jede Aufgabe je Prozess einmal.
FUEHRUNG_SPERRE = 0x56414C45_5A504C  # "VALE" "ZPL"


# Sperrklasse je Aufgabe (zwei int4-Schluessel): eine Aufgabe laeuft nie zweimal gleichzeitig, auch nicht,
# wenn die Fuehrung waehrend ihres Laufs auf einen anderen Prozess uebergeht.
AUFGABEN_SPERRE_KLASSE = 0x5A504C41  # "ZPLA"
ZEITPLANER_TAG = "valeo-zeitplaner"


class Sitzungssperre:
    """Haelt eine PostgreSQL-Sitzungssperre auf einer eigenen Verbindung."""

    def __init__(self, schluessel: tuple[int, ...], engine_factory: Optional[Callable[[], Any]] = None):
        self._schluessel = schluessel
        self._engine_factory = engine_factory
        self._verbindung = None

    def _engine(self):
        if self._engine_factory is not None:
            return self._engine_factory()
        from ..core.database import engine

        return engine

    _SQL = {
        ("pg_try_advisory_lock", 1): "SELECT pg_try_advisory_lock(:k0)",
        ("pg_try_advisory_lock", 2): "SELECT pg_try_advisory_lock(:k0, :k1)",
        ("pg_advisory_unlock", 1): "SELECT pg_advisory_unlock(:k0)",
        ("pg_advisory_unlock", 2): "SELECT pg_advisory_unlock(:k0, :k1)",
    }

    def _sql(self, funktion: str):
        from sqlalchemy import text

        return (text(self._SQL[(funktion, len(self._schluessel))]),
                {f"k{i}": k for i, k in enumerate(self._schluessel)})

    def halten(self) -> bool:
        from sqlalchemy import text

        if self._verbindung is not None:
            try:
                self._verbindung.execute(text("SELECT 1"))
                self._verbindung.commit()  # nie "idle in transaction" halten
                return True
            except Exception as fehler:  # Verbindung weg: Sperre ist mit ihr gefallen
                logger.warning("Zeitplaner verliert die Sperre %s: %s", self._schluessel, fehler)
                self.abgeben()
        verbindung = self._engine().connect()
        try:
            sql, werte = self._sql("pg_try_advisory_lock")
            erhalten = bool(verbindung.execute(sql, werte).scalar())
            verbindung.commit()
        except Exception:
            verbindung.close()
            raise
        if not erhalten:
            verbindung.close()
            return False
        self._verbindung = verbindung
        return True

    def abgeben(self) -> None:
        verbindung, self._verbindung = self._verbindung, None
        if verbindung is None:
            return
        # close() gaebe die Verbindung nur an den Pool zurueck, die Sitzungssperre bliebe stehen.
        # Darum freigeben und die Verbindung verwerfen; scheitert die Freigabe, ist sie ohnehin tot.
        with contextlib.suppress(Exception):
            sql, werte = self._sql("pg_advisory_unlock")
            verbindung.execute(sql, werte)
            verbindung.commit()
        with contextlib.suppress(Exception):
            verbindung.invalidate()
        with contextlib.suppress(Exception):
            verbindung.close()


class Fuehrung(Sitzungssperre):
    """Wer sie haelt, fuehrt die faelligen Aufgaben aus; faellt sie weg, fuehrt ein anderer."""

    def __init__(self, engine_factory: Optional[Callable[[], Any]] = None):
        super().__init__((FUEHRUNG_SPERRE,), engine_factory)


def aufgaben_sperre(tag: str) -> Sitzungssperre:
    return Sitzungssperre((AUFGABEN_SPERRE_KLASSE, zlib.crc32(tag.encode()) & 0x7FFFFFFF))


class SchedulerService:
    """Service for managing scheduled tasks"""

    def __init__(self):
        self.fuehrung = Fuehrung()
        self._halt = threading.Event()  # je Faden neu: ein alter Faden behaelt sein gesetztes Haltesignal
        self._lebenszyklus = threading.Lock()  # Start und Stop nie gleichzeitig
        self.stop_wartezeit = 30.0
        self.jobs: Dict[str, schedule.Job] = {}
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.scheduler_id = "default_scheduler"
        self.worker_id = f"scheduler-worker-{uuid4()}"
        self.heartbeat_lease_seconds = 90
        self.heartbeat_degrade_seconds = 75
        self.heartbeat_stale_seconds = 180
        self._last_heartbeat = None
        self._active_job_tags: set[str] = set()

    def start(self) -> bool:
        """Startet den Zeitplaner; lehnt ab, solange der Faden eines vorigen Laufs noch lebt."""
        with self._lebenszyklus:
            if self.running:
                logger.warning("Scheduler is already running")
                return False
            if self.thread is not None and self.thread.is_alive():
                # Der Vorgaenger fuehrt noch eine Aufgabe aus und gibt danach die Fuehrung ab - ein neuer Faden
                # liefe parallel und verloere die Fuehrung an dessen Abgabe.
                logger.warning("Zeitplaner: voriger Lauf endet noch, Neustart abgelehnt")
                return False

            logger.info("Starting scheduler service...")
            self._register_jobs()
            halt = threading.Event()
            self._halt = halt
            self.running = True
            self._record_heartbeat()
            self.thread = threading.Thread(target=self._run_scheduler, args=(halt,), daemon=True)
            self.thread.start()
            logger.info("Scheduler service started successfully")
            return True

    def stop(self) -> None:
        """Stoppt den Zeitplaner: weckt den Faden sofort und wartet begrenzt auf eine laufende Aufgabe."""
        with self._lebenszyklus:
            if not self.running:
                return
            logger.info("Stopping scheduler service...")
            self.running = False
            self._halt.set()  # weckt den Faden sofort, statt bis zu 60 s zu schlafen
            if self.thread:
                self.thread.join(timeout=self.stop_wartezeit)
                if self.thread.is_alive():
                    # Eine laufende Aufgabe endet erst mit sich selbst; danach gibt der Faden die Fuehrung ab.
                    logger.warning("Zeitplaner: laufende Aufgabe beim Beenden nicht abgeschlossen")
            schedule.clear(ZEITPLANER_TAG)

        logger.info("Scheduler service stopped")

    def _plane(self, job: schedule.Job, tag: str, aufgabe: Callable[[], Any]) -> None:
        job.do(self._exklusiv, tag, aufgabe).tag(tag, ZEITPLANER_TAG)

    def _exklusiv(self, tag: str, aufgabe: Callable[[], Any]):
        """Fuehrt die Aufgabe nur aus, wenn sie nirgends sonst gerade laeuft (Sperre je Aufgabe)."""
        sperre = aufgaben_sperre(tag)
        if not sperre.halten():
            logger.warning("Zeitplaner: %s laeuft noch in einem anderen Prozess, diesmal uebersprungen", tag)
            return None
        try:
            return aufgabe()
        finally:
            sperre.abgeben()

    def _register_jobs(self):
        """Plant nur Aufgaben mit nachweisbarer Wirkung ein (siehe ``NICHT_EINGEPLANT``).

        Ein erneuter Start entfernt zuerst die eigenen Eintraege; keine Aufgabe steht doppelt im Plan.
        """
        schedule.clear(ZEITPLANER_TAG)

        # GAP annual beneficiary sync - daily check at 04:00; the worker is idempotent
        # and only acts once per year, picking up the new EU list as soon as it is
        # published (by 31 May) for the previous financial year.
        self._plane(schedule.every().day.at("04:00"), 'gap-annual-sync', self._execute_gap_annual_sync_job)

        # WF-Trigger-Pending-Queue: alle 15 Minuten offene Trigger nachfeuern
        self._plane(schedule.every(15).minutes, 'wf-trigger-pending', self._execute_wf_trigger_pending_job)

        # FEED-ADVICE-CONNECTORS-010: taeglicher Delta-Sync nach dem ueblichen Nacht-Upload
        self._plane(schedule.every().day.at("03:30"), 'herd-data-sync', self._execute_herd_data_sync_job)

        # FEED-ADVICE-LIFECYCLE-007: faellige Fuetterungsstarts zeitnah aktivieren
        self._plane(schedule.every(5).minutes, 'ration-lifecycle', self._execute_due_ration_activation_job)

        # Dienstankuendigungen als Sammelmail an Lohnzustaendige und Steuerberater je Mandant
        self._plane(schedule.every(30).minutes, 'dienst-ankuendigungen-versand',
                    self._execute_dienst_ankuendigungen_versand_job)

        logger.info("Registered scheduled jobs")

    def _run_scheduler(self, halt: Optional[threading.Event] = None):
        """Run the scheduler loop; only the process holding the leader lock runs due jobs."""
        halt = halt or self._halt
        while not halt.is_set():
            try:
                self._record_heartbeat()
                if self.fuehrung.halten():
                    schedule.run_pending()
            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}")
                self._record_heartbeat()
            halt.wait(60)  # Check every minute; stop() weckt sofort
        self.fuehrung.abgeben()

    def _record_heartbeat(self):
        self._last_heartbeat = record_worker_heartbeat(
            scheduler_id=self.scheduler_id,
            worker_id=self.worker_id,
            worker_klasse="SCHEDULER",
            running_job_ids=sorted(self._active_job_tags),
            lease_duration_seconds=self.heartbeat_lease_seconds,
            metadata={"service": "SchedulerService"},
        )

    def get_heartbeat_status(self) -> Dict[str, Any]:
        heartbeats = [self._last_heartbeat] if self._last_heartbeat is not None else []
        health = evaluate_scheduler_heartbeats(
            heartbeats,
            scheduler_id=self.scheduler_id,
            stale_after_seconds=self.heartbeat_stale_seconds,
            degrade_after_seconds=self.heartbeat_degrade_seconds,
        )
        payload = health.as_dict()
        payload["last_heartbeat"] = (
            self._last_heartbeat.as_dict() if self._last_heartbeat is not None else None
        )
        return payload

    def _execute_job(self, job_tag: str, action: Callable[[], Dict[str, Any]], label: str):
        self._active_job_tags.add(job_tag)
        self._record_heartbeat()
        try:
            logger.info("Executing %s job...", label)
            result = action()

            if result.get('success'):
                logger.info("%s completed: %s", label, result)
            else:
                logger.error("%s failed: %s", label, result)
            return result
        except Exception as e:
            logger.error("Error executing %s: %s", label, e)
            return {"success": False, "error": str(e), "job_tag": job_tag}
        finally:
            self._active_job_tags.discard(job_tag)
            self._record_heartbeat()

    def _execute_gap_annual_sync_job(self):
        """Execute GAP annual beneficiary-list sync (download + pipeline; idempotent)."""
        from ..workers.gap_sync_worker import execute_gap_annual_sync

        return self._execute_job("gap-annual-sync", execute_gap_annual_sync, "GAP annual sync")

    def _execute_wf_trigger_pending_job(self):
        """WF-TRIGGER-001: Offene/fehlgeschlagene Trigger-Log-Einträge nachfeuern."""
        try:
            from ..core.database import SessionLocal
            from sqlalchemy import text as _text
            from ..core.tenant_context import tenant_scope
            from ..core.tenant_registry import active_tenant_ids
            from ..services.wf_trigger_service import WfTriggerService
            db = SessionLocal()
            try:
                retried = 0
                for tid in active_tenant_ids(db):
                    with tenant_scope(tid, "wf-trigger-pending"):
                        rows = db.execute(_text("""
                            SELECT entity_type, entity_id, trigger_status, tenant_id
                              FROM domain_ops.wf_trigger_log
                             WHERE tenant_id = :tid
                               AND result = 'error'
                               AND fired_at > NOW() - INTERVAL '1 hour'
                             LIMIT 20
                        """), {"tid": tid}).fetchall()
                        for r in rows:
                            try:
                                svc = WfTriggerService(db, str(r[3]))
                                svc.fire(str(r[0]), str(r[1]), str(r[2]))
                                retried += 1
                            except Exception as e_retry:
                                logger.warning("WF-Trigger Retry %s/%s: %s", r[0], r[1], e_retry)
                if retried:
                    logger.info("WF-Trigger-Pending: %d Einträge nachgefeuert", retried)
            finally:
                db.close()
        except Exception as exc:
            logger.error("WF-Trigger-Pending-Job fehlgeschlagen: %s", exc)

    def _execute_herd_data_sync_job(self):
        """Synchronize all explicitly enabled herd-data connections."""
        from ..workers.herd_data_sync_worker import execute_herd_data_syncs

        return self._execute_job("herd-data-sync", execute_herd_data_syncs, "herd-data delta sync")

    def _execute_due_ration_activation_job(self):
        """Activate scheduled ration versions whose feeding start is due."""
        from ..workers.ration_lifecycle_worker import execute_due_ration_activations

        return self._execute_job("ration-lifecycle", execute_due_ration_activations, "ration lifecycle")

    def _execute_dienst_ankuendigungen_versand_job(self):
        """Send pending service announcements to each tenant's payroll staff and tax adviser."""
        from .dienst_ankuendigung_versand import execute_dienst_ankuendigungen_versand

        return self._execute_job("dienst-ankuendigungen-versand", execute_dienst_ankuendigungen_versand,
                                 "service announcement mail")

    def get_job_status(self) -> Dict[str, Any]:
        """Get status of all scheduled jobs"""
        jobs_status = {}

        for job in schedule.jobs:
            job_info = {
                'next_run': job.next_run.isoformat() if job.next_run else None,
                'last_run': job.last_run.isoformat() if job.last_run else None,
                'tags': list(job.tags),
                'enabled': True
            }
            jobs_status[str(job)] = job_info

        return {
            'running': self.running,
            'scheduler_id': self.scheduler_id,
            'worker_id': self.worker_id,
            'heartbeat': self.get_heartbeat_status(),
            'jobs': jobs_status,
            'total_jobs': len(schedule.jobs)
        }

    def execute_job_now(self, job_tag: str) -> Dict[str, Any]:
        """Execute a specific job immediately"""
        try:
            jobs = schedule.jobs

            for job in jobs:
                if job_tag in job.tags:
                    logger.info(f"Executing job {job_tag} immediately...")
                    job.run()
                    return {
                        'success': True,
                        'job_tag': job_tag,
                        'executed_at': datetime.now().isoformat()
                    }

            return {
                'success': False,
                'error': f'Job with tag "{job_tag}" not found'
            }

        except Exception as e:
            logger.error(f"Error executing job {job_tag}: {e}")
            return {
                'success': False,
                'error': str(e)
            }


# Global scheduler instance
scheduler = SchedulerService()


def start_scheduler():
    """Start the global scheduler"""
    scheduler.start()


def stop_scheduler():
    """Stop the global scheduler"""
    scheduler.stop()


def get_scheduler_status():
    """Get scheduler status"""
    return scheduler.get_job_status()


def execute_job_immediately(job_tag: str):
    """Execute a job immediately"""
    return scheduler.execute_job_now(job_tag)


# For testing
if __name__ == "__main__":
    # Start scheduler
    start_scheduler()

    try:
        # Keep running for testing
        while True:
            time_module.sleep(60)
            status = get_scheduler_status()
            print(f"Scheduler status: {status}")

    except KeyboardInterrupt:
        print("Stopping scheduler...")
        stop_scheduler()
