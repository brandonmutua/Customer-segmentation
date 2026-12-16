"""Analytics service: dashboard numbers built only from the verified warehouse tables and the
already-validated segmentation, prediction and CLV services.

Revenue means the payment total of DELIVERED orders (BRL). This was checked against the data:
it equals the summed customer value (monetary) in the segmentation snapshot, while canceled and
unavailable orders carry payment amounts that are not revenue.
"""

import logging
import threading
import time
from datetime import date
from decimal import Decimal

from django.db import DatabaseError, connections

from clv import services as clv_services
from predictions import services as prediction_services
from segmentation import kmeans_service
from segmentation import services as rfm_services

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 15 * 60
MIN_ORDERS_FOR_COMPLETE_MONTH = 500
CURRENCY = "BRL (Brazilian real, as labelled in the project notebook)"
REVENUE_DEFINITION = (
    "Sum of payment_total over delivered orders. Orders in other statuses are excluded: "
    "canceled and unavailable orders carry payment amounts that are not revenue."
)


class AnalyticsUnavailable(Exception):
    """Raised when the data cannot support a valid analytics figure."""


# Every failure a panel or insight can hit; each is isolated and reported as 'unavailable'.
PANEL_ERRORS = (
    DatabaseError,
    AnalyticsUnavailable,
    rfm_services.RFMUnavailable,
    kmeans_service.KMeansUnavailable,
    prediction_services.PredictionsUnavailable,
    clv_services.CLVUnavailable,
)

TOTALS_SQL = """
SELECT count(*) AS orders_total,
       count(DISTINCT customer_unique_id) AS customers_total,
       count(*) FILTER (WHERE order_status = 'delivered') AS orders_delivered,
       min(purchased_at)::date AS first_order_date,
       max(purchased_at)::date AS last_order_date,
       sum(payment_total) FILTER (WHERE order_status = 'delivered') AS delivered_revenue,
       avg(review_score) FILTER (WHERE order_status = 'delivered') AS avg_review_score,
       count(*) FILTER (WHERE order_status = 'delivered' AND delivered_late) AS late_orders,
       count(*) FILTER (WHERE order_status = 'delivered' AND delivered_late IS NOT NULL)
           AS orders_with_delivery_flag
FROM marts.orders_enriched
"""

REPEAT_SQL = """
WITH c AS (
  SELECT customer_unique_id, count(*) AS n_orders,
         count(DISTINCT purchased_at::date) AS order_days
  FROM marts.orders_enriched GROUP BY 1)
SELECT count(*) AS customers,
       count(*) FILTER (WHERE n_orders >= 2) AS two_plus_orders,
       count(*) FILTER (WHERE order_days >= 2) AS two_plus_purchase_days,
       count(*) FILTER (WHERE n_orders >= 2 AND order_days = 1) AS multi_order_same_day_only
FROM c
"""

DELIVERY_SQL = """
SELECT delivered_late, count(*) AS orders, avg(review_score) AS avg_review,
       count(review_score) AS reviewed_orders
FROM marts.orders_enriched
WHERE order_status = 'delivered' AND delivered_late IS NOT NULL
GROUP BY delivered_late
"""

MONTHLY_SQL = """
SELECT date_trunc('month', purchased_at)::date AS month,
       count(*) AS orders,
       count(*) FILTER (WHERE order_status = 'delivered') AS delivered_orders,
       sum(payment_total) FILTER (WHERE order_status = 'delivered') AS delivered_revenue
FROM marts.orders_enriched
WHERE purchased_at IS NOT NULL
GROUP BY 1 ORDER BY 1
"""


def plain(value):
    """Convert database values to JSON-friendly ones (Decimal -> float, date -> ISO text)."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def _fetch(sql: str) -> list[dict]:
    with connections["warehouse"].cursor() as cursor:
        cursor.execute(sql)
        columns = [col[0] for col in cursor.description]
        return [{k: plain(v) for k, v in zip(columns, row)} for row in cursor.fetchall()]


_cache: dict = {}
_lock = threading.RLock()


def _cached(key, builder):
    """Per-process cache with a time limit; the lock makes concurrent first requests wait."""
    with _lock:
        entry = _cache.get(key)
        if entry is None or time.monotonic() - entry[0] > CACHE_TTL_SECONDS:
            entry = (time.monotonic(), builder())
            _cache[key] = entry
        return entry[1]


# ---------------------------------------------------------------- warehouse aggregates

def olist_totals() -> dict:
    def build():
        rows = _fetch(TOTALS_SQL)
        if not rows or not rows[0]["orders_total"] or not rows[0]["orders_delivered"]:
            raise AnalyticsUnavailable("No delivered orders found")
        r = rows[0]
        flagged = r["orders_with_delivery_flag"]
        return {
            "dataset": "Olist Brazilian e-commerce marketplace",
            "currency": CURRENCY,
            "period": {"first_order": r["first_order_date"], "last_order": r["last_order_date"]},
            "period_note": "Months at the start and end of the period have very few orders; "
                           "see the monthly trend and its complete_month flag.",
            "customers": r["customers_total"],
            "orders": r["orders_total"],
            "delivered_orders": r["orders_delivered"],
            "delivered_share_pct": round(100 * r["orders_delivered"] / r["orders_total"], 2),
            "delivered_revenue": round(r["delivered_revenue"], 2),
            "revenue_definition": REVENUE_DEFINITION,
            "avg_delivered_order_value": round(r["delivered_revenue"] / r["orders_delivered"], 2),
            "avg_review_score_delivered": (
                None if r["avg_review_score"] is None else round(r["avg_review_score"], 2)
            ),
            "late_delivery_rate_pct": round(100 * r["late_orders"] / flagged, 2) if flagged else None,
        }

    return _cached("totals", build)


def repeat_counts() -> dict:
    def build():
        rows = _fetch(REPEAT_SQL)
        if not rows or not rows[0]["customers"]:
            raise AnalyticsUnavailable("No customers found")
        return rows[0]

    return _cached("repeat", build)


def delivery_review_rows() -> list[dict]:
    return _cached("delivery", lambda: _fetch(DELIVERY_SQL))


def month_rows(raw: list[dict]) -> list[dict]:
    """Monthly series with a flag for months that have too few orders to compare."""
    return [
        {
            "month": r["month"][:7],
            "orders": r["orders"],
            "delivered_orders": r["delivered_orders"],
            "delivered_revenue": round(r["delivered_revenue"] or 0.0, 2),
            "complete_month": r["orders"] >= MIN_ORDERS_FOR_COMPLETE_MONTH,
        }
        for r in raw
    ]


def monthly_trend() -> list[dict]:
    return _cached("monthly", lambda: month_rows(_fetch(MONTHLY_SQL)))


# ---------------------------------------------------------------- pure builders (unit tested)

def repeat_figures(counts: dict) -> dict:
    customers = counts["customers"]
    if not customers:
        raise AnalyticsUnavailable("No customers found")
    return {
        "customers": customers,
        "with_2plus_orders": counts["two_plus_orders"],
        "with_2plus_purchase_days": counts["two_plus_purchase_days"],
        "multi_order_same_day_only": counts["multi_order_same_day_only"],
        "pct_2plus_orders": round(100 * counts["two_plus_orders"] / customers, 2),
        "pct_2plus_purchase_days": round(100 * counts["two_plus_purchase_days"] / customers, 2),
        "definitions": {
            "orders": "Each order counts once, whatever its status.",
            "purchase_days": (
                "Orders on the same calendar day count as one purchase. RFM and K-Means use "
                "this definition."
            ),
            "scope": (
                "All customers with at least one order, in any status. RFM and K-Means cover "
                "only customers with a delivered order."
            ),
        },
    }


def rfm_concentration(segments: list[dict]) -> dict:
    rows = [s for s in segments if s["customers"]]
    if not rows:
        raise AnalyticsUnavailable("No RFM segments found")
    rows.sort(key=lambda s: s["pct_value"], reverse=True)
    top = rows[0]
    return {
        "id": "rfm_value_concentration",
        "title": "Where customer value sits across RFM segments",
        "statement": (
            f"{top['segment']} customers are {top['pct_customers']:.1f}% of customers but "
            f"{top['pct_value']:.1f}% of delivered revenue "
            f"(average spend {top['avg_monetary']:.2f} BRL per customer)."
        ),
        "data": [
            {k: s[k] for k in ("segment", "customers", "pct_customers", "pct_value", "avg_monetary")}
            for s in rows
        ],
        "measure": "Share of total customer spend (payment total of delivered orders, BRL) by "
                   "RFM segment, ordered by value share.",
        "caveat": "Segments are rule-based descriptive groups. They do not predict behaviour.",
    }


def kmeans_concentration(clusters: list[dict]) -> dict:
    rows = [c for c in clusters if c["customers"]]
    if not rows:
        raise AnalyticsUnavailable("No K-Means clusters found")
    rows.sort(key=lambda c: c["pct_value"], reverse=True)
    top = rows[0]
    return {
        "id": "kmeans_value_concentration",
        "title": "Where customer value sits across K-Means clusters",
        "statement": (
            f"{top['segment']} customers are {top['pct_customers']:.1f}% of customers but "
            f"{top['pct_value']:.1f}% of delivered revenue "
            f"(average spend {top['avg_monetary']:.2f} BRL per customer)."
        ),
        "data": [
            {k: c[k] for k in ("cluster", "segment", "customers", "pct_customers", "pct_value", "avg_monetary")}
            for c in rows
        ],
        "measure": "Share of total customer spend by K-Means cluster, ordered by value share.",
        "caveat": "Clusters are descriptive groups named from their averages. They are not ranked "
                  "and do not predict behaviour.",
    }


def delivery_insight(rows: list[dict]) -> dict:
    by_flag = {bool(r["delivered_late"]): r for r in rows}
    if set(by_flag) != {True, False}:
        raise AnalyticsUnavailable("Delivery data must include on-time and late orders")
    on_time, late = by_flag[False], by_flag[True]
    if on_time["avg_review"] is None or late["avg_review"] is None:
        raise AnalyticsUnavailable("Delivery data has no review scores")
    share = round(100 * late["orders"] / (on_time["orders"] + late["orders"]), 2)

    def group(r):
        return {
            "orders": r["orders"],
            "reviewed_orders": r["reviewed_orders"],
            "avg_review_score": round(r["avg_review"], 2),
        }

    return {
        "id": "delivery_and_reviews",
        "title": "Late deliveries and review scores",
        "statement": (
            f"Delivered orders that arrived late average a {late['avg_review']:.2f} review score, "
            f"versus {on_time['avg_review']:.2f} for on-time orders; {share:.1f}% of delivered "
            f"orders were late."
        ),
        "data": {"on_time": group(on_time), "late": group(late), "late_share_pct": share},
        "measure": "Average review score of delivered orders by delivered_late. Orders without a "
                   "review are not counted in the averages.",
        "caveat": "This is an association in historical data. It does not prove that lateness "
                  "causes lower scores.",
    }


def repeat_insight(counts: dict) -> dict:
    f = repeat_figures(counts)
    return {
        "id": "repeat_buying",
        "title": "How many customers buy again",
        "statement": (
            f"{f['with_2plus_purchase_days']:,} of {f['customers']:,} customers "
            f"({f['pct_2plus_purchase_days']:.2f}%) bought on two or more different days; another "
            f"{f['multi_order_same_day_only']:,} placed several orders on a single day only."
        ),
        "data": f,
        "measure": "Customers with 2+ purchase days among all customers with any order.",
        "caveat": "Most customers buy once, so repeat-purchase models work with a very small "
                  "share of positive cases.",
    }


def trend_insight(months: list[dict]) -> dict:
    complete = [m for m in months if m["complete_month"]]
    if not complete:
        raise AnalyticsUnavailable("No complete months found")
    busiest = max(complete, key=lambda m: m["orders"])
    return {
        "id": "monthly_trend",
        "title": "Orders and revenue by month",
        "statement": (
            f"Complete months (at least {MIN_ORDERS_FOR_COMPLETE_MONTH} orders) run from "
            f"{complete[0]['month']} to {complete[-1]['month']}; the busiest was "
            f"{busiest['month']} with {busiest['orders']:,} orders."
        ),
        "data": {"months": months, "min_orders_for_complete_month": MIN_ORDERS_FOR_COMPLETE_MONTH},
        "measure": "Orders (all statuses) and delivered revenue (BRL) by purchase month.",
        "caveat": "Months with fewer orders than the threshold are flagged complete_month=false and "
                  "should not be compared; some calendar months have no orders at all.",
    }


# ---------------------------------------------------------------- panels

def repeat_panel() -> dict:
    return repeat_figures(repeat_counts())


def segmentation_panel() -> dict:
    rfm = rfm_services.rfm_summary()
    km = kmeans_service.kmeans_summary()
    keys = ("customers", "pct_customers", "pct_value", "total_value")
    return {
        "scope": "Customers with at least one delivered order.",
        "rfm": {
            "snapshot_date": plain(rfm["snapshot_date"]),
            "customers_scored": rfm["customers_scored"],
            "frequency_definition": rfm["frequency_definition"],
            "segments": [{"segment": s["segment"], **{k: s[k] for k in keys}} for s in rfm["segments"]],
        },
        "kmeans": {
            "snapshot_date": plain(km["snapshot_date"]),
            "customers_scored": km["customers_scored"],
            "note": km["note"],
            "clusters": [
                {"cluster": c["cluster"], "segment": c["segment"], **{k: c[k] for k in keys}}
                for c in km["clusters"]
            ],
        },
    }


def prediction_panel() -> dict:
    snapshot = prediction_services.resolve_snapshot(None)
    meta = prediction_services.prediction_metadata(snapshot, include_comparison=True)
    return {
        "snapshot_date": meta["snapshot_date"],
        "customers_scored": meta["customers_scored"],
        "target": meta["target"],
        "snapshot_in_training_data": meta["snapshot_in_training_data"],
        "in_sample_warning": meta.get("in_sample_warning"),
        "rank_correlation_spearman": meta["rank_correlation_spearman"],
        "reference_model": "Logistic Regression",
        "challenger_model": "LightGBM",
        "note": meta["note"],
        "performance_endpoint": "/api/predictions/models/",
    }


def clv_panel() -> dict:
    s = clv_services.clv_summary()
    return {
        "separate_dataset": True,
        "dataset": s["dataset"],
        "data_period": s["data_period"],
        "currency": s["currency"],
        "measure": s["measure"],
        "horizons": s["horizons"],
        "customers_scored": s["customers_scored"],
        "overall": s["overall"],
        "tiers": [
            {k: t[k] for k in ("tier", "customers", "pct_customers", "pct_of_total_clv_12m", "median_clv_12m")}
            for t in s["tiers"]
        ],
        "identifier_note": s["identifier_note"],
        "distribution_note": s["distribution_note"],
        "detail_endpoint": "/api/clv/summary/",
    }


def _panel(name: str, builder) -> dict:
    try:
        return {"status": "available", "data": builder()}
    except PANEL_ERRORS:
        logger.exception("Analytics panel '%s' failed", name)
        return {"status": "unavailable", "data": None}


def overview() -> dict:
    return {
        "olist": _panel("olist", olist_totals),
        "repeat_behaviour": _panel("repeat_behaviour", repeat_panel),
        "segmentation": _panel("segmentation", segmentation_panel),
        "predictions": _panel("predictions", prediction_panel),
        "clv": _panel("clv", clv_panel),
        "notes": [
            "Olist revenue is the payment total of delivered orders, in BRL. The CLV panel is a "
            "separate dataset (UK retailer, GBP) and is never combined with Olist figures.",
            "RFM and K-Means cover customers with at least one delivered order; the olist and "
            "repeat panels count all customers with any order.",
            "Each panel reports its own status. A panel that fails shows 'unavailable' and the "
            "rest of the dashboard still loads.",
        ],
    }


def _insight(insight_id: str, builder) -> dict:
    try:
        return {**builder(), "status": "available"}
    except PANEL_ERRORS:
        logger.exception("Analytics insight '%s' failed", insight_id)
        return {"id": insight_id, "status": "unavailable"}


def customer_insights() -> dict:
    builders = [
        ("rfm_value_concentration", lambda: rfm_concentration(rfm_services.rfm_summary()["segments"])),
        ("kmeans_value_concentration", lambda: kmeans_concentration(kmeans_service.kmeans_summary()["clusters"])),
        ("delivery_and_reviews", lambda: delivery_insight(delivery_review_rows())),
        ("repeat_buying", lambda: repeat_insight(repeat_counts())),
        ("monthly_trend", lambda: trend_insight(monthly_trend())),
    ]
    return {
        "insights": [_insight(insight_id, builder) for insight_id, builder in builders],
        "notes": [
            "Findings describe associations in historical data. They do not show cause and effect.",
            "Revenue and spend mean the payment total of delivered orders, in BRL.",
        ],
    }
