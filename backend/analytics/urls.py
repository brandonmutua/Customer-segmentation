from django.urls import path

from .views import CustomerInsightsView, OverviewView

urlpatterns = [
    path("overview/", OverviewView.as_view(), name="analytics-overview"),
    path("customer-insights/", CustomerInsightsView.as_view(), name="analytics-customer-insights"),
]
