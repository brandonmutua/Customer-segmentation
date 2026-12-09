from rest_framework import serializers

from .services import TIER_ORDER

ORDERING_CHOICES = [
    "-clv_12m", "clv_12m", "-clv_6m", "clv_6m", "-historical_revenue", "historical_revenue",
    "-p_alive", "p_alive", "customer_id", "-customer_id",
]


class CLVListQuerySerializer(serializers.Serializer):
    """Validates query-string parameters for GET /api/clv/."""

    limit = serializers.IntegerField(min_value=1, max_value=200, default=50)
    offset = serializers.IntegerField(min_value=0, default=0)
    tier = serializers.ChoiceField(choices=TIER_ORDER, required=False)
    customer_id = serializers.IntegerField(min_value=1, required=False)
    ordering = serializers.ChoiceField(choices=ORDERING_CHOICES, default="-clv_12m")


class CLVCustomerSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField()
    tier = serializers.CharField()
    clv_6m = serializers.FloatField()
    clv_12m = serializers.FloatField()
    expected_order_value = serializers.FloatField()
    spend_basis = serializers.CharField()
    p_alive = serializers.FloatField()
    repeat_purchase_days = serializers.IntegerField()
    days_since_last_purchase = serializers.IntegerField()
    customer_age_days = serializers.IntegerField()
    first_order_value = serializers.FloatField()
    historical_revenue = serializers.FloatField()
