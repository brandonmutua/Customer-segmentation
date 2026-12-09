import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import CLVCustomerSerializer, CLVListQuerySerializer

logger = logging.getLogger(__name__)

UNAVAILABLE = {"detail": "CLV data is temporarily unavailable.", "code": "service_unavailable"}


class CLVListView(APIView):
    """GET /api/clv/ - paginated CLV scores (Online Retail II dataset)."""

    def get(self, request):
        query = CLVListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        ordering = params["ordering"]

        try:
            total, rows = services.list_clv(
                limit=params["limit"],
                offset=params["offset"],
                sort_column=ordering.lstrip("-"),
                descending=ordering.startswith("-"),
                tier=params.get("tier"),
                customer_id=params.get("customer_id"),
            )
            metadata = services.clv_metadata()
        except services.CLVUnavailable:
            logger.exception("CLV list failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        return Response(
            {
                "count": total,
                "limit": params["limit"],
                "offset": params["offset"],
                "metadata": metadata,
                "results": CLVCustomerSerializer(rows, many=True).data,
            }
        )


class CLVSummaryView(APIView):
    """GET /api/clv/summary/ - CLV by tier plus the recorded holdout evaluation."""

    def get(self, request):
        try:
            summary = services.clv_summary()
        except services.CLVUnavailable:
            logger.exception("CLV summary failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(summary)
