"""CLV service: serves the precomputed Online Retail II CLV scores.

The scores in outputs/clv_scores.csv were verified to be reproducible from the saved BG/NBD
parameters and spend rule (see the test suite), so no model is run at request time.
This is a separate dataset from the Olist warehouse and is never joined to it.
"""

import json
import logging
from functools import lru_cache

import pandas as pd
from django.conf import settings

logger = logging.getLogger(__name__)

SCORES_FILE = "clv_scores.csv"
CARD_FILE = "clv_card.json"
TIER_ORDER = ["Top 10%", "Next 40%", "Bottom 50%"]
DATA_START = "2009-12-01"  # first purchase day in data/processed/clv_transactions.csv
CURRENCY = (
    "GBP (sterling, per the Online Retail II documentation; the currency is not "
    "recorded in the model card)"
)

RAW_COLUMNS = [
    "customer_id", "frequency", "recency", "T", "monetary_value", "first_value", "spend",
    "p_alive", "days_since_last", "clv_6m", "clv_12m", "tier", "hist_revenue",
]
RENAME = {
    "frequency": "repeat_purchase_days",       # repeat purchase days (first purchase excluded)
    "recency": "recency_days",                 # days between first and last purchase
    "T": "customer_age_days",                  # days from first purchase to the end of the data
    "monetary_value": "avg_repeat_order_value",
    "first_value": "first_order_value",
    "spend": "expected_order_value",
    "days_since_last": "days_since_last_purchase",
    "hist_revenue": "historical_revenue",
}
SORT_COLUMNS = {"customer_id", "clv_12m", "clv_6m", "historical_revenue", "p_alive"}

# Recorded holdout evaluation, copied from outputs/clv_summary.md ("BG/NBD x spend rule
# (selected)" row). A test checks that every figure below appears in that file.
HOLDOUT_EVALUATION = {
    "source": "Project CLV evaluation summary (180-day holdout)",
    "method": "BG/NBD x spend rule (selected)",
    "horizon_days": 180,
    "customers": 4942,
    "predicted_revenue": 3499507.155,
    "actual_revenue": 4238031.01,
    "total_error_pct": -17.426,
    "mae": 539.467,
    "spearman": 0.626,
    "top10_capture_pct": 63.297,
    "caveats": [
        "Holdout revenue was under-predicted by 17.4% (10.4% excluding the 10 highest-revenue "
        "holdout customers, who held 20.6% of holdout revenue).",
        "Order value for the same customers changed by +8.3% between calibration and holdout.",
        "Only the 180-day horizon was validated; the 12-month figure is an extrapolation.",
    ],
}


class CLVUnavailable(Exception):
    """Raised when the CLV files cannot produce valid, consistent output."""


def prepare_scores(raw: pd.DataFrame, card: dict) -> pd.DataFrame:
    """Validate the stored scores against the model card and return an API-ready frame."""
    if set(RAW_COLUMNS) - set(raw.columns):
        raise CLVUnavailable("CLV scores file is missing expected columns")
    df = raw[RAW_COLUMNS].copy()
    if df.isna().any().any():
        raise CLVUnavailable("CLV scores file contains missing values")
    if not df["customer_id"].is_unique:
        raise CLVUnavailable("CLV scores file contains duplicate customers")
    if len(df) != int(card["customers_scored"]):
        raise CLVUnavailable("CLV scores file does not match the model card")
    if (df[["clv_6m", "clv_12m", "hist_revenue"]] < 0).any().any() or (df["spend"] <= 0).any():
        raise CLVUnavailable("CLV scores file contains invalid values")
    if not df["p_alive"].between(0, 1).all():
        raise CLVUnavailable("CLV scores file contains invalid probabilities")
    if set(df["tier"]) != set(TIER_ORDER):
        raise CLVUnavailable("CLV scores file contains unexpected tiers")

    bounds = df.groupby("tier")["clv_12m"].agg(["min", "max"])
    if not (
        bounds.loc["Bottom 50%", "max"] <= bounds.loc["Next 40%", "min"]
        and bounds.loc["Next 40%", "max"] <= bounds.loc["Top 10%", "min"]
    ):
        raise CLVUnavailable("CLV tiers are not ordered by CLV")

    df = df.rename(columns=RENAME)
    df["customer_id"] = df["customer_id"].astype(int)
    df["tier"] = df["tier"].astype(str)
    return df.sort_values("customer_id").reset_index(drop=True)


@lru_cache(maxsize=1)
def load_scores() -> tuple[pd.DataFrame, dict]:
    """Load the stored scores and model card once per process (the files are static)."""
    try:
        card = json.loads((settings.MODEL_DIR / CARD_FILE).read_text(encoding="utf-8"))
        raw = pd.read_csv(settings.OUTPUT_DIR / SCORES_FILE)
    except Exception as exc:
        raise CLVUnavailable("CLV scores could not be loaded") from exc
    return prepare_scores(raw, card), card


def _records(frame: pd.DataFrame) -> list[dict]:
    records = []
    for r in frame.itertuples(index=False):
        records.append(
            {
                "customer_id": int(r.customer_id),
                "tier": str(r.tier),
                "clv_6m": round(float(r.clv_6m), 2),
                "clv_12m": round(float(r.clv_12m), 2),
                "expected_order_value": round(float(r.expected_order_value), 2),
                "spend_basis": (
                    "own_repeat_average" if r.repeat_purchase_days > 0
                    else "estimated_from_first_purchase"
                ),
                "p_alive": round(float(r.p_alive), 4),
                "repeat_purchase_days": int(r.repeat_purchase_days),
                "days_since_last_purchase": int(r.days_since_last_purchase),
                "customer_age_days": int(r.customer_age_days),
                "first_order_value": round(float(r.first_order_value), 2),
                "historical_revenue": round(float(r.historical_revenue), 2),
            }
        )
    return records


def list_clv(
    *, limit: int, offset: int, sort_column: str, descending: bool,
    tier: str | None = None, customer_id: int | None = None,
) -> tuple[int, list[dict]]:
    """Return (total_matching, page_of_rows) with a stable ordering."""
    if sort_column not in SORT_COLUMNS:
        raise ValueError(f"Unsupported sort column: {sort_column}")
    frame, _ = load_scores()
    if tier:
        frame = frame[frame["tier"] == tier]
    if customer_id is not None:
        frame = frame[frame["customer_id"] == customer_id]
    if sort_column == "customer_id":
        keys, ascending = ["customer_id"], [not descending]
    else:
        keys, ascending = [sort_column, "customer_id"], [not descending, True]
    frame = frame.sort_values(keys, ascending=ascending)
    return len(frame), _records(frame.iloc[offset : offset + limit])


def clv_metadata() -> dict:
    frame, card = load_scores()
    return {
        "dataset": "Online Retail II (UK online retailer)",
        "data_period": {"start": DATA_START, "end": card["data_end"]},
        "customers_scored": len(frame),
        "customers_without_repeat_purchases": int((frame["repeat_purchase_days"] == 0).sum()),
        "currency": CURRENCY,
        "measure": (
            "Expected revenue, not profit. No costs or margins are modelled, so this is not "
            "customer lifetime profit."
        ),
        "horizons": {
            "clv_6m": "180 days, the horizon validated on a holdout",
            "clv_12m": "360 days (12 x 30-day months), extrapolated beyond the validated 180 days",
        },
        "discount_annual_rate": card["discount_annual_rate"],
        "tiers": "By percentile rank of clv_12m: Bottom 50%, Next 40%, Top 10%.",
        "spend_basis_note": (
            "Customers with no repeat purchase get an expected order value estimated from "
            "their first purchase; customers with repeat purchases use their own average."
        ),
        "distribution_note": "CLV is heavily skewed: a few customers dominate totals, so prefer medians.",
        "identifier_note": (
            "customer_id is an Online Retail II identifier. It cannot be linked to Olist "
            "customer_unique_id values: the datasets come from different businesses and do not "
            "overlap in time (2009-2011 versus 2016-2018)."
        ),
    }


def clv_summary() -> dict:
    frame, _ = load_scores()
    total_12m = float(frame["clv_12m"].sum())
    tiers = []
    for name in TIER_ORDER:
        part = frame[frame["tier"] == name]
        tier_total = float(part["clv_12m"].sum())
        tiers.append(
            {
                "tier": name,
                "customers": len(part),
                "pct_customers": round(100 * len(part) / len(frame), 2),
                "total_clv_12m": round(tier_total, 2),
                "pct_of_total_clv_12m": round(100 * tier_total / total_12m, 2),
                "mean_clv_12m": round(float(part["clv_12m"].mean()), 2),
                "median_clv_12m": round(float(part["clv_12m"].median()), 2),
                "min_clv_12m": round(float(part["clv_12m"].min()), 2),
                "max_clv_12m": round(float(part["clv_12m"].max()), 2),
                "customers_without_repeat_purchases": int((part["repeat_purchase_days"] == 0).sum()),
            }
        )
    overall = {
        "customers": len(frame),
        "total_clv_6m": round(float(frame["clv_6m"].sum()), 2),
        "total_clv_12m": round(total_12m, 2),
        "mean_clv_12m": round(float(frame["clv_12m"].mean()), 2),
        "median_clv_12m": round(float(frame["clv_12m"].median()), 2),
        "total_historical_revenue": round(float(frame["historical_revenue"].sum()), 2),
    }
    return {
        **clv_metadata(),
        "overall": overall,
        "tiers": tiers,
        "holdout_evaluation": HOLDOUT_EVALUATION,
    }
