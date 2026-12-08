from django.urls import path

from .views import KMeansListView, KMeansSummaryView, RFMListView, RFMSummaryView

urlpatterns = [
    path("rfm/", RFMListView.as_view(), name="rfm-list"),
    path("rfm/summary/", RFMSummaryView.as_view(), name="rfm-summary"),
    path("kmeans/", KMeansListView.as_view(), name="kmeans-list"),
    path("kmeans/summary/", KMeansSummaryView.as_view(), name="kmeans-summary"),
]
