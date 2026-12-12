from rest_framework.response import Response
from rest_framework.views import APIView

from . import data_sources, services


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
