"""Scraper package.

One module per source lives in ``scrapers/sources/``. Only sources with
verdict Authorized or Public access permitted in
``docs/source-inventory.md`` may have a module here.

Import ``scrapers.source_registry`` to load the registered scrapers.
"""

__all__: list[str] = []
