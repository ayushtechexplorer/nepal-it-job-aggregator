"""Maps Source rows to scraper classes.

Refuses to return a scraper for a Prohibited / Permission-required /
Unknown source, or for a disabled source — the guard lives here as
well as in BaseScraper, so no caller can collect from a forbidden
source by accident.
"""

from __future__ import annotations

from jobs.models import COLLECTABLE_PERMISSIONS, Source
from scrapers.base_scraper import (
    BaseScraper,
    SourceDisabled,
    SourceNotCollectable,
    SourceNotRegistered,
)

_REGISTRY: dict[str, type[BaseScraper]] = {}


def register(source_name: str):
    """Decorator: register a scraper class under a source name."""

    def decorator(cls: type[BaseScraper]) -> type[BaseScraper]:
        _REGISTRY[source_name] = cls
        return cls

    return decorator


def get_scraper(source: Source, dry_run: bool = False) -> BaseScraper:
    """Scraper instance for a Source row, after the permission guards."""
    if source.permission_status not in COLLECTABLE_PERMISSIONS:
        raise SourceNotCollectable(
            f"{source.source_name} has permission status "
            f"{source.permission_status!r}; automated collection is not "
            "permitted."
        )
    if not source.is_enabled:
        raise SourceDisabled(
            f"{source.source_name} is disabled; enable it in the admin "
            "before collecting."
        )
    cls = _REGISTRY.get(source.source_name)
    if cls is None:
        raise SourceNotRegistered(
            f"No scraper is registered for {source.source_name!r}."
        )
    return cls(source, dry_run=dry_run)


def registered_sources() -> list[str]:
    """Names with a scraper implementation."""
    return sorted(_REGISTRY)


def get_scraper_class(source_name: str) -> type[BaseScraper] | None:
    """The registered scraper class for a source name, or None.

    Name matching is case-insensitive ("himalayas" finds "Himalayas").
    """
    wanted = (source_name or "").strip().lower()
    for name, cls in _REGISTRY.items():
        if name.lower() == wanted:
            return cls
    return None


# Importing the sources package registers each scraper.
from scrapers.sources import (  # noqa: E402,F401
    himalayas,
    internsathi,
    jobaxle,
    jobicy,
    jobsnepal,
    kumarijob,
    merojob,
    merorojgari,
    remoteok,
    remotive,
    sathijob,
    weworkremotely,
    workingnomads,
)
