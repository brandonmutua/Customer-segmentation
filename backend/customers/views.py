
import logging

from django.db import DatabaseError
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from segmentation import services as segmentation_services

from . import services
from .serializers import (
    CustomerDetailSerializer,
    CustomerListQuerySerializer,
    CustomerSerializer,
)

logger = logging.getLogger(__name__)

UNAVAILABLE = {"detail": "The customer data is temporarily unavailable."}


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
    """GET /api/customers/<id>/ - profile, RFM segment, K-Means inputs and recent orders."""

    def get(self, request, customer_id):
        try:
            detail = services.get_customer_detail(customer_id)
        except DatabaseError:
            logger.exception("Customer detail query failed")
            return Response(UNAVAILABLE, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        if detail is None:
            raise NotFound("Customer not found.")

        # A segmentation problem should not break the whole customer page,
        # but it must be reported explicitly and never look like "no segment".
        try:
            rfm = segmentation_services.get_customer_rfm(customer_id)
            detail["rfm"] = rfm
            detail["rfm_status"] = "available" if rfm else "not_in_snapshot"
        except (DatabaseError, segmentation_services.RFMUnavailable):
            logger.exception("RFM lookup failed for a customer detail request")
            detail["rfm"] = None
            detail["rfm_status"] = "unavailable"

        return Response(CustomerDetailSerializer(detail).data)