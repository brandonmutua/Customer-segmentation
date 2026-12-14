import logging

from django.http import HttpResponse
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle
from rest_framework.views import APIView

from predictions.services import SnapshotNotFound

from . import exports
from .export_serializers import EXPORT_QUERIES, describe_field

logger = logging.getLogger(__name__)


class IgnoreClientContentNegotiation(BaseContentNegotiation):
    """Downloads are always CSV (and errors always JSON), whatever the client's Accept header says."""

    def select_parser(self, request, parsers):
        return parsers[0]

    def select_renderer(self, request, renderers, format_suffix=None):
        return (renderers[0], renderers[0].media_type)


def describe_exports() -> dict:
    items = []
    for spec in exports.EXPORTS.values():
        fields = EXPORT_QUERIES[spec.key]().fields
        items.append(
            {
                "key": spec.key,
                "title": spec.title,
                "description": spec.description,
                "path": f"/api/analytics/exports/{spec.key}.csv",
                "filters": [describe_field(name, field) for name, field in fields.items()],
                "columns": [{"name": c.header, "description": c.description} for c in spec.columns],
                "notes": list(spec.notes),
            }
        )
    limit = exports.max_rows()
    return {
        "max_rows": limit,
        "exports": items,
        "notes": [
            "A download contains the same data as the matching list, without pagination. Filters and sort orders "
            "work the same way.",
            "Files are UTF-8 comma-separated text with a header row. An empty cell means the value is missing; "
            "it is never zero.",
            "Text that starts with = + - or @ is written with a leading apostrophe so spreadsheets do not run it "
            "as a formula. Numbers are written as numbers.",
            f"A file with more than {limit:,} rows is refused (error code export_too_large). Narrow it with the filters.",
            "Files are built when you ask for them. Nothing is stored.",
            "Amounts in the Olist files are in Brazilian real (_brl). The CLV file uses a separate dataset and "
            "amounts in pounds sterling (_gbp). Never add the two together.",
        ],
    }


class ExportIndexView(APIView):
    """GET /api/analytics/exports/ - the available CSV downloads, their filters and column descriptions."""

    def get(self, request):
        return Response(describe_exports())


class ExportDownloadView(APIView):
    """GET /api/analytics/exports/{key}.csv - one CSV download."""

    content_negotiation_class = IgnoreClientContentNegotiation
    throttle_classes = [AnonRateThrottle, ScopedRateThrottle]
    throttle_scope = "exports"

    def get(self, request, name):
        spec = exports.EXPORTS.get(name)
        if spec is None:
            raise NotFound("Export not found.")
        query = EXPORT_QUERIES[name](data=request.query_params)
        query.is_valid(raise_exception=True)

        try:
            prepared = spec.prepare(query.validated_data)
            body, row_count = exports.render_csv(spec, prepared)
        except SnapshotNotFound as exc:
            return Response(
                {"detail": str(exc), "code": "unknown_snapshot", "available_snapshots": exc.available},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except exports.ExportTooLarge as exc:
            return Response(
                {"detail": f"{exc} Narrow it with the filters.", "code": "export_too_large"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except exports.UNAVAILABLE_ERRORS:
            logger.exception("CSV export '%s' failed", name)
            return Response(
                {"detail": "The export is temporarily unavailable.", "code": "service_unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        response = HttpResponse(body, content_type=exports.CSV_CONTENT_TYPE)
        response["Content-Disposition"] = f'attachment; filename="{prepared.filename}"'
        response["X-Export-Row-Count"] = str(row_count)
        return response
