"""Scheduler app (Phase 6).

Owns the APScheduler wiring, the per-source sync lock, expiry rules,
and the ``run_scheduler`` management command. It starts nothing on
import and nothing in ``AppConfig.ready`` — the scheduler runs only
when ``python manage.py run_scheduler`` is invoked in its own process,
never inside ``runserver``.
"""

__all__: list[str] = []
