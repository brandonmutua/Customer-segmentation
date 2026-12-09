from rest_framework.response import Response
from rest_framework.views import APIView

from . import services


class OverviewView(APIView):
    """GET /api/analytics/overview/ - dashboard panels, each with its own status."""

    def get(self, request):
        return Response(services.overview())


class CustomerInsightsView(APIView):
    """GET /api/analytics/customer-insights/ - descriptive findings with statements and caveats."""

    def get(self, request):
        return Response(services.customer_insights())
