"""Expiration management (master prompt §12, architecture §8).

Two rules, applied by the scheduler after a successful collection:

1. Deadline expiry — a confirmed deadline that has passed marks the
   job expired. Uses ``Job.refresh_expiry_status()`` (Phase 2), which
   also un-expires a listing whose deadline was extended.
2. Disappeared listings — a job its source no longer returns counts as
   unavailable only after ``JOB_MISSING_CHECKS_BEFORE_INACTIVE``
   consecutive successful checks without seeing it (default 3). The
   counter lives on ``Job.missed_checks``. A source that temporarily
   fails must NOT expire anything: the sweep runs only after a
   successful/partial run, and only when the run was complete (the
   scraper walked the source's whole listing set — a bounded page walk
   cannot prove a listing is gone, so it never triggers the sweep).

Application rows are kept even when their job expires — nothing here
deletes jobs or applications.
"""

from __future__ import annotations

from datetime import datetime

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from jobs.models import Job, Source


def apply_deadline_expiry() -> int:
    """Mark past-deadline jobs expired (and un-expire extended ones).

    Returns the number of jobs whose flag changed.
    """
    changed = 0
    for job in Job.objects.filter(deadline__isnull=False).only(
        "id", "deadline", "is_expired"
    ):
        if job.refresh_expiry_status():
            changed += 1
    return changed


def apply_disappeared_sweep(
    source: Source, run_started: datetime, threshold: int | None = None
) -> dict:
    """Count listings this source did not return on a complete run.

    Jobs seen in this run (``last_seen_at`` at or after the run start)
    have their counter reset to 0. Jobs not seen have it incremented;
    at the threshold they become inactive. Returns the counts.
    """
    if threshold is None:
        threshold = settings.JOB_MISSING_CHECKS_BEFORE_INACTIVE
    seen_reset = (
        Job.objects.filter(
            source_name=source.source_name,
            last_seen_at__gte=run_started,
        ).update(missed_checks=0)
    )
    incremented = (
        Job.objects.filter(
            source_name=source.source_name,
            is_active=True,
            last_seen_at__lt=run_started,
        ).update(missed_checks=F("missed_checks") + 1)
    )
    deactivated = (
        Job.objects.filter(
            source_name=source.source_name,
            is_active=True,
            missed_checks__gte=threshold,
        ).update(is_active=False)
    )
    return {
        "seen_reset": seen_reset,
        "missed_incremented": incremented,
        "deactivated": deactivated,
    }
