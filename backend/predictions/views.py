import logging

from django.db import DatabaseError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import (
    CompareQuerySerializer,
    ComparePredictionSerializer,
    LightGBMPredictionSerializer,
    LogisticPredictionSerializer,
    PredictionQuerySerializer,
)

logger = logging.getLogger(__name__)

UNAVAILABLE = {"detail": "Prediction data is temporarily unavailable.", "code": "service_unavailable"}
MODEL_INFO = {
    "logistic": {"name": "Logistic Regression", "role": "reference"},
    "lightgbm": {"name": "LightGBM", "role": "challenger"},
}


def sort_spec(ordering: str, model_key: str | None) -> tuple[str, bool]:
    """Translate an ordering choice such as '-score' into (column, descending)."""
    descending = ordering.startswith("-")
    column = ordering.lstrip("-")
    if column == "score":
        column = f"{model_key}_score"
    return column, descending


class PredictionListView(APIView):
    """Shared behaviour for the three paginated prediction endpoints."""

    query_class = PredictionQuerySerializer
    row_class = None
    model_key = None  # "logistic", "lightgbm", or None to compare both

    def get(self, request):
        query = self.query_class(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        try:
            snapshot = services.resolve_snapshot(params.get("snapshot"))
            column, descending = sort_spec(params["ordering"], self.model_key)
            total, rows = services.list_predictions(
                snapshot=snapshot,
                limit=params["limit"],
                offset=params["offset"],
                sort_column=column,
                descending=descending,
                customer_id=params.get("customer_id"),
            )
            metadata = services.prediction_metadata(
                snapshot, include_comparison=self.model_key is None
            )
        except services.SnapshotNotFound as exc:
            return Response(
                {"detail": str(exc), "code": "unknown_snapshot", "available_snapshots": exc.available},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except (DatabaseError, services.PredictionsUnavailable):
            logger.exception("Prediction request failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        if self.model_key:
            metadata["model"] = MODEL_INFO[self.model_key]
        else:
            metadata["models"] = list(MODEL_INFO.values())

        return Response(
            {
                "count": total,
                "limit": params["limit"],
                "offset": params["offset"],
                "metadata": metadata,
                "results": self.row_class(rows, many=True).data,
            }
        )


class RepeatPurchaseView(PredictionListView):
    """GET /api/predictions/repeat-purchase/ - Logistic Regression (reference model)."""

    row_class = LogisticPredictionSerializer
    model_key = "logistic"


class ChallengerView(PredictionListView):
    """GET /api/predictions/challenger/ - LightGBM (challenger model)."""

    row_class = LightGBMPredictionSerializer
    model_key = "lightgbm"


class CompareView(PredictionListView):
    """GET /api/predictions/compare/ - both models side by side."""

    query_class = CompareQuerySerializer
    row_class = ComparePredictionSerializer
    model_key = None


class ModelPerformanceView(APIView):
    """GET /api/predictions/models/ - recorded evaluation metrics and their provenance."""

    def get(self, request):
        try:
            payload = services.model_performance()
        except services.PredictionsUnavailable:
            logger.exception("Model performance request failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(payload)
