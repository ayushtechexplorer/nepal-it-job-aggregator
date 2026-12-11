"""URL configuration for Nepal IT Job Finder."""
from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),
    # The single-page frontend, served by Django itself.
    # Photos in static/images/ are served at /static/images/ by
    # runserver in dev (django.contrib.staticfiles).
    path('', views.index, name='frontend'),
]
