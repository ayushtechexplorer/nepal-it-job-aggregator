"""Locks that keep collection runs from overlapping.

Two different locks, because they guard two different things:

* Per-source sync lock — a ``Source.is_syncing`` flag in the database,
  set with an atomic compare-and-swap. Both the scheduler process and
  the API's manual Sync Now run in different processes on the same
  machine and share the database, so the flag is visible to both. A
  crashed run can leave the flag set, so a flag older than
  ``SYNC_STALE_AFTER`` is treated as stale and reclaimed.
* Scheduler process lock — a file in ``SCHEDULER_LOCK_DIR`` holding the
  PID and start time. A second ``run_scheduler`` process that finds a
  live lock refuses to start. The file lock is used here (instead of
  the database) because there is no table that owns "the scheduler
  process is running".
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from jobs.models import Source

# A sync run normally takes seconds to a few minutes. A flag older
# than this means its process died mid-run — reclaim it.
SYNC_STALE_AFTER = timedelta(hours=3)
# A scheduler process lock older than this is stale even if its PID
# cannot be checked (e.g. PID reuse on another machine).
PROCESS_LOCK_MAX_AGE = timedelta(hours=24)


class SyncAlreadyRunning(Exception):
    """A collection is already running for this source."""


# --- per-source lock (database flag, atomic compare-and-swap) --------------


def acquire_sync_lock(source: Source) -> bool:
    """Claim the sync lock for a source. True when claimed by us.

    Atomic: only one process can flip ``is_syncing`` from False to
    True. A stale flag (older than SYNC_STALE_AFTER) is reclaimed.
    """
    now = timezone.now()
    claimed = (
        Source.objects.filter(pk=source.pk, is_syncing=False)
        .update(is_syncing=True, sync_started_at=now)
        == 1
    )
    if claimed:
        return True
    row = (
        Source.objects.filter(pk=source.pk)
        .values("is_syncing", "sync_started_at")
        .first()
    )
    if not row or not row["is_syncing"]:
        return False
    started_at = row["sync_started_at"]
    if started_at is not None and now - started_at > SYNC_STALE_AFTER:
        reclaimed = (
            Source.objects.filter(
                pk=source.pk,
                is_syncing=True,
                sync_started_at=started_at,
            )
            .update(is_syncing=True, sync_started_at=now)
            == 1
        )
        return reclaimed
    return False


def release_sync_lock(source: Source) -> None:
    """Release the sync lock for a source (no-op when not held)."""
    Source.objects.filter(pk=source.pk, is_syncing=True).update(
        is_syncing=False, sync_started_at=None
    )


def is_syncing(source: Source) -> bool:
    """True when a collection is currently running for this source."""
    row = (
        Source.objects.filter(pk=source.pk)
        .values("is_syncing")
        .first()
    )
    return bool(row and row["is_syncing"])


# --- scheduler process lock (file, PID + timestamp) ------------------------


def _pid_alive(pid: int) -> bool:
    """True when a process with this PID exists (os.kill(pid, 0))."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _process_lock_is_stale(path: Path) -> bool:
    """A lock file is stale when it is unreadable, too old, or its PID
    is dead. PID reuse is possible in theory; the max-age bound limits
    the window, and the per-source lock is the real overlap guard."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        pid = int(data["pid"])
        started_at = datetime.fromisoformat(str(data["started_at"]))
    except (ValueError, KeyError, OSError, TypeError):
        return True
    if timezone.now() - started_at > PROCESS_LOCK_MAX_AGE:
        return True
    return not _pid_alive(pid)


def acquire_process_lock(lock_dir: str | Path | None = None) -> Path | None:
    """Claim the scheduler-process lock. Returns the lock file path,
    or None when another live scheduler process already holds it."""
    directory = Path(lock_dir or settings.SCHEDULER_LOCK_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "run_scheduler.lock"
    payload = json.dumps(
        {"pid": os.getpid(), "started_at": timezone.now().isoformat()}
    )
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        if _process_lock_is_stale(path):
            try:
                path.unlink()
            except FileNotFoundError:
                return None
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                return None
        else:
            return None
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(payload)
    return path


def release_process_lock(path: Path | str | None) -> None:
    """Release the scheduler-process lock (no-op when already gone)."""
    if path is None:
        return
    try:
        Path(path).unlink()
    except FileNotFoundError:
        pass


def read_process_lock(lock_dir: str | Path | None = None) -> dict | None:
    """The live process lock's payload, or None when there is none."""
    path = Path(lock_dir or settings.SCHEDULER_LOCK_DIR) / "run_scheduler.lock"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if _process_lock_is_stale(path):
        return None
    return data
