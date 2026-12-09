"""Collect jobs from a permitted source.

Usage:
    python manage.py collect_jobs --source himalayas
    python manage.py collect_jobs --source himalayas --max-jobs 20 --max-pages 1
    python manage.py collect_jobs --source himalayas --dry-run
    python manage.py collect_jobs --source himalayas --fixture tests/fixtures/himalayas_sample.json

--dry-run parses, normalizes and validates without writing anything.
--fixture reads a saved API envelope instead of the network (for tests
and for checking a parse without hitting the live API).

If no Source row exists for a registered source, one is created with
the permission status the scraper declares — but only when that status
allows collection. Prohibited / Permission-required / Unknown sources
are never auto-created or collected.
"""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from jobs.models import COLLECTABLE_PERMISSIONS, Source
from scrapers import source_registry
from scrapers.base_scraper import SourceNotCollectable


class Command(BaseCommand):
    help = "Collect jobs from a permitted source into the database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            default="himalayas",
            help="Source name as registered (default: himalayas).",
        )
        parser.add_argument(
            "--max-jobs",
            type=int,
            default=100,
            help="Maximum jobs to keep from this run (default: 100).",
        )
        parser.add_argument(
            "--max-pages",
            type=int,
            default=5,
            help="Maximum API pages to walk (default: 5).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Parse and validate only; write nothing to the database.",
        )
        parser.add_argument(
            "--fixture",
            default=None,
            help="Path to a saved API JSON envelope; no network is used.",
        )

    def handle(self, *args, **options):
        source_name = options["source"]
        scraper_cls = source_registry.get_scraper_class(source_name)
        if scraper_cls is None:
            raise CommandError(
                f"No scraper is registered for {source_name!r}. "
                f"Registered: {', '.join(source_registry.registered_sources()) or 'none'}"
            )

        source = Source.objects.filter(source_name__iexact=source_name).first()
        if source is None:
            if scraper_cls.permission_status not in COLLECTABLE_PERMISSIONS:
                raise CommandError(
                    f"Refusing to create {source_name!r}: its permission "
                    f"status is {scraper_cls.permission_status!r}."
                )
            source = Source.objects.create(
                source_name=scraper_cls.source_name,
                base_url=scraper_cls.base_url,
                source_type=scraper_cls.source_type,
                collection_method=scraper_cls.collection_method,
                permission_status=scraper_cls.permission_status,
                is_enabled=True,
                collection_interval=scraper_cls.default_collection_interval,
            )
            self.stdout.write(f"Created Source row for {source.source_name}.")

        scraper = source_registry.get_scraper(source, dry_run=options["dry_run"])
        if hasattr(scraper, "max_jobs"):
            scraper.max_jobs = options["max_jobs"]
        if hasattr(scraper, "max_pages"):
            scraper.max_pages = options["max_pages"]

        if options["fixture"]:
            with open(options["fixture"], encoding="utf-8") as handle:
                envelope = json.load(handle)
            scraper._get = lambda url, params=None: envelope  # noqa: SLF001

        if scraper.attribution:
            self.stdout.write(f"{scraper.attribution} — {scraper.attribution_url}")

        try:
            result = scraper.collect()
        except SourceNotCollectable as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            f"[{source.source_name}] status={result['status']} "
            f"found={result['jobs_found']} added={result['jobs_added']} "
            f"duplicates={result['duplicates_found']} "
            f"errors={result['errors']} "
            f"({result['duration_seconds']:.1f}s)"
        )
        if result["error_message"]:
            self.stdout.write(f"Note: {result['error_message']}")
        if options["dry_run"]:
            self.stdout.write("Dry run — nothing was written.")
