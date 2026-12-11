"""Pagination for the API (Phase 4).

Page size 20 by default (architecture §7), the client may ask for up to
100 per page. No unbounded lists — every list endpoint is paginated.
"""

from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
