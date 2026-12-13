from django.urls import path

from .views import CustomerInsightsView, DataSourcesView, OverviewView, RetentionSummaryView

urlpatterns = [
    path("overview/", OverviewView.as_view(), name="analytics-overview"),
    path("customer-insights/", CustomerInsightsView.as_view(), name="analytics-customer-insights"),
    path("data-sources/", DataSourcesView.as_view(), name="analytics-data-sources"),
    path("retention-summary/", RetentionSummaryView.as_view(), name="analytics-retention-summary"),
]
