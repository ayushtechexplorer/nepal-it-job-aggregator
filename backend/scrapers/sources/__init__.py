"""One scraper module per source.

Modules register themselves with ``scrapers.source_registry`` via the
``@register`` decorator when imported. The registry imports them.
"""
