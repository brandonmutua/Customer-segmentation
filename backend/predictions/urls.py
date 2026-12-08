from django.urls import path

from .views import ChallengerView, CompareView, ModelPerformanceView, RepeatPurchaseView

urlpatterns = [
    path("repeat-purchase/", RepeatPurchaseView.as_view(), name="repeat-purchase"),
    path("challenger/", ChallengerView.as_view(), name="challenger"),
    path("compare/", CompareView.as_view(), name="compare"),
    path("models/", ModelPerformanceView.as_view(), name="model-performance"),
]
