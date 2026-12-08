"""Customer data access: reads the analytical warehouse through the read-only connection."""

import logging

from django.db import connections

logger = logging.getLogger(__name__)

WAREHOUSE = "warehouse"

# Columns exposed by the customer list. Scores and the legacy 'segment' column in
# marts.customer_rfm are deliberately omitted: segmentation is computed from the
# project's RFM code in a later phase.
LIST_COLUMNS = [
    "customer_unique_id",
    "first_order_date",
    "last_order_date",
    "frequency",
    "monetary",
    "avg_order_value",
    "avg_review_score",
    "late_delivery_rate",
    "recency_days",
]

# Whitelist: user input is only ever used to choose a key here, never inserted into SQL.
ORDERING_COLUMNS = {
    "customer_unique_id": "customer_unique_id",
    "monetary": "monetary",
    "frequency": "frequency",
    "recency_days": "recency_days",
}


def _rows_as_dicts(cursor) -> list[dict]:
    names = [col[0] for col in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def list_customers(
    *,
    limit: int,
    offset: int,
    min_frequency: int | None = None,
    max_recency_days: int | None = None,
    ordering: str = "customer_unique_id",
) -> tuple[int, list[dict]]:
    """Return (total_matching, page_of_rows) from marts.customer_rfm."""
    direction = "DESC" if ordering.startswith("-") else "ASC"
    order_column = ORDERING_COLUMNS[ordering.lstrip("-")]

    conditions, params = [], []
    if min_frequency is not None:
        conditions.append("frequency >= %s")
        params.append(min_frequency)
    if max_recency_days is not None:
        conditions.append("recency_days <= %s")
        params.append(max_recency_days)
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    columns_sql = ", ".join(LIST_COLUMNS)
    with connections[WAREHOUSE].cursor() as cursor:
        cursor.execute(f"SELECT count(*) FROM marts.customer_rfm {where_sql}", params)
        total = cursor.fetchone()[0]
        # customer_unique_id is the tie-breaker so pages are stable between requests.
        cursor.execute(
            f"SELECT {columns_sql} FROM marts.customer_rfm {where_sql} "
            f"ORDER BY {order_column} {direction} NULLS LAST, customer_unique_id "
            f"LIMIT %s OFFSET %s",
            [*params, limit, offset],
        )
        rows = _rows_as_dicts(cursor)
    return total, rows
SEGMENTATION_COLUMNS = [
    "snapshot_date",
    "recency_days",
    "frequency",
    "n_orders",
    "monetary",
    "avg_review_score",
    "avg_delivery_days",
    "avg_freight",
]

ORDER_COLUMNS = [
    "order_id",
    "order_status",
    "purchased_at",
    "delivered_at",
    "items",
    "items_total",
    "freight_total",
    "payment_total",
    "review_score",
    "delivered_late",
]

RECENT_ORDERS_LIMIT = 10


def get_customer_detail(customer_id: str) -> dict | None:
    """Return one customer's profile, K-Means inputs and recent orders, or None if unknown."""
    with connections[WAREHOUSE].cursor() as cursor:
        cursor.execute(
            f"SELECT {', '.join(LIST_COLUMNS)} FROM marts.customer_rfm "
            f"WHERE customer_unique_id = %s",
            [customer_id],
        )
        profile = _rows_as_dicts(cursor)
        if not profile:
            return None

        cursor.execute(
            f"SELECT {', '.join(SEGMENTATION_COLUMNS)} FROM marts.segmentation_features "
            f"WHERE customer_unique_id = %s",
            [customer_id],
        )
        segmentation = _rows_as_dicts(cursor)

        cursor.execute(
            f"SELECT {', '.join(ORDER_COLUMNS)} FROM marts.orders_enriched "
            f"WHERE customer_unique_id = %s ORDER BY purchased_at DESC LIMIT %s",
            [customer_id, RECENT_ORDERS_LIMIT],
        )
        orders = _rows_as_dicts(cursor)

    return {
        "customer_unique_id": customer_id,
        "profile": profile[0],
        "segmentation_inputs": segmentation[0] if segmentation else None,
        "recent_orders": orders,
    }