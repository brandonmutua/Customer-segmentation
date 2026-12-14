"""CSV exports of the lists the API already serves.

An export is the same data as the matching list endpoint (same filters, same sort orders) without
pagination. Rows come from the existing, validated services one page at a time, so nothing is recomputed
and nothing is written anywhere. A file above the row cap is refused, and an incomplete file is never
returned: if the data cannot be read in full, the request fails.
"""

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Callable

import numpy as np
from django.conf import settings

from clv import services as clv_services
from customers import services as customer_services
from predictions import services as prediction_services
from predictions.views import MODEL_INFO, sort_spec
from segmentation import kmeans_service
from segmentation import services as rfm_services

from .services import PANEL_ERRORS

DEFAULT_MAX_EXPORT_ROWS = 100_000
PAGE_SIZE = 5_000
CSV_CONTENT_TYPE = "text/csv; charset=utf-8"
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def max_rows() -> int:
    """The row cap. Lower EXPORT_MAX_ROWS in the settings to stop bulk downloads."""
    return int(getattr(settings, "EXPORT_MAX_ROWS", DEFAULT_MAX_EXPORT_ROWS))


class ExportTooLarge(Exception):
    def __init__(self, rows: int, limit: int):
        super().__init__(f"This export would contain {rows:,} rows, and the limit is {limit:,}.")
        self.rows = rows
        self.limit = limit


class ExportIncomplete(Exception):
    """The data changed while the file was being built, so the file would have been incomplete."""


UNAVAILABLE_ERRORS = PANEL_ERRORS + (ExportIncomplete,)


@dataclass(frozen=True)
class Column:
    header: str
    key: str  # where the value comes from: a key of the service's row, or of the export's constants
    description: str


@dataclass(frozen=True)
class Prepared:
    """A validated request, ready to write: a file name, a page reader and the constant columns."""

    filename: str
    fetch_page: Callable[[int, int], tuple[int, list[dict]]]  # (offset, limit) -> (total_rows, rows)
    extras: dict


@dataclass(frozen=True)
class ExportSpec:
    key: str
    title: str
    description: str
    columns: tuple[Column, ...]
    notes: tuple[str, ...]
    prepare: Callable[[dict], Prepared]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def safe_cell(value):
    """One CSV cell. Numbers stay numbers, a missing value is an empty cell, and text that a spreadsheet could
    run as a formula (it starts with = + - @ or a tab or carriage return) gets a leading apostrophe."""
    if value is None:
        return ""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, (int, float)):
        return "" if isinstance(value, float) and value != value else value
    text = str(value)
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


def _value(row: dict, extras: dict, key: str):
    # A missing key is a bug, so it raises instead of writing a blank column.
    return row[key] if key in row else extras[key]


def render_csv(spec: ExportSpec, prepared: Prepared) -> tuple[str, int]:
    """Build the whole file in memory, page by page, and return (text, number_of_data_rows).

    The file is built before anything is sent, so a failure becomes a proper error response and never a
    half-written download.
    """
    limit = max_rows()
    total, rows = prepared.fetch_page(0, PAGE_SIZE)
    if total > limit:
        raise ExportTooLarge(total, limit)

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow([column.header for column in spec.columns])

    written = 0
    offset = 0
    while True:
        for row in rows:
            writer.writerow([safe_cell(_value(row, prepared.extras, c.key)) for c in spec.columns])
            written += 1
        offset += PAGE_SIZE
        if offset >= total:
            break
        _, rows = prepared.fetch_page(offset, PAGE_SIZE)

    if written != total:
        raise ExportIncomplete(f"Expected {total} rows but wrote {written}")
    return buffer.getvalue(), written


# ---------------------------------------------------------------- columns

CUSTOMER_COLUMNS = (
    Column("customer_unique_id", "customer_unique_id",
           "Customer ID: 32 lowercase hexadecimal characters. Open this column as text in a spreadsheet."),
    Column("first_order_date", "first_order_date", "Date of the customer's first order (YYYY-MM-DD)."),
    Column("last_order_date", "last_order_date", "Date of the customer's last order (YYYY-MM-DD)."),
    Column("order_count", "frequency", "Number of orders. Several orders placed on one day count separately."),
    Column("total_spent_brl", "monetary", "Total spent, as recorded in the customer summary, in Brazilian real (BRL)."),
    Column("avg_order_value_brl", "avg_order_value", "Average value of an order, in BRL."),
    Column("avg_review_score", "avg_review_score", "Average review score, from 1 to 5."),
    Column("days_since_last_order", "recency_days", "Days from the last order to the dataset's reference date."),
)

RFM_COLUMNS = (
    Column("customer_unique_id", "customer_unique_id", "Customer ID (open as text in a spreadsheet)."),
    Column("segment", "segment", "RFM segment, one of seven rule-based groups."),
    Column("r_score", "r_score", "Recency score from 1 to 5 (5 = most recent)."),
    Column("f_score", "f_score", "Frequency score from 1 to 5 (5 = most purchase days)."),
    Column("m_score", "m_score", "Monetary score from 1 to 5 (5 = highest spend)."),
    Column("days_since_last_order", "recency_days", "Days from the last order to snapshot_date."),
    Column("purchase_days", "frequency", "Number of distinct days with an order. Several orders on one day count once."),
    Column("total_spent_brl", "monetary", "Payment total of the customer's delivered orders, in BRL."),
    Column("snapshot_date", "snapshot_date", "The date the segmentation refers to (YYYY-MM-DD)."),
)

KMEANS_COLUMNS = (
    Column("customer_unique_id", "customer_unique_id", "Customer ID (open as text in a spreadsheet)."),
    Column("cluster", "cluster", "Cluster number."),
    Column("segment", "kmeans_segment", "Cluster name, describing the cluster's averages."),
    Column("days_since_last_order", "recency_days", "Days from the last order to snapshot_date."),
    Column("purchase_days", "frequency", "Number of distinct days with an order."),
    Column("total_spent_brl", "monetary", "Payment total of the customer's delivered orders, in BRL."),
    Column("avg_review_score", "avg_review_score", "Average review score, from 1 to 5. Empty when missing."),
    Column("avg_delivery_days", "avg_delivery_days", "Average days from purchase to delivery. Empty when missing."),
    Column("avg_freight_brl", "avg_freight", "Average freight cost per order, in BRL."),
    Column("input_filled_in", "has_imputed_inputs",
           "true when a missing review score or delivery time was filled with the median before the cluster was assigned."),
    Column("snapshot_date", "snapshot_date", "The date the clustering refers to (YYYY-MM-DD)."),
)

SCORE_NOTES = (
    "score ranks customers. It is not a probability or a percentage chance.",
    "percentile is the rank within the snapshot (100 = highest score).",
    "snapshot_in_training_data is true when the model was fitted on this snapshot, so the scores are in-sample.",
    "Scores are as of snapshot_date and describe the 180 days after it.",
)

SINGLE_SCORE_COLUMNS = {
    key: (
        Column("customer_unique_id", "customer_unique_id", "Customer ID (open as text in a spreadsheet)."),
        Column("score", f"{key}_score", "Ranking score. Higher means a higher rank. Not a probability."),
        Column("percentile", f"{key}_percentile", "Rank within the snapshot, where 100 is the highest score."),
        Column("model", "model", "Which model produced the score."),
        Column("snapshot_date", "snapshot_date", "The date the scores refer to (YYYY-MM-DD)."),
        Column("snapshot_in_training_data", "snapshot_in_training_data",
               "true when the model was fitted on this snapshot (in-sample scores)."),
    )
    for key in ("logistic", "lightgbm")
}

COMPARE_COLUMNS = (
    Column("customer_unique_id", "customer_unique_id", "Customer ID (open as text in a spreadsheet)."),
    Column("logistic_score", "logistic_score", "Logistic Regression (reference model) ranking score. Not a probability."),
    Column("logistic_percentile", "logistic_percentile", "Logistic Regression rank within the snapshot (100 = highest)."),
    Column("lightgbm_score", "lightgbm_score", "LightGBM (challenger model) ranking score. Not a probability."),
    Column("lightgbm_percentile", "lightgbm_percentile", "LightGBM rank within the snapshot (100 = highest)."),
    Column("snapshot_date", "snapshot_date", "The date the scores refer to (YYYY-MM-DD)."),
    Column("snapshot_in_training_data", "snapshot_in_training_data",
           "true when the models were fitted on this snapshot (in-sample scores)."),
)

CLV_COLUMNS = (
    Column("customer_id", "customer_id", "Online Retail II customer number. It cannot be linked to the Olist customers."),
    Column("tier", "tier", "Top 10%, Next 40% or Bottom 50% of customers by 12-month CLV."),
    Column("clv_6m_gbp", "clv_6m", "Expected revenue over the next 180 days (the validated horizon), in pounds sterling."),
    Column("clv_12m_gbp", "clv_12m", "Expected revenue over 360 days, in pounds sterling. An extrapolation beyond the validated 180 days."),
    Column("expected_order_value_gbp", "expected_order_value", "Expected value of one order, in pounds sterling."),
    Column("spend_basis", "spend_basis",
           "own_repeat_average, or estimated_from_first_purchase for customers with no repeat purchase."),
    Column("probability_still_active", "p_alive", "The model's estimate, between 0 and 1, that the customer has not stopped buying."),
    Column("repeat_purchase_days", "repeat_purchase_days", "Repeat purchase days (the first purchase is not counted)."),
    Column("days_since_last_purchase", "days_since_last_purchase", "Days since the customer's last purchase."),
    Column("customer_age_days", "customer_age_days", "Days from the first purchase to the end of the data."),
    Column("first_order_value_gbp", "first_order_value", "Value of the first purchase, in pounds sterling."),
    Column("historical_revenue_gbp", "historical_revenue", "Total revenue from the customer so far, in pounds sterling."),
)


# ---------------------------------------------------------------- preparing each export from validated parameters

def _prepare_customers(params: dict) -> Prepared:
    filters = {key: params[key] for key in ("min_orders", "max_recency_days") if key in params}

    def fetch_page(offset: int, limit: int):
        return customer_services.list_customers(limit=limit, offset=offset, ordering=params["ordering"], **filters)

    return Prepared("olist-customers.csv", fetch_page, {})


def _prepare_rfm(params: dict) -> Prepared:
    segment = params.get("segment")
    meta = rfm_services.rfm_metadata()

    def fetch_page(offset: int, limit: int):
        return rfm_services.list_rfm_customers(
            limit=limit, offset=offset, segment=segment, ordering=params["ordering"]
        )

    name = "olist-rfm-" + (slug(segment) if segment else "all-segments")
    return Prepared(f"{name}.csv", fetch_page, {"snapshot_date": meta["snapshot_date"]})


def _prepare_kmeans(params: dict) -> Prepared:
    segment = params.get("segment")
    meta = kmeans_service.kmeans_metadata()

    def fetch_page(offset: int, limit: int):
        return kmeans_service.list_kmeans_customers(limit=limit, offset=offset, segment=segment)

    name = "olist-kmeans-" + (slug(segment) if segment else "all-clusters")
    return Prepared(f"{name}.csv", fetch_page, {"snapshot_date": meta["snapshot_date"]})


def _prepare_scores(model_key: str | None):
    """model_key is 'logistic', 'lightgbm', or None for the side-by-side comparison."""

    def prepare(params: dict) -> Prepared:
        snapshot = prediction_services.resolve_snapshot(params.get("snapshot"))  # may raise SnapshotNotFound
        column, descending = sort_spec(params["ordering"], model_key)
        meta = prediction_services.prediction_metadata(snapshot)
        customer_id = params.get("customer_id")

        def fetch_page(offset: int, limit: int):
            return prediction_services.list_predictions(
                snapshot=snapshot, limit=limit, offset=offset, sort_column=column,
                descending=descending, customer_id=customer_id,
            )

        extras = {"snapshot_date": snapshot, "snapshot_in_training_data": meta["snapshot_in_training_data"]}
        if model_key is None:
            filename = f"repeat-purchase-compare-{snapshot}.csv"
        else:
            info = MODEL_INFO[model_key]
            extras["model"] = f"{info['name']} ({info['role']} model)"
            filename = f"repeat-purchase-{slug(info['name'])}-{snapshot}.csv"
        return Prepared(filename, fetch_page, extras)

    return prepare


def _prepare_clv(params: dict) -> Prepared:
    ordering = params["ordering"]
    tier = params.get("tier")

    def fetch_page(offset: int, limit: int):
        return clv_services.list_clv(
            limit=limit, offset=offset, sort_column=ordering.lstrip("-"), descending=ordering.startswith("-"),
            tier=tier, customer_id=params.get("customer_id"),
        )

    name = "clv-online-retail-ii-gbp" + (f"-{slug(tier)}" if tier else "")
    return Prepared(f"{name}.csv", fetch_page, {})


EXPORTS = {
    spec.key: spec
    for spec in (
        ExportSpec(
            key="customers",
            title="Customers",
            description="Olist customers from the customer summary, with the same filters and sort orders as the customer list.",
            columns=CUSTOMER_COLUMNS,
            notes=(
                "Customers who have orders but no row in the customer summary are not in this file.",
                "The customer summary's late-delivery rate is left out until its definition is documented.",
            ),
            prepare=_prepare_customers,
        ),
        ExportSpec(
            key="rfm-segments",
            title="RFM segments",
            description="Each customer's RFM scores and segment, with the same filter and sort orders as the RFM list.",
            columns=RFM_COLUMNS,
            notes=(
                "Customers without a delivered order are not in the segmentation snapshot, so they are not in this file.",
                "Purchase days count distinct days with an order. Several orders on one day count once.",
            ),
            prepare=_prepare_rfm,
        ),
        ExportSpec(
            key="kmeans-clusters",
            title="K-Means clusters",
            description="Each customer's K-Means cluster, with the same filter as the cluster list.",
            columns=KMEANS_COLUMNS,
            notes=(
                "Clusters are descriptive groups named from each cluster's averages. They are not ranked and do not predict behaviour.",
                "Empty review score or delivery cells are original missing values; input_filled_in marks the rows where the "
                "model filled them with the median.",
                "Customers without a delivered order are not included.",
            ),
            prepare=_prepare_kmeans,
        ),
        ExportSpec(
            key="repeat-purchase",
            title="Repeat-purchase scores: Logistic Regression (reference model)",
            description="The reference model's stored scores for one snapshot, with the same filters as the scores list.",
            columns=SINGLE_SCORE_COLUMNS["logistic"],
            notes=SCORE_NOTES,
            prepare=_prepare_scores("logistic"),
        ),
        ExportSpec(
            key="repeat-purchase-challenger",
            title="Repeat-purchase scores: LightGBM (challenger model)",
            description="The challenger model's stored scores for one snapshot. The challenger has not been promoted.",
            columns=SINGLE_SCORE_COLUMNS["lightgbm"],
            notes=SCORE_NOTES,
            prepare=_prepare_scores("lightgbm"),
        ),
        ExportSpec(
            key="repeat-purchase-compare",
            title="Repeat-purchase scores: both models",
            description="Both models' stored scores side by side for one snapshot.",
            columns=COMPARE_COLUMNS,
            notes=SCORE_NOTES,
            prepare=_prepare_scores(None),
        ),
        ExportSpec(
            key="clv",
            title="Customer lifetime value (Online Retail II)",
            description="Customer lifetime value from the separate Online Retail II dataset, with the same filters and sort orders as the CLV list.",
            columns=CLV_COLUMNS,
            notes=(
                "A separate dataset (Online Retail II, a UK retailer). Its customers cannot be linked to the Olist customers.",
                "Amounts are expected revenue, not profit. They are in pounds sterling (GBP), as stated in the dataset documentation.",
                "clv_6m_gbp covers 180 days, the validated horizon. clv_12m_gbp covers 360 days and is an extrapolation.",
                "spend_basis says whether expected_order_value_gbp comes from the customer's own repeat purchases or is "
                "estimated from the first purchase.",
            ),
            prepare=_prepare_clv,
        ),
    )
}
