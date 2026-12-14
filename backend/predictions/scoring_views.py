import logging

from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle
from rest_framework.views import APIView

from . import scoring

logger = logging.getLogger(__name__)

UNAVAILABLE = {"detail": "Prediction data is temporarily unavailable.", "code": "service_unavailable"}


class InputSchemaView(APIView):
    """GET /api/predictions/input-schema/ - the features each model needs, their observed ranges, limits and an example row."""

    def get(self, request):
        try:
            payload = scoring.input_schema()
        except scoring.UNAVAILABLE_ERRORS:
            logger.exception("Input schema request failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(payload)


class ScoreView(APIView):
    """POST /api/predictions/score/ - score rows of typed-in or parsed values. Nothing is stored."""

    parser_classes = [JSONParser]
    throttle_classes = [AnonRateThrottle, ScopedRateThrottle]
    throttle_scope = "scoring"

    def post(self, request):
        # Checked before the body is read, so an oversized body is never parsed.
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        limit = scoring.max_body_bytes()
        if length > limit:
            return Response(
                {"detail": f"The request body is larger than the limit of {limit:,} bytes.", "code": "payload_too_large"},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        try:
            payload = scoring.score_request(request.data)
        except scoring.ScoreRequestError as exc:
            body = {"detail": exc.detail, "code": exc.code}
            if exc.errors is not None:
                body["errors"] = exc.errors
            return Response(body, status=status.HTTP_400_BAD_REQUEST)
        except scoring.UNAVAILABLE_ERRORS:
            logger.exception("Scoring request failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(payload)
