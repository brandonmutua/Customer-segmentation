from rest_framework import serializers

from src.customer_value_rfm import SEGMENT_ORDER

from .services import RFM_ORDERING_CHOICES

# Must match cluster_names in production_kmeans_segmenter.joblib (checked by a test).
KMEANS_SEGMENT_NAMES = [
    "Recent, small basket",
    "Older, low spend",
    "Poor delivery experience",
    "High-spend, high-freight",
]


class RFMListQuerySerializer(serializers.Serializer):
    """Validates query-string parameters for GET /api/segmentation/rfm/."""

    limit = serializers.IntegerField(min_value=1, max_value=200, default=50)
    offset = serializers.IntegerField(min_value=0, default=0)
    segment = serializers.ChoiceField(choices=SEGMENT_ORDER, required=False)
    ordering = serializers.ChoiceField(choices=RFM_ORDERING_CHOICES, default="customer_unique_id")


class RFMCustomerSerializer(serializers.Serializer):
    customer_unique_id = serializers.CharField()
    recency_days = serializers.IntegerField()
    purchase_days = serializers.IntegerField(source="frequency")
    monetary = serializers.FloatField()
    r_score = serializers.IntegerField()
    f_score = serializers.IntegerField()
    m_score = serializers.IntegerField()
    segment = serializers.CharField()


class KMeansListQuerySerializer(serializers.Serializer):
    """Validates query-string parameters for GET /api/segmentation/kmeans/."""

    limit = serializers.IntegerField(min_value=1, max_value=200, default=50)
    offset = serializers.IntegerField(min_value=0, default=0)
    segment = serializers.ChoiceField(choices=KMEANS_SEGMENT_NAMES, required=False)


class KMeansCustomerSerializer(serializers.Serializer):
    customer_unique_id = serializers.CharField()
    cluster = serializers.IntegerField()
    segment = serializers.CharField(source="kmeans_segment")
    recency_days = serializers.IntegerField()
    purchase_days = serializers.IntegerField(source="frequency")
    monetary = serializers.FloatField()
    avg_review_score = serializers.FloatField(allow_null=True)
    avg_delivery_days = serializers.FloatField(allow_null=True)
    avg_freight = serializers.FloatField()
    has_imputed_inputs = serializers.BooleanField()
