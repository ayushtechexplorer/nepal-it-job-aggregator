"""API URL routing (Phase 4).

/api/jobs/… /api/sources/… /api/bookmarks/… /api/applications/…
plus the dashboard statistics endpoint.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"jobs", views.JobViewSet, basename="job")
router.register(r"sources", views.SourceViewSet, basename="source")
router.register(r"bookmarks", views.SavedJobViewSet, basename="bookmark")
router.register(r"applications", views.ApplicationViewSet, basename="application")

urlpatterns = [
    path("", include(router.urls)),
    path(
        "dashboard/statistics/",
        views.dashboard_statistics,
        name="dashboard-statistics",
    ),
    path("meta/", views.filter_metadata, name="filter-metadata"),
]
