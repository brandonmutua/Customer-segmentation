from django.urls import path

from .views import RFMListView, RFMSummaryView

urlpatterns = [
    path("rfm/", RFMListView.as_view(), name="rfm-list"),
    path("rfm/summary/", RFMSummaryView.as_view(), name="rfm-summary"),
]