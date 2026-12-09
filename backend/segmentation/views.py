import logging

from django.db import DatabaseError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import kmeans_service, services
from .serializers import (
    KMeansCustomerSerializer,
    KMeansListQuerySerializer,
    RFMCustomerSerializer,
    RFMListQuerySerializer,
)

logger = logging.getLogger(__name__)

UNAVAILABLE = {"detail": "Segmentation data is temporarily unavailable.", "code": "service_unavailable"}


class RFMListView(APIView):
    """GET /api/segmentation/rfm/ - paginated RFM scores and segments."""

    def get(self, request):
        query = RFMListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        try:
            total, rows = services.list_rfm_customers(**params)
            metadata = services.rfm_metadata()
        except (DatabaseError, services.RFMUnavailable):
            logger.exception("RFM list failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        return Response(
            {
                "count": total,
                "limit": params["limit"],
                "offset": params["offset"],
                "metadata": metadata,
                "results": RFMCustomerSerializer(rows, many=True).data,
            }
        )


class RFMSummaryView(APIView):
    """GET /api/segmentation/rfm/summary/ - customers and value by segment."""

    def get(self, request):
        try:
            summary = services.rfm_summary()
        except (DatabaseError, services.RFMUnavailable):
            logger.exception("RFM summary failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(summary)


class KMeansListView(APIView):
    """GET /api/segmentation/kmeans/ - paginated K-Means cluster assignments."""

    def get(self, request):
        query = KMeansListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        try:
            total, rows = kmeans_service.list_kmeans_customers(**params)
            metadata = kmeans_service.kmeans_metadata()
        except (DatabaseError, kmeans_service.KMeansUnavailable):
            logger.exception("K-Means list failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        return Response(
            {
                "count": total,
                "limit": params["limit"],
                "offset": params["offset"],
                "metadata": metadata,
                "results": KMeansCustomerSerializer(rows, many=True).data,
            }
        )


class KMeansSummaryView(APIView):
    """GET /api/segmentation/kmeans/summary/ - profile of each cluster."""

    def get(self, request):
        try:
            summary = kmeans_service.kmeans_summary()
        except (DatabaseError, kmeans_service.KMeansUnavailable):
            logger.exception("K-Means summary failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(summary)
