from django.urls import path

from .views import CLVListView, CLVSummaryView

urlpatterns = [
    path("", CLVListView.as_view(), name="clv-list"),
    path("summary/", CLVSummaryView.as_view(), name="clv-summary"),
]
