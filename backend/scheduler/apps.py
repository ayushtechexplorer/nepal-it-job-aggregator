"""Django app config for the scheduler (Phase 6).

Deliberately no ``ready()`` override: the scheduler must never start
automatically — not on ``runserver``, not on the autoreloader, not on
import. The only entry point is ``python manage.py run_scheduler``.
"""

from django.apps import AppConfig


class SchedulerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "scheduler"
