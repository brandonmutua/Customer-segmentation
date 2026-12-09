"""One JSON error format for the whole API: {"detail": ..., "code": ...}.

Validation errors add "errors" (per parameter). Unexpected errors are logged in full on the
server and answered with a generic message, so internals never reach the client.
"""

import logging

from django.http import JsonResponse
from django.views.defaults import page_not_found, server_error
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)

STATUS_CODES = {
    400: "bad_request",
    401: "not_authenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    406: "not_acceptable",
    415: "unsupported_media_type",
    429: "throttled",
}


def api_exception_handler(exc, context):
    """DRF exception handler: reshape known errors, turn unexpected ones into a safe 500."""
    response = drf_exception_handler(exc, context)
    if response is None:
        logger.error("Unhandled error in an API view", exc_info=exc)
        return Response(
            {"detail": "An unexpected error occurred.", "code": "server_error"}, status=500
        )

    if isinstance(exc, ValidationError):
        response.data = {
            "detail": "Invalid request parameters.",
            "code": "validation_error",
            "errors": response.data,
        }
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        response.data = {
            "detail": str(detail or "The request could not be completed."),
            "code": STATUS_CODES.get(response.status_code, "error"),
        }
    return response


def json_not_found(request, exception=None):
    """404 handler: JSON for /api/ paths, Django's normal page elsewhere."""
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "Endpoint not found.", "code": "not_found"}, status=404)
    return page_not_found(request, exception)


def json_server_error(request):
    """500 handler for errors outside DRF views (for example in middleware)."""
    if request.path.startswith("/api/"):
        return JsonResponse(
            {"detail": "An unexpected error occurred.", "code": "server_error"}, status=500
        )
    return server_error(request)
