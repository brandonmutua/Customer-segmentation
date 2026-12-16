"""Cohort retention: customers grouped by the month of their first delivered order, followed month by month.

Only delivered orders count, the same scope as the RFM and K-Means snapshots. Offsets are reported only up to the
last complete month, so a cell that cannot be observed is left out instead of being shown as zero.
"""

from django.db import DatabaseError

from .services import MIN_ORDERS_FOR_COMPLETE_MONTH, AnalyticsUnavailable, _cached, _fetch, monthly_trend

UNAVAILABLE_ERRORS = (DatabaseError, AnalyticsUnavailable)

_CTES = """
WITH orders AS (
  SELECT customer_unique_id, date_trunc('month', purchased_at)::date AS m
  FROM marts.orders_enriched
  WHERE order_status = 'delivered' AND purchased_at IS NOT NULL
), cohort AS (
  SELECT customer_unique_id, min(m) AS cohort FROM orders GROUP BY 1
), active AS (
  SELECT c.cohort, o.customer_unique_id,
         ((extract(year FROM o.m) - extract(year FROM c.cohort)) * 12
          + extract(month FROM o.m) - extract(month FROM c.cohort))::int AS k
  FROM orders o JOIN cohort c USING (customer_unique_id)
  GROUP BY 1, 2, 3
)
"""

# Customers active in each month offset k (k = 0 is the cohort itself).
ACTIVITY_SQL = _CTES + "SELECT cohort, k, count(*) AS customers FROM active GROUP BY 1, 2 ORDER BY 1, 2"

# For customers who ever came back: the first month offset in which they did.
RETURN_SQL = _CTES + """
SELECT cohort, first_return, count(*) AS customers
FROM (
  SELECT cohort, customer_unique_id, min(k) FILTER (WHERE k > 0) AS first_return
  FROM active GROUP BY 1, 2
) t
WHERE first_return IS NOT NULL
GROUP BY 1, 2 ORDER BY 1, 2
"""


def month_index(label: str) -> int:
    year, month = label.split("-")
    return int(year) * 12 + int(month) - 1


def pct(part: int, whole: int):
    return round(100 * part / whole, 2) if whole else None


def build_cohorts(activity: list[dict], returns: list[dict], months: list[dict]) -> dict:
    """The response from the query rows and the monthly series. Pure function: no data access."""
    complete = {m["month"] for m in months if m["complete_month"]}
    if not complete:
        raise AnalyticsUnavailable("No complete months found")
    last = max(complete)
    last_index = month_index(last)

    sizes: dict[str, int] = {}
    active: dict[str, dict[int, int]] = {}
    first_return: dict[str, dict[int, int]] = {}
    for row in activity:
        label = row["cohort"][:7]
        if row["k"] == 0:
            sizes[label] = row["customers"]
        else:
            active.setdefault(label, {})[row["k"]] = row["customers"]
    for row in returns:
        first_return.setdefault(row["cohort"][:7], {})[row["first_return"]] = row["customers"]
    if not sizes:
        raise AnalyticsUnavailable("No delivered orders found")

    cohorts = []
    later_customers = 0
    for label in sorted(sizes):
        size = sizes[label]
        if label > last:  # first ordered after the last complete month: nothing can be observed yet
            later_customers += size
            continue
        cumulative = 0
        rows = []
        for offset in range(1, month_index(last) - month_index(label) + 1):
            cumulative += first_return.get(label, {}).get(offset, 0)
            count = active.get(label, {}).get(offset, 0)
            rows.append(
                {
                    "offset": offset,
                    "active_customers": count,
                    "active_pct": pct(count, size),
                    "returned_by_customers": cumulative,
                    "returned_by_pct": pct(cumulative, size),
                }
            )
        cohorts.append(
            {"cohort_month": label, "complete_cohort": label in complete, "customers": size, "months": rows}
        )

    overall = []
    longest = max((len(c["months"]) for c in cohorts if c["complete_cohort"]), default=0)
    for offset in range(1, longest + 1):
        eligible = [c for c in cohorts if c["complete_cohort"] and len(c["months"]) >= offset]
        customers = sum(c["customers"] for c in eligible)
        overall.append(
            {
                "offset": offset,
                "cohorts": len(eligible),
                "customers": customers,
                "active_pct": pct(sum(c["months"][offset - 1]["active_customers"] for c in eligible), customers),
                "returned_by_pct": pct(sum(c["months"][offset - 1]["returned_by_customers"] for c in eligible), customers),
            }
        )

    included = sum(c["customers"] for c in cohorts)
    returned = sum(c["months"][-1]["returned_by_customers"] for c in cohorts if c["months"])
    return {
        "last_complete_month": last,
        "min_orders_for_complete_month": MIN_ORDERS_FOR_COMPLETE_MONTH,
        "definitions": {
            "cohort": "The month of the customer's first delivered order.",
            "active": "Month +k: customers with at least one delivered order in the k-th month after their first.",
            "returned_by": "Cumulative: customers who bought again in any month from +1 up to +k.",
            "scope": "Customers with at least one delivered order. Canceled and unavailable orders are not counted.",
        },
        "cohorts": cohorts,
        "overall": overall,
        "totals": {
            "customers": included,
            "returned_in_a_later_month": returned,
            "returned_pct": pct(returned, included),
            "customers_in_later_cohorts": later_customers,
        },
        "notes": [
            f"Only complete months are used (a month needs at least {MIN_ORDERS_FOR_COMPLETE_MONTH} orders). The last "
            f"complete month is {last}; later months are left out, and a cell that cannot be observed is absent, not zero.",
            "Offset 0 is the cohort's own month, so everyone is active by definition. A second purchase in the same "
            "month is not visible here.",
            "Most customers buy only once, so the percentages are small. Cohorts from months with few orders have "
            "complete_cohort set to false and should not be compared.",
            "This counts customers who bought in a later calendar month. It is not the same measure as customers who "
            "bought on two or more different days, so the numbers differ.",
        ],
    }


def cohort_retention() -> dict:
    # Resolved before the cache lock is taken: monthly_trend() is itself cached, and the lock is not reentrant.
    months = monthly_trend()

    def build() -> dict:
        return build_cohorts(_fetch(ACTIVITY_SQL), _fetch(RETURN_SQL), months)

    return _cached("cohorts", build)