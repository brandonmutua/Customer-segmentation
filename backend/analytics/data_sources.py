"""Data sources: which data and models the API is built on, and whether basic consistency checks hold.

Everything is read from the warehouse through the read-only connection, or from the validated model and
CLV loaders. Nothing is written. Tables and files are described in plain words: internal schema, table
and file names are never returned.
"""

import logging

from django.db import DatabaseError

from clv import services as clv_services
from predictions import services as prediction_services
from segmentation import kmeans_service
from segmentation import services as rfm_services

from .services import CURRENCY, AnalyticsUnavailable, _cached, _fetch, _panel

# Customer spend in the segmentation snapshot must equal delivered revenue to within this many BRL.
REVENUE_TOLERANCE = 0.5

ORDERS_SQL = """
SELECT count(*) AS order_rows,
       count(DISTINCT order_id) AS distinct_orders,
       count(DISTINCT customer_unique_id) AS customers,
       min(purchased_at)::date AS first_order,
       max(purchased_at)::date AS last_order,
       count(*) FILTER (WHERE order_status = 'delivered') AS delivered_orders,
       sum(payment_total) FILTER (WHERE order_status = 'delivered') AS delivered_revenue,
       (SELECT count(*)
          FROM (SELECT DISTINCT customer_unique_id FROM marts.orders_enriched) o
         WHERE NOT EXISTS (SELECT 1 FROM marts.customer_rfm r
                            WHERE r.customer_unique_id = o.customer_unique_id)
       ) AS customers_without_summary_row
FROM marts.orders_enriched
"""

CUSTOMER_TABLE_SQL = "SELECT count(*) AS rows FROM marts.customer_rfm"

SEGMENTATION_SQL = """
SELECT count(*) AS rows,
       count(DISTINCT s.snapshot_date) AS snapshot_dates,
       min(s.snapshot_date) AS snapshot_date,
       sum(s.monetary) AS total_monetary,
       count(*) FILTER (WHERE r.customer_unique_id IS NULL) AS without_summary_row
FROM marts.segmentation_features s
LEFT JOIN marts.customer_rfm r ON r.customer_unique_id = s.customer_unique_id
"""

FEATURES_SQL = """
SELECT count(*) AS rows,
       count(DISTINCT snapshot_date) AS snapshots,
       min(snapshot_date) AS first_snapshot,
       max(snapshot_date) AS last_snapshot,
       (SELECT count(*)
          FROM (SELECT 1 FROM marts.pit_features
                 GROUP BY snapshot_date, customer_unique_id HAVING count(*) > 1) d
       ) AS duplicate_customer_snapshots
FROM marts.pit_features
"""


def collect_facts() -> dict:
    """The raw counts behind the panels and the checks. Cached for 15 minutes like the other analytics queries."""

    def build() -> dict:
        results = {
            "orders": _fetch(ORDERS_SQL),
            "customer_table": _fetch(CUSTOMER_TABLE_SQL),
            "segmentation": _fetch(SEGMENTATION_SQL),
            "features": _fetch(FEATURES_SQL),
        }
        if any(len(rows) != 1 for rows in results.values()):
            raise AnalyticsUnavailable("A data source query did not return exactly one row")
        facts = {name: rows[0] for name, rows in results.items()}
        if not facts["orders"]["order_rows"]:
            raise AnalyticsUnavailable("No orders found")
        if facts["orders"]["delivered_revenue"] is None or facts["segmentation"]["total_monetary"] is None:
            raise AnalyticsUnavailable("Revenue figures are missing")
        return facts

    return _cached("data_sources_facts", build)


def _check(check_id: str, title: str, ok: bool, detail: str, *, informational: bool = False) -> dict:
    status = "pass" if ok else ("info" if informational else "fail")
    return {"id": check_id, "title": title, "status": status, "detail": detail}


def build_checks(facts: dict) -> list[dict]:
    """Consistency checks, computed from the counts. Pure function: no database access."""
    o, s, f = facts["orders"], facts["segmentation"], facts["features"]
    gap = abs(s["total_monetary"] - o["delivered_revenue"])
    return [
        _check(
            "one_row_per_order",
            "Each order appears once",
            o["distinct_orders"] == o["order_rows"],
            f"{o['order_rows']:,} order rows and {o['distinct_orders']:,} distinct orders.",
        ),
        _check(
            "revenue_reconciles",
            "Customer spend adds up to delivered revenue",
            gap < REVENUE_TOLERANCE,
            f"Customer spend in the segmentation snapshot totals {s['total_monetary']:,.2f} BRL; "
            f"delivered revenue is {o['delivered_revenue']:,.2f} BRL.",
        ),
        _check(
            "segmentation_single_snapshot",
            "The segmentation snapshot has a single date",
            s["snapshot_dates"] == 1,
            f"{s['snapshot_dates']} snapshot date(s) in the segmentation snapshot.",
        ),
        _check(
            "segmentation_customers_in_summary",
            "Every segmented customer is in the customer summary",
            s["without_summary_row"] == 0,
            f"{s['without_summary_row']:,} segmented customers have no row in the customer summary.",
        ),
        _check(
            "features_no_duplicates",
            "Repeat-purchase features have one row per customer per snapshot",
            f["duplicate_customer_snapshots"] == 0,
            f"{f['duplicate_customer_snapshots']:,} customer and snapshot combinations appear more than once.",
        ),
        _check(
            "customers_without_summary_row",
            "Customers with orders but no customer summary row",
            o["customers_without_summary_row"] == 0,
            f"{o['customers_without_summary_row']:,} customers with orders have no row in the customer summary, "
            "so their customer pages report 'not found'.",
            informational=True,
        ),
    ]


def summarize(checks: list[dict]) -> dict:
    return {status: sum(1 for c in checks if c["status"] == status) for status in ("pass", "info", "fail")}


def olist_panel() -> dict:
    facts = collect_facts()
    o, c, s, f = facts["orders"], facts["customer_table"], facts["segmentation"], facts["features"]
    return {
        "dataset": "Olist Brazilian e-commerce marketplace",
        "currency": CURRENCY,
        "period": {"first_order": o["first_order"], "last_order": o["last_order"]},
        "customers": o["customers"],
        "orders": o["order_rows"],
        "delivered_orders": o["delivered_orders"],
        "tables": [
            {
                "name": "Orders",
                "description": "One row per order, with its status, timing, totals and review score.",
                "rows": o["order_rows"],
            },
            {
                "name": "Customer summary",
                "description": "One row per customer: order count, spend, recency and review averages.",
                "rows": c["rows"],
            },
            {
                "name": "Segmentation snapshot",
                "description": (
                    "One row per customer with a delivered order, as of the snapshot date. Customers without "
                    "a delivered order are not included. Used for RFM and K-Means."
                ),
                "rows": s["rows"],
                "snapshot_date": s["snapshot_date"],
            },
            {
                "name": "Repeat-purchase features",
                "description": (
                    "One row per customer per monthly snapshot, with the features and the outcome used by "
                    "the repeat-purchase models."
                ),
                "rows": f["rows"],
                "snapshots": f["snapshots"],
                "first_snapshot": f["first_snapshot"],
                "last_snapshot": f["last_snapshot"],
            },
        ],
    }


def clv_data_panel() -> dict:
    meta = clv_services.clv_metadata()
    return {
        "dataset": meta["dataset"],
        "data_period": meta["data_period"],
        "customers_scored": meta["customers_scored"],
        "currency": meta["currency"],
        "note": "A separate dataset from the Olist data: the customers cannot be linked.",
    }


def models_panel() -> dict:
    card = prediction_services.load_models()["card"]
    kmeans = kmeans_service.load_artifact()
    rfm = rfm_services.load_artifact()
    return {
        "repeat_purchase": {
            "reference_model": "Logistic Regression",
            "challenger_model": "LightGBM",
            "trained_on_snapshots": card["trained_on_snapshots"],
            "train_rows": card.get("train_rows"),
            "train_positives": card.get("train_positives"),
            "created_at": card.get("created_at"),
        },
        "kmeans": {"clusters": len(kmeans["cluster_names"]), "features": kmeans["feature_columns"]},
        "rfm": {"customers_fitted": int(rfm["n_customers_fitted"])},
    }


def quality_panel() -> dict:
    checks = build_checks(collect_facts())
    return {"checks": checks, "summary": summarize(checks)}


logger = logging.getLogger(__name__)

LOG_EXISTS_SQL = "SELECT to_regclass('marts.data_refresh_log') IS NOT NULL AS present"

LOG_LATEST_SQL = """
SELECT recorded_at, note, orders_rows, customer_summary_rows, segmentation_rows, feature_rows,
       segmentation_snapshot_date, last_feature_snapshot, delivered_revenue
FROM marts.data_refresh_log
ORDER BY recorded_at DESC, id DESC
LIMIT 1
"""

REVENUE_MATCH_TOLERANCE = 0.01

EXPLAIN_NOT_RECORDED = (
    "No data refresh has been recorded yet, so the API cannot say when the data was last loaded. "
    "Snapshot dates describe the date the data refers to, not when it was loaded."
)
EXPLAIN_MATCHES = (
    "This is the time the pipeline's refresh step was last recorded, with a short note written then. "
    "The row counts and delivered revenue recorded at that time match the current data. A change that "
    "leaves those figures unchanged would not show up here."
)
EXPLAIN_CHANGED = (
    "The current data no longer matches what was recorded: {changes}. The data may have been changed or "
    "reloaded after this record was written."
)
EXPLAIN_NOT_COMPARED = "The current data could not be compared with this record right now."


def fetch_latest_refresh() -> dict | None:
    """The newest refresh record, or None if the log table does not exist or is empty."""
    exists = _fetch(LOG_EXISTS_SQL)
    if not exists or not exists[0]["present"]:
        return None
    rows = _fetch(LOG_LATEST_SQL)
    return rows[0] if rows else None


def compare_with_live(entry: dict, facts: dict) -> list[str]:
    """Plain-language names of the recorded figures that differ from the current data. Pure function."""
    pairs = [
        ("orders_rows", facts["orders"]["order_rows"], "orders"),
        ("customer_summary_rows", facts["customer_table"]["rows"], "customer summary rows"),
        ("segmentation_rows", facts["segmentation"]["rows"], "segmentation snapshot rows"),
        ("feature_rows", facts["features"]["rows"], "repeat-purchase feature rows"),
    ]
    differences = [label for key, live, label in pairs if entry[key] != live]
    if abs(entry["delivered_revenue"] - facts["orders"]["delivered_revenue"]) >= REVENUE_MATCH_TOLERANCE:
        differences.append("delivered revenue")
    return differences


def build_freshness(entry: dict | None, facts: dict | None) -> dict:
    """The freshness payload from a refresh record and the live counts (either may be missing). Pure function."""
    if entry is None:
        return {
            "recorded": False,
            "recorded_at": None,
            "note": None,
            "recorded_figures": None,
            "matches_current_data": None,
            "differences": [],
            "explanation": EXPLAIN_NOT_RECORDED,
        }
    if facts is None:
        differences, matches, explanation = [], None, EXPLAIN_NOT_COMPARED
    else:
        differences = compare_with_live(entry, facts)
        if differences:
            matches, explanation = False, EXPLAIN_CHANGED.format(changes=", ".join(differences))
        else:
            matches, explanation = True, EXPLAIN_MATCHES
    return {
        "recorded": True,
        "recorded_at": entry["recorded_at"],
        "note": entry["note"],
        "recorded_figures": {
            "orders": entry["orders_rows"],
            "customer_summary_rows": entry["customer_summary_rows"],
            "segmentation_rows": entry["segmentation_rows"],
            "feature_rows": entry["feature_rows"],
            "delivered_revenue": entry["delivered_revenue"],
            "segmentation_snapshot_date": entry["segmentation_snapshot_date"],
            "last_feature_snapshot": entry["last_feature_snapshot"],
        },
        "matches_current_data": matches,
        "differences": differences,
        "explanation": explanation,
    }


def freshness_panel() -> dict:
    entry = fetch_latest_refresh()
    facts = None
    if entry is not None:
        try:
            facts = collect_facts()
        except (DatabaseError, AnalyticsUnavailable):
            logger.warning("Could not read the current counts to compare with the refresh record", exc_info=True)
    return build_freshness(entry, facts)


def describe_data_sources() -> dict:
    return {
        "olist": _panel("data sources: olist", olist_panel),
        "clv": _panel("data sources: clv", clv_data_panel),
        "models": _panel("data sources: models", models_panel),
        "quality": _panel("data sources: quality checks", quality_panel),
        "freshness": _panel("data sources: freshness", freshness_panel),
        "notes": [
            "Each panel reports its own status. A panel that fails shows 'unavailable' and the rest of the "
            "response is still valid.",
            "No uploads are accepted or stored, so there is no upload history.",
        ],
    }
