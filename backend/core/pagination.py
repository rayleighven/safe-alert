from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    """Project-wide list pagination.

    Every list endpoint returns ``{count, next, previous, results}`` by
    default. Callers may request up to 200 rows with ``?page_size=``; larger
    values are clamped instead of allowing a full-table download.
    """

    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 200
