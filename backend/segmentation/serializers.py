from rest_framework import serializers

from src.customer_value_rfm import SEGMENT_ORDER


class RFMListQuerySerializer(serializers.Serializer):
    """Validates query-string parameters for GET /api/segmentation/rfm/."""

    limit = serializers.IntegerField(min_value=1, max_value=200, default=50)
    offset = serializers.IntegerField(min_value=0, default=0)
    segment = serializers.ChoiceField(choices=SEGMENT_ORDER, required=False)


class RFMCustomerSerializer(serializers.Serializer):
    customer_unique_id = serializers.CharField()
    recency_days = serializers.IntegerField()
    purchase_days = serializers.IntegerField(source="frequency")
    monetary = serializers.FloatField()
    r_score = serializers.IntegerField()
    f_score = serializers.IntegerField()
    m_score = serializers.IntegerField()
    segment = serializers.CharField()
