from rest_framework import serializers

from segmentation.serializers import KMeansCustomerSerializer, RFMCustomerSerializer

from .services import ORDERING_COLUMNS

ORDERING_CHOICES = list(ORDERING_COLUMNS) + [f"-{name}" for name in ORDERING_COLUMNS]


class CustomerListQuerySerializer(serializers.Serializer):
    """Validates query-string parameters for GET /api/customers/."""

    limit = serializers.IntegerField(min_value=1, max_value=200, default=50)
    offset = serializers.IntegerField(min_value=0, default=0)
    min_orders = serializers.IntegerField(min_value=1, required=False)
    max_recency_days = serializers.IntegerField(min_value=0, required=False)
    ordering = serializers.ChoiceField(choices=ORDERING_CHOICES, default="customer_unique_id")


class CustomerSerializer(serializers.Serializer):
    """One customer row from marts.customer_rfm.

    order_count counts ORDERS. Purchase days (used by RFM and K-Means) can be lower,
    because several orders on one day count once there.
    """

    customer_unique_id = serializers.CharField()
    first_order_date = serializers.DateField(allow_null=True)
    last_order_date = serializers.DateField(allow_null=True)
    order_count = serializers.IntegerField(source="frequency", allow_null=True)
    monetary = serializers.FloatField(allow_null=True)
    avg_order_value = serializers.FloatField(allow_null=True)
    avg_review_score = serializers.FloatField(allow_null=True)
    late_delivery_rate = serializers.FloatField(allow_null=True)
    recency_days = serializers.IntegerField(allow_null=True)


class SegmentationInputsSerializer(serializers.Serializer):
    """K-Means input features for one customer (snapshot-based)."""

    snapshot_date = serializers.DateField(allow_null=True)
    recency_days = serializers.IntegerField(allow_null=True)
    purchase_days = serializers.IntegerField(source="frequency", allow_null=True)
    n_orders = serializers.IntegerField(allow_null=True)
    monetary = serializers.FloatField(allow_null=True)
    avg_review_score = serializers.FloatField(allow_null=True)
    avg_delivery_days = serializers.FloatField(allow_null=True)
    avg_freight = serializers.FloatField(allow_null=True)


class OrderSerializer(serializers.Serializer):
    order_id = serializers.CharField()
    order_status = serializers.CharField(allow_null=True)
    # The warehouse stores these without a time zone; output keeps the stored wall-clock time.
    purchased_at = serializers.DateTimeField(format="%Y-%m-%dT%H:%M:%S", allow_null=True)
    delivered_at = serializers.DateTimeField(format="%Y-%m-%dT%H:%M:%S", allow_null=True)
    items = serializers.IntegerField(allow_null=True)
    items_total = serializers.FloatField(allow_null=True)
    freight_total = serializers.FloatField(allow_null=True)
    payment_total = serializers.FloatField(allow_null=True)
    review_score = serializers.FloatField(allow_null=True)
    delivered_late = serializers.BooleanField(allow_null=True)


class PredictionSummarySerializer(serializers.Serializer):
    """Repeat-purchase scores for one customer from the latest snapshot."""

    snapshot_date = serializers.CharField()
    logistic_score = serializers.FloatField()
    logistic_percentile = serializers.FloatField()
    lightgbm_score = serializers.FloatField()
    lightgbm_percentile = serializers.FloatField()
    snapshot_in_training_data = serializers.BooleanField()
    note = serializers.CharField()


class CustomerDetailSerializer(serializers.Serializer):
    customer_unique_id = serializers.CharField()
    profile = CustomerSerializer()
    segmentation_inputs = SegmentationInputsSerializer(allow_null=True)
    rfm = RFMCustomerSerializer(allow_null=True)
    rfm_status = serializers.CharField()
    kmeans = KMeansCustomerSerializer(allow_null=True)
    kmeans_status = serializers.CharField()
    predictions = PredictionSummarySerializer(allow_null=True)
    predictions_status = serializers.CharField()
    recent_orders = OrderSerializer(many=True)
