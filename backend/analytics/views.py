import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import cohorts, data_sources, retention, services

logger = logging.getLogger(__name__)


class OverviewView(APIView):
    """GET /api/analytics/overview/ - dashboard panels, each with its own status."""

    def get(self, request):
        return Response(services.overview())


class CustomerInsightsView(APIView):
    """GET /api/analytics/customer-insights/ - descriptive findings with statements and caveats."""

    def get(self, request):
        return Response(services.customer_insights())


class DataSourcesView(APIView):
    """GET /api/analytics/data-sources/ - the data and models behind the API, with consistency checks."""

    def get(self, request):
        return Response(data_sources.describe_data_sources())


class RetentionSummaryView(APIView):
    """GET /api/analytics/retention-summary/ - segments needing attention and the scores across segments."""

    def get(self, request):
        try:
            payload = retention.retention_summary()
        except retention.UNAVAILABLE_ERRORS:
            logger.exception("Retention summary failed")
            return Response(
                {"detail": "Retention data is temporarily unavailable.", "code": "service_unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(payload)


class CohortsView(APIView):
    """GET /api/analytics/cohorts/ - how many customers of each first-order month bought again, month by month."""

    def get(self, request):
        try:
            payload = cohorts.cohort_retention()
        except cohorts.UNAVAILABLE_ERRORS:
            logger.exception("Cohort retention failed")
            return Response(
                {"detail": "Cohort data is temporarily unavailable.", "code": "service_unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(payload)
