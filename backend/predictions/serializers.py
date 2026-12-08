from rest_framework import serializers

SINGLE_ORDERING = ["-score", "score", "customer_unique_id"]
COMPARE_ORDERING = [
    "-logistic_score", "logistic_score", "-lightgbm_score", "lightgbm_score", "customer_unique_id",
]


class BaseQuerySerializer(serializers.Serializer):
    limit = serializers.IntegerField(min_value=1, max_value=200, default=50)
    offset = serializers.IntegerField(min_value=0, default=0)
    snapshot = serializers.DateField(required=False)
    customer_id = serializers.RegexField(r"^[0-9a-f]{32}$", required=False)


class PredictionQuerySerializer(BaseQuerySerializer):
    """Query parameters for the single-model endpoints."""

    ordering = serializers.ChoiceField(choices=SINGLE_ORDERING, default="-score")


class CompareQuerySerializer(BaseQuerySerializer):
    """Query parameters for the comparison endpoint."""

    ordering = serializers.ChoiceField(choices=COMPARE_ORDERING, default="-logistic_score")


class LogisticPredictionSerializer(serializers.Serializer):
    customer_unique_id = serializers.CharField()
    score = serializers.FloatField(source="logistic_score")
    percentile = serializers.FloatField(source="logistic_percentile")


class LightGBMPredictionSerializer(serializers.Serializer):
    customer_unique_id = serializers.CharField()
    score = serializers.FloatField(source="lightgbm_score")
    percentile = serializers.FloatField(source="lightgbm_percentile")


class ComparePredictionSerializer(serializers.Serializer):
    customer_unique_id = serializers.CharField()
    logistic_score = serializers.FloatField()
    logistic_percentile = serializers.FloatField()
    lightgbm_score = serializers.FloatField()
    lightgbm_percentile = serializers.FloatField()
