"""Views for the site's pages.

Django serves the single templates/index.html page and the API on the
same port, so the site is same-origin and needs no CORS setup and no
separate dev server. Photos live in static/images/.
"""
from django.shortcuts import render


def index(request):
    """Serve the single-page frontend."""
    return render(request, "index.html")
