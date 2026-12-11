"""APScheduler wiring and the per-source run (Phase 6).

The scheduler is a separate process: ``python manage.py run_scheduler``.
It reads enabled, collectable Sources from the database, creates one
APScheduler job per source at that source's ``collection_interval``
(default 60 minutes; Remotive 360 — see docs/source-inventory.md),
and runs each scraper's ``collect()``.

Overlap guards:
* APScheduler ``max_instances=1`` per job, plus a single-worker
  executor — jobs run one at a time, so the SQLite single writer is
  never contended by two scheduled runs.
* The per-source DB lock (scheduler.locks) — the same lock the API's
  manual Sync Now uses — so a scheduled run and a manual sync for the
  same source never overlap, even across processes.
* A reconcile job every 10 minutes re-reads the Source table so
  enabling/disabling a source, or changing its interval, takes effect
  without restarting the scheduler.

``next_scheduled_sync`` is recorded on the Source row after every run
(and at startup) so the dashboard can show the next run.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from jobs.models import COLLECTABLE_PERMISSIONS, Job, ScraperLogStatus, Source
from scrapers import source_registry
from scrapers.base_scraper import (
    SourceDisabled,
    SourceNotCollectable,
    SourceNotRegistered,
)
from scheduler import expiry, locks

RECONCILE_INTERVAL_MINUTES = 10
# Stagger first runs at startup so several sources do not all hit
# their APIs in the same second.
STARTUP_STAGGER_SECONDS = 10


def collectable_sources():
    """Enabled Sources whose permission allows automated collection."""
    return Source.objects.filter(
        is_enabled=True,
        permission_status__in=COLLECTABLE_PERMISSIONS,
    )


def _has_scraper(source: Source) -> bool:
    return source_registry.get_scraper_class(source.source_name) is not None


def run_source(source_id: int) -> dict:
    """One scheduled tick for one source.

    Returns a small result dict (status plus the collector result and
    the expiry counts). Never raises for an expected skip — the caller
    logs the dict.
    """
    close_old_connections()
    try:
        source = Source.objects.get(pk=source_id)
    except Source.DoesNotExist:
        return {"status": "skipped", "reason": "source was deleted"}
    if not source.is_enabled or source.permission_status not in (
        COLLECTABLE_PERMISSIONS
    ):
        return {"status": "skipped", "reason": "source not enabled/collectable"}
    if not _has_scraper(source):
        return {"status": "skipped", "reason": "no scraper registered"}

    started = timezone.now()
    if not locks.acquire_sync_lock(source):
        return {"status": "skipped", "reason": "a sync is already running"}
    try:
        try:
            scraper = source_registry.get_scraper(source)
        except (SourceNotCollectable, SourceDisabled, SourceNotRegistered) as exc:
            return {"status": "skipped", "reason": str(exc)}
        try:
            result = scraper.collect()
        except Exception as exc:
            # collect() normally logs its own failures; this is the
            # last resort so one crashing source never kills the
            # scheduler thread (and the lock is still released).
            result = {
                "status": ScraperLogStatus.FAILED,
                "jobs_found": 0,
                "jobs_added": 0,
                "duplicates_found": 0,
                "errors": 1,
                "error_message": str(exc)[:500],
                "complete": False,
            }
    finally:
        locks.release_sync_lock(source)
        close_old_connections()

    outcome = {"status": result["status"], "result": result, "expiry": {}}
    if result["status"] in (ScraperLogStatus.SUCCESS, ScraperLogStatus.PARTIAL):
        outcome["expiry"]["deadline_changed"] = expiry.apply_deadline_expiry()
        if result.get("complete"):
            outcome["expiry"]["sweep"] = expiry.apply_disappeared_sweep(
                source, started
            )
    Source.objects.filter(pk=source.pk).update(
        next_scheduled_sync=timezone.now()
        + timedelta(minutes=source.collection_interval)
    )
    return outcome


def run_all_once(source_name: str | None = None) -> dict:
    """Run every enabled, collectable source once, synchronously.

    Used by ``run_scheduler --once`` and by tests. Returns
    ``{source_name: run_source result}``.
    """
    sources = collectable_sources()
    if source_name:
        sources = sources.filter(source_name__iexact=source_name.strip())
    results = {}
    for source in sources:
        if not _has_scraper(source):
            continue
        results[source.source_name] = run_source(source.pk)
    return results


def _job_id(source: Source) -> str:
    return f"collect-{source.pk}"


def _add_source_job(scheduler, source: Source, first_run: datetime) -> None:
    """Schedule one source's collection job (and record its next run)."""
    from apscheduler.triggers.interval import IntervalTrigger

    scheduler.add_job(
        run_source,
        "interval",
        minutes=source.collection_interval,
        id=_job_id(source),
        args=[source.pk],
        replace_existing=True,
        next_run_time=first_run,
        max_instances=1,
    )
    Source.objects.filter(pk=source.pk).update(next_scheduled_sync=first_run)


def reconcile_jobs(scheduler) -> dict:
    """Re-read the Source table and fix the schedule to match it.

    Adds jobs for newly enabled sources, removes jobs for sources that
    are gone/disabled/no longer collectable, and reschedules jobs whose
    interval changed. Also applies deadline expiry, so deadlines keep
    being marked even when a source's own collect keeps failing.
    Returns counts of added/removed/rescheduled jobs.
    """
    wanted = {}
    for source in collectable_sources():
        if _has_scraper(source):
            wanted[_job_id(source)] = source
    added = removed = rescheduled = 0
    for job in list(scheduler.get_jobs()):
        if job.id == "reconcile":
            continue
        if job.id not in wanted:
            scheduler.remove_job(job.id)
            removed += 1
            continue
        source = wanted[job.id]
        current = job.trigger.interval.total_seconds() / 60
        if current != source.collection_interval:
            from apscheduler.triggers.interval import IntervalTrigger

            job.reschedule(
                trigger=IntervalTrigger(minutes=source.collection_interval)
            )
            rescheduled += 1
    now = datetime.now(scheduler.timezone)
    for job_id, source in wanted.items():
        if scheduler.get_job(job_id) is None:
            _add_source_job(scheduler, source, now)
            added += 1
    deadline_changed = expiry.apply_deadline_expiry()
    return {
        "added": added,
        "removed": removed,
        "rescheduled": rescheduled,
        "deadline_changed": deadline_changed,
    }


def build_scheduler():
    """A BackgroundScheduler with one job per collectable source.

    Single-worker executor: SQLite has one writer, so scheduled jobs
    run strictly one at a time. ``coalesce`` means missed intervals
    collapse into a single run instead of a backlog.
    """
    from apscheduler.executors.pool import ThreadPoolExecutor
    from apscheduler.schedulers.background import BackgroundScheduler

    tz = ZoneInfo(settings.TIME_ZONE)
    scheduler = BackgroundScheduler(
        timezone=tz,
        executors={"default": ThreadPoolExecutor(1)},
        job_defaults={
            "max_instances": 1,
            "coalesce": True,
            "misfire_grace_time": 300,
        },
    )
    now = datetime.now(tz)
    for index, source in enumerate(collectable_sources()):
        if not _has_scraper(source):
            continue
        first_run = now + timedelta(seconds=STARTUP_STAGGER_SECONDS * index)
        _add_source_job(scheduler, source, first_run)
    scheduler.add_job(
        reconcile_jobs,
        "interval",
        minutes=RECONCILE_INTERVAL_MINUTES,
        id="reconcile",
        args=[scheduler],
        replace_existing=True,
        next_run_time=now + timedelta(minutes=RECONCILE_INTERVAL_MINUTES),
    )
    return scheduler
