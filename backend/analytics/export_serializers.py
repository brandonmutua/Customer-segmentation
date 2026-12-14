from rest_framework import serializers
from rest_framework.fields import empty

from clv.serializers import ORDERING_CHOICES as CLV_ORDERING
from clv.services import TIER_ORDER
from customers.serializers import ORDERING_CHOICES as CUSTOMER_ORDERING
from predictions.serializers import COMPARE_ORDERING, SINGLE_ORDERING
from segmentation.serializers import KMEANS_SEGMENT_NAMES
from segmentation.services import RFM_ORDERING_CHOICES
from src.customer_value_rfm import SEGMENT_ORDER

# Downloads have no limit or offset: they return every matching row (up to the row cap).


class CustomersExportQuery(serializers.Serializer):
    min_orders = serializers.IntegerField(min_value=1, required=False)
    max_recency_days = serializers.IntegerField(min_value=0, required=False)
    ordering = serializers.ChoiceField(choices=CUSTOMER_ORDERING, default="customer_unique_id")


class RfmExportQuery(serializers.Serializer):
    segment = serializers.ChoiceField(choices=SEGMENT_ORDER, required=False)
    ordering = serializers.ChoiceField(choices=RFM_ORDERING_CHOICES, default="customer_unique_id")


class KMeansExportQuery(serializers.Serializer):
    segment = serializers.ChoiceField(choices=KMEANS_SEGMENT_NAMES, required=False)


class _ScoresExportBase(serializers.Serializer):
    snapshot = serializers.DateField(required=False)
    customer_id = serializers.RegexField(r"^[0-9a-f]{32}$", required=False)


class SingleScoresExportQuery(_ScoresExportBase):
    ordering = serializers.ChoiceField(choices=SINGLE_ORDERING, default="-score")


class CompareScoresExportQuery(_ScoresExportBase):
    ordering = serializers.ChoiceField(choices=COMPARE_ORDERING, default="-logistic_score")


class ClvExportQuery(serializers.Serializer):
    tier = serializers.ChoiceField(choices=TIER_ORDER, required=False)
    customer_id = serializers.IntegerField(min_value=1, required=False)
    ordering = serializers.ChoiceField(choices=CLV_ORDERING, default="-clv_12m")


EXPORT_QUERIES = {
    "customers": CustomersExportQuery,
    "rfm-segments": RfmExportQuery,
    "kmeans-clusters": KMeansExportQuery,
    "repeat-purchase": SingleScoresExportQuery,
    "repeat-purchase-challenger": SingleScoresExportQuery,
    "repeat-purchase-compare": CompareScoresExportQuery,
    "clv": ClvExportQuery,
}


def describe_field(name: str, field) -> dict:
    """A filter described for the export index, read from the same serializer that validates requests."""
    allowed = None
    if isinstance(field, serializers.ChoiceField):
        kind = "one of the allowed values"
        allowed = [str(choice) for choice in field.choices]
    elif isinstance(field, serializers.IntegerField):
        bounds = []
        if field.min_value is not None:
            bounds.append(f"minimum {field.min_value}")
        if field.max_value is not None:
            bounds.append(f"maximum {field.max_value}")
        kind = "whole number" + (f" ({', '.join(bounds)})" if bounds else "")
    elif isinstance(field, serializers.DateField):
        kind = "date, YYYY-MM-DD"
    elif isinstance(field, serializers.RegexField):
        pattern = next((v.regex.pattern for v in field.validators if hasattr(v, "regex")), "")
        kind = f"text matching {pattern}"
    else:
        kind = "text"
    return {
        "name": name,
        "type": kind,
        "allowed": allowed,
        "required": field.required,
        "default": None if field.default is empty else field.default,
    }
