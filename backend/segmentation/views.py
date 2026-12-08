from django.shortcuts import render

# Create your views here.
import logging

from django.db import DatabaseError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import CustomerListQuerySerializer, CustomerSerializer

logger = logging.getLogger(__name__)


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
            return Response(
                {"detail": "The customer data is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                "count": total,
                "limit": params["limit"],
                "offset": params["offset"],
                "results": CustomerSerializer(rows, many=True).data,
            }
        )