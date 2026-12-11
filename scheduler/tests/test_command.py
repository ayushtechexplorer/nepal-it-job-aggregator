"""Tests for the run_scheduler management command (Phase 6).

The long-running mode is never started in tests — the process lock
and the --once path are exercised directly instead.
"""

import tempfile
from unittest import mock

from django.apps import AppConfig
from django.core.management import CommandError, call_command
from django.test import TestCase

from scheduler import locks
from scheduler.apps import SchedulerConfig


class CommandTests(TestCase):
    def test_once_runs_all_sources_once(self):
        with mock.patch(
            "scheduler.runner.run_all_once", return_value={}
        ) as mock_run:
            call_command("run_scheduler", "--once")
        mock_run.assert_called_once_with(None)

    def test_once_with_source_filter(self):
        with mock.patch(
            "scheduler.runner.run_all_once", return_value={}
        ) as mock_run:
            call_command("run_scheduler", "--once", "--source", "himalayas")
        mock_run.assert_called_once_with("himalayas")

    def test_source_without_once_is_an_error(self):
        with self.assertRaises(CommandError):
            call_command("run_scheduler", "--source", "himalayas")

    def test_second_process_refuses_when_lock_is_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path = locks.acquire_process_lock(tmp)
            self.assertIsNotNone(lock_path)
            try:
                with self.assertRaises(SystemExit) as caught:
                    call_command("run_scheduler", "--lock-dir", tmp)
                self.assertEqual(caught.exception.code, 1)
            finally:
                locks.release_process_lock(lock_path)

    def test_scheduler_never_autostarts(self):
        """The app config must not override ready(): nothing in this
        app may start a scheduler on import, runserver, or reload."""
        self.assertIs(SchedulerConfig.ready, AppConfig.ready)
