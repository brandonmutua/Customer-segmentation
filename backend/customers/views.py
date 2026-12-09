import logging

from django.db import DatabaseError
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from predictions import services as prediction_services
from segmentation import kmeans_service
from segmentation import services as segmentation_services

from . import services
from .serializers import (
    CustomerDetailSerializer,
    CustomerListQuerySerializer,
    CustomerSerializer,
)

logger = logging.getLogger(__name__)

UNAVAILABLE = {"detail": "The customer data is temporarily unavailable.", "code": "service_unavailable"}


def attach_segment(detail: dict, key: str, lookup, errors: tuple) -> None:
    """Add one segmentation section and its status to the customer detail.

    A segmentation failure must not break the whole customer page, but it must be
    reported as 'unavailable' and never look like an ordinary missing segment.
    """
    try:
        value = lookup(detail["customer_unique_id"])
    except errors:
        logger.exception("%s lookup failed for a customer detail request", key)
        value, state = None, "unavailable"
    else:
        state = "available" if value else "not_in_snapshot"
    detail[key] = value
    detail[f"{key}_status"] = state


class CustomerListView(APIView):
    """GET /api/customers/ - paginated customer list with simple filters."""

    def get(self, request):
        query = CustomerListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)  # invalid input -> automatic 400 response
        params = query.validated_data

        try:
            total, rows = services.list_customers(**params)
        except DatabaseError:
            logger.exception("Customer list query failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        return Response(
            {
                "count": total,
                "limit": params["limit"],
                "offset": params["offset"],
                "results": CustomerSerializer(rows, many=True).data,
            }
        )


class CustomerDetailView(APIView):
    """GET /api/customers/<id>/ - profile, RFM, K-Means, K-Means inputs and recent orders."""

    def get(self, request, customer_id):
        try:
            detail = services.get_customer_detail(customer_id)
        except DatabaseError:
            logger.exception("Customer detail query failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        if detail is None:
            raise NotFound("Customer not found.")

        attach_segment(
            detail, "rfm", segmentation_services.get_customer_rfm,
            (DatabaseError, segmentation_services.RFMUnavailable),
        )
        attach_segment(
            detail, "kmeans", kmeans_service.get_customer_kmeans,
            (DatabaseError, kmeans_service.KMeansUnavailable),
        )
        attach_segment(
            detail, "predictions", prediction_services.get_customer_predictions,
            (DatabaseError, prediction_services.PredictionsUnavailable),
        )
        return Response(CustomerDetailSerializer(detail).data)
