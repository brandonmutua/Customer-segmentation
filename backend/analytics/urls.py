from django.urls import path

from .export_views import ExportDownloadView, ExportIndexView
from .views import CohortsView, CustomerInsightsView, DataSourcesView, OverviewView, RetentionSummaryView

urlpatterns = [
    path("overview/", OverviewView.as_view(), name="analytics-overview"),
    path("customer-insights/", CustomerInsightsView.as_view(), name="analytics-customer-insights"),
    path("data-sources/", DataSourcesView.as_view(), name="analytics-data-sources"),
    path("retention-summary/", RetentionSummaryView.as_view(), name="analytics-retention-summary"),
    path("cohorts/", CohortsView.as_view(), name="analytics-cohorts"),
    path("exports/", ExportIndexView.as_view(), name="analytics-exports"),
    path("exports/<slug:name>.csv", ExportDownloadView.as_view(), name="analytics-export"),
]
