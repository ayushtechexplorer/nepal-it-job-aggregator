"""Run the job-collection scheduler (Phase 6).

Usage (third terminal, from the repo root):

    cd backend
    python manage.py run_scheduler            # long-running: hourly ticks
    python manage.py run_scheduler --once     # one tick per source, then exit
    python manage.py run_scheduler --once --source himalayas

This is a SEPARATE process — it never starts with ``runserver`` and
Django's autoreloader never starts it. A second ``run_scheduler``
process that finds the first one's lock refuses to start. ``--once``
skips the process lock (the per-source lock still prevents overlap).
"""

from __future__ import annotations

import signal
import sys
import time

from django.core.management.base import BaseCommand, CommandError

from scheduler import locks, runner


class Command(BaseCommand):
    help = (
        "Run the APScheduler job collector in its own process. "
        "Collects each enabled, collectable source on its own interval."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Run each enabled source once, then exit.",
        )
        parser.add_argument(
            "--source",
            default=None,
            help="Only this source (with --once).",
        )
        parser.add_argument(
            "--lock-dir",
            default=None,
            help="Directory for the process lock file.",
        )

    def handle(self, *args, **options):
        if options["source"] and not options["once"]:
            raise CommandError("--source only works together with --once.")

        lock_path = None
        if not options["once"]:
            lock_path = locks.acquire_process_lock(options["lock_dir"])
            if lock_path is None:
                existing = locks.read_process_lock(options["lock_dir"])
                pid = (existing or {}).get("pid", "?")
                self.stdout.write(
                    self.style.ERROR(
                        "Another scheduler is already running "
                        f"(PID {pid}). Refusing to start a second one."
                    )
                )
                raise SystemExit(1)

        try:
            if options["once"]:
                self._run_once(options["source"])
                return
            self._run_forever()
        finally:
            locks.release_process_lock(lock_path)

    def _run_once(self, source_name):
        results = runner.run_all_once(source_name)
        if not results:
            self.stdout.write("No enabled, collectable sources to run.")
            return
        for name, outcome in results.items():
            result = outcome.get("result") or {}
            self.stdout.write(
                f"[{name}] status={outcome.get('status')} "
                f"found={result.get('jobs_found', 0)} "
                f"added={result.get('jobs_added', 0)} "
                f"duplicates={result.get('duplicates_found', 0)} "
                f"errors={result.get('errors', 0)}"
            )
            if outcome.get("expiry"):
                self.stdout.write(f"[{name}] expiry: {outcome['expiry']}")
            if outcome.get("reason"):
                self.stdout.write(f"[{name}] skipped: {outcome['reason']}")

    def _run_forever(self):
        scheduler = runner.build_scheduler()
        scheduler.start()
        jobs = [
            job.id for job in scheduler.get_jobs() if job.id != "reconcile"
        ]
        self.stdout.write(
            "Scheduler started. Sources scheduled: "
            + (", ".join(jobs) if jobs else "none (enable a source first)")
            + ". Press Ctrl+C to stop."
        )

        def _stop(signum, frame):  # noqa: ARG001 - signal handler signature
            raise KeyboardInterrupt

        previous_sigint = signal.signal(signal.SIGINT, _stop)
        previous_sigterm = signal.signal(signal.SIGTERM, _stop)
        try:
            while True:
                time.sleep(60)
        except KeyboardInterrupt:
            self.stdout.write("Stopping scheduler…")
        finally:
            signal.signal(signal.SIGINT, previous_sigint)
            signal.signal(signal.SIGTERM, previous_sigterm)
            scheduler.shutdown(wait=False)
            self.stdout.write("Scheduler stopped.")
