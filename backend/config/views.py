"""Views that serve the frontend page.

Django is the only server now: it serves the single frontend/index.html
page and its photos on the same port as the API, so the site is
same-origin and needs no CORS setup and no separate dev server.
"""
from django.conf import settings
from django.http import Http404, HttpResponse


def index(request):
    """Serve frontend/index.html, read fresh on every request."""
    index_path = settings.FRONTEND_DIR / "index.html"
    try:
        html = index_path.read_bytes()
    except OSError:
        raise Http404("Frontend page not found")
    return HttpResponse(html, content_type="text/html")
