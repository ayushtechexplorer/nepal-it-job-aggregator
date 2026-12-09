"""Re-run the classification rules over every stored job.

Usage:
    python manage.py reclassify_jobs --dry-run
    python manage.py reclassify_jobs

Re-reads each Job's title + description + required skills +
requirements through ``scrapers.normalizer.classify_with_confidence``
and re-derives its location (from the preserved original location
text when present, else the stored location) and work arrangement,
updating ``job_category``, ``classification_confidence``,
``location``, ``original_location`` and ``work_arrangement`` only
when something changes. Nothing else on the row is touched, and no
job is ever dropped — a listing that fits none of the 8 categories
lands in "Other IT Roles" with low confidence. --dry-run reports
the before/after counts without writing anything.

Reclassify only when source info or the rules change — this command
is the mechanism for that; it is not run on every sync.
"""

from __future__ import annotations

from collections import Counter

from django.core.management.base import BaseCommand

from jobs.models import Job, JobCategory
from scrapers import normalizer


def _counts(field: str) -> Counter:
    return Counter(Job.objects.values_list(field, flat=True))


def _print_counts(stdout, label: str, counts: Counter, order: list[str]) -> None:
    stdout.write(f"{label}:")
    total = 0
    for value in order + [c for c in counts if c not in order]:
        count = counts.get(value, 0)
        if count:
            stdout.write(f"  {value}: {count}")
            total += count
    stdout.write(f"  Total: {total}")


class Command(BaseCommand):
    help = "Re-classify every stored job with the current rules."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would change; write nothing.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        category_order = [c.value for c in JobCategory]
        before_cat = _counts("job_category")
        before_loc = _counts("location")
        before_arr = _counts("work_arrangement")
        _print_counts(self.stdout, "Categories before", before_cat, category_order)
        _print_counts(self.stdout, "Locations before", before_loc, [])
        _print_counts(self.stdout, "Work modes before", before_arr, [])

        changed = 0
        new_cat = Counter(before_cat)
        new_loc = Counter(before_loc)
        new_arr = Counter(before_arr)
        low_confidence = 0
        updates: list[dict] = []
        for job in Job.objects.only(
            "id", "title", "description", "requirements",
            "required_skills", "job_category", "classification_confidence",
            "location", "original_location", "work_arrangement",
        ):
            new_category, confidence = normalizer.classify_with_confidence(
                job.title,
                job.description,
                job.required_skills,
                job.requirements,
            )
            # The original location text is the source of truth for
            # the remap; for rows collected before it was stored,
            # the stored location is the best available original.
            original = job.original_location or job.location
            new_location = normalizer.normalize_location(original)
            new_arrangement = normalizer.classify_work_arrangement(
                original, job.description
            )
            if confidence == "low":
                low_confidence += 1
            fields = {}
            if new_category != job.job_category:
                fields["job_category"] = new_category
            if confidence != job.classification_confidence:
                fields["classification_confidence"] = confidence
            if new_location != job.location:
                fields["location"] = new_location
            if original != job.original_location:
                fields["original_location"] = original
            if new_arrangement != job.work_arrangement:
                fields["work_arrangement"] = new_arrangement
            if fields:
                changed += 1
                new_cat[job.job_category] -= 1
                new_cat[new_category] += 1
                new_loc[job.location] -= 1
                new_loc[new_location] += 1
                new_arr[job.work_arrangement] -= 1
                new_arr[new_arrangement] += 1
                updates.append({"id": job.id, **fields})

        if dry_run:
            self.stdout.write(f"Would change: {changed} job(s).")
        else:
            for update in updates:
                job_id = update.pop("id")
                Job.objects.filter(pk=job_id).update(**update)
            self.stdout.write(f"Changed: {changed} job(s).")
        self.stdout.write(
            f"Low-confidence classifications: {low_confidence} job(s)."
        )

        label = "After (projected)" if dry_run else "After"
        _print_counts(self.stdout, f"Categories {label}", new_cat, category_order)
        _print_counts(self.stdout, f"Locations {label}", new_loc, [])
        _print_counts(self.stdout, f"Work modes {label}", new_arr, [])
        if dry_run:
            self.stdout.write("Dry run — nothing was written.")
