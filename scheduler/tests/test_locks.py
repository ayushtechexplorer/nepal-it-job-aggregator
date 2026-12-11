"""Tests for the scheduler locks (Phase 6).

No network is used. The process lock is exercised in a temporary
directory (never the real SCHEDULER_LOCK_DIR).
"""

import json
import os
import tempfile
from datetime import timedelta
from pathlib import Path

from django.test import TestCase
from django.utils import timezone

from jobs.models import Source
from scheduler import locks


def _source(**overrides):
    data = {
        "source_name": "Himalayas",
        "base_url": "https://himalayas.app/",
        "source_type": "official_api",
        "collection_method": "test",
        "permission_status": "Authorized",
        "is_enabled": True,
    }
    data.update(overrides)
    return Source.objects.create(**data)


class SyncLockTests(TestCase):
    def test_acquire_and_release(self):
        source = _source()
        self.assertTrue(locks.acquire_sync_lock(source))
        self.assertTrue(locks.is_syncing(source))
        locks.release_sync_lock(source)
        self.assertFalse(locks.is_syncing(source))

    def test_second_acquire_fails_while_held(self):
        source = _source()
        self.assertTrue(locks.acquire_sync_lock(source))
        self.assertFalse(locks.acquire_sync_lock(source))
        locks.release_sync_lock(source)
        self.assertTrue(locks.acquire_sync_lock(source))

    def test_release_is_a_noop_when_not_held(self):
        source = _source()
        locks.release_sync_lock(source)  # must not raise
        self.assertFalse(locks.is_syncing(source))

    def test_stale_flag_is_reclaimed(self):
        source = _source()
        old = timezone.now() - timedelta(hours=4)
        Source.objects.filter(pk=source.pk).update(
            is_syncing=True, sync_started_at=old
        )
        self.assertTrue(locks.acquire_sync_lock(source))
        source.refresh_from_db()
        self.assertTrue(source.is_syncing)
        self.assertGreater(source.sync_started_at, old)

    def test_fresh_flag_is_not_reclaimed(self):
        source = _source()
        Source.objects.filter(pk=source.pk).update(
            is_syncing=True, sync_started_at=timezone.now()
        )
        self.assertFalse(locks.acquire_sync_lock(source))


class ProcessLockTests(TestCase):
    def test_acquire_and_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = locks.acquire_process_lock(tmp)
            self.assertIsNotNone(path)
            self.assertTrue(Path(path).exists())
            locks.release_process_lock(path)
            self.assertFalse(Path(path).exists())

    def test_second_acquire_refuses_while_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = locks.acquire_process_lock(tmp)
            self.assertIsNotNone(first)
            # The lock holds this test process's PID, which is alive.
            self.assertIsNone(locks.acquire_process_lock(tmp))
            locks.release_process_lock(first)

    def test_stale_lock_is_reclaimed(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            stale = directory / "run_scheduler.lock"
            stale.write_text(
                json.dumps(
                    {
                        "pid": 999999,  # no such process
                        "started_at": timezone.now().isoformat(),
                    }
                ),
                encoding="utf-8",
            )
            path = locks.acquire_process_lock(tmp)
            self.assertIsNotNone(path)
            locks.release_process_lock(path)

    def test_unreadable_lock_is_treated_as_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "run_scheduler.lock").write_text(
                "not json at all", encoding="utf-8"
            )
            path = locks.acquire_process_lock(tmp)
            self.assertIsNotNone(path)
            locks.release_process_lock(path)

    def test_read_process_lock_returns_live_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = locks.acquire_process_lock(tmp)
            data = locks.read_process_lock(tmp)
            self.assertEqual(data["pid"], os.getpid())
            locks.release_process_lock(path)
            self.assertIsNone(locks.read_process_lock(tmp))
