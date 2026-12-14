from django.urls import path

from .scoring_views import InputSchemaView, ScoreView
from .views import ChallengerView, CompareView, ModelPerformanceView, RepeatPurchaseView

urlpatterns = [
    path("repeat-purchase/", RepeatPurchaseView.as_view(), name="repeat-purchase"),
    path("challenger/", ChallengerView.as_view(), name="challenger"),
    path("compare/", CompareView.as_view(), name="compare"),
    path("models/", ModelPerformanceView.as_view(), name="model-performance"),
    path("input-schema/", InputSchemaView.as_view(), name="input-schema"),
    path("score/", ScoreView.as_view(), name="score"),
]
