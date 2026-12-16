"""RFM segmentation service.

Scores customers with the fixed boundaries saved in production_rfm_segmentation.joblib
and assigns segments with the project's own rules (src.customer_value_rfm).
"""

import logging
import threading
import time
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd
from django.conf import settings
from django.db import connections

from src.customer_value_rfm import SEGMENT_ORDER, assign_segment, rfm_segment_profile

logger = logging.getLogger(__name__)

ARTIFACT_NAME = "production_rfm_segmentation.joblib"
REQUIRED_KEYS = {
    "recency_bins", "recency_labels", "monetary_bins", "monetary_labels",
    "frequency_rule", "segment_order", "n_customers_fitted",
}
NUMERIC_COLUMNS = ["recency_days", "frequency", "monetary"]
CACHE_TTL_SECONDS = 15 * 60

# The scored table is built from marts.segmentation_features, the same table the
# notebook scored. Its `frequency` counts distinct purchase days.
SNAPSHOT_SQL = (
    "SELECT customer_unique_id, snapshot_date, recency_days, frequency, monetary "
    "FROM marts.segmentation_features"
)


class RFMUnavailable(Exception):
    """Raised when the artifact or warehouse data cannot produce a valid RFM table."""


@lru_cache(maxsize=1)
def load_artifact() -> dict:
    """Load and validate the saved RFM settings. Only our own artifact is ever loaded."""
    try:
        artifact = joblib.load(settings.MODEL_DIR / ARTIFACT_NAME)
    except (OSError, ValueError) as exc:
        raise RFMUnavailable("RFM artifact could not be loaded") from exc
    if not isinstance(artifact, dict) or REQUIRED_KEYS - set(artifact):
        raise RFMUnavailable("RFM artifact does not have the expected structure")
    if list(artifact["segment_order"]) != SEGMENT_ORDER:
        raise RFMUnavailable("RFM artifact segment order differs from the source code")
    return artifact


def score_frame(df: pd.DataFrame, artifact: dict) -> pd.DataFrame:
    """Add r/f/m scores (fixed boundaries) and the segment (project rules)."""
    out = df.copy()
    out["r_score"] = pd.cut(
        out["recency_days"], bins=artifact["recency_bins"], labels=artifact["recency_labels"]
    ).astype(int)
    out["m_score"] = pd.cut(
        out["monetary"], bins=artifact["monetary_bins"], labels=artifact["monetary_labels"]
    ).astype(int)
    rule = artifact["frequency_rule"]
    out["f_score"] = np.select(
        [
            out["frequency"] >= rule["score_5_min_order_days"],
            out["frequency"] == rule["score_3_order_days"],
        ],
        [5, 3],
        default=rule["default_score"],
    ).astype(int)
    out["segment"] = assign_segment(out)
    return out


def _build_scored_frame() -> pd.DataFrame:
    artifact = load_artifact()
    with connections["warehouse"].cursor() as cursor:
        cursor.execute(SNAPSHOT_SQL)
        columns = [col[0] for col in cursor.description]
        df = pd.DataFrame(cursor.fetchall(), columns=columns)

    if df.empty:
        raise RFMUnavailable("No customers found for segmentation")
    if df["snapshot_date"].nunique() != 1:
        raise RFMUnavailable("Segmentation table mixes several snapshot dates")
    for column in NUMERIC_COLUMNS:
        if df[column].isna().any():
            raise RFMUnavailable(f"Null values found in {column}")
        df[column] = df[column].astype(float)

    df = df.sort_values("customer_unique_id").reset_index(drop=True)
    return score_frame(df, artifact)


# In-memory cache: the warehouse snapshot is static, so scoring once per 15 minutes
# is enough. Each server process keeps its own copy (a few MB).
_cache = {"frame": None, "loaded_at": 0.0}
_lock = threading.RLock()


def get_scored_customers() -> pd.DataFrame:
    with _lock:
        age = time.monotonic() - _cache["loaded_at"]
        if _cache["frame"] is None or age > CACHE_TTL_SECONDS:
            _cache["frame"] = _build_scored_frame()
            _cache["loaded_at"] = time.monotonic()
        return _cache["frame"]


# Orderings accepted by the list. The key is the name used in the API, the value is the column in the scored table.
RFM_SORT_FIELDS = {
    "customer_unique_id": "customer_unique_id",
    "monetary": "monetary",
    "recency_days": "recency_days",
    "purchase_days": "frequency",
}
RFM_ORDERING_CHOICES = ["customer_unique_id"] + [
    choice for name in RFM_SORT_FIELDS if name != "customer_unique_id" for choice in (name, f"-{name}")
]


def list_rfm_customers(
    *, limit: int, offset: int, segment: str | None = None, ordering: str = "customer_unique_id"
):
    """Return (total_matching, page_of_rows). Ties are broken by customer_unique_id so pages are stable."""
    field = ordering.lstrip("-")
    if field not in RFM_SORT_FIELDS:
        raise ValueError(f"Unsupported ordering: {ordering}")
    column = RFM_SORT_FIELDS[field]
    descending = ordering.startswith("-")

    frame = get_scored_customers()
    if segment:
        frame = frame[frame["segment"] == segment]
    if column == "customer_unique_id":
        frame = frame.sort_values("customer_unique_id", ascending=not descending)
    else:
        frame = frame.sort_values([column, "customer_unique_id"], ascending=[not descending, True])
    page = frame.iloc[offset : offset + limit]
    return len(frame), page.to_dict("records")


def rfm_metadata() -> dict:
    frame = get_scored_customers()
    return {
        "snapshot_date": frame["snapshot_date"].iloc[0],
        "customers_scored": len(frame),
        "frequency_definition": "distinct purchase days",
        "recency_definition": "days from last order to snapshot_date",
        "note": "Customers without a delivered order are not in the segmentation snapshot.",
    }


def _number(value):
    return None if pd.isna(value) else float(value)


def rfm_summary() -> dict:
    """Segment-level profile using the project's own rfm_segment_profile()."""
    frame = get_scored_customers()
    profile = rfm_segment_profile(frame)
    segments = []
    for name, row in profile.iterrows():
        segments.append(
            {
                "segment": name,
                "customers": 0 if pd.isna(row["customers"]) else int(row["customers"]),
                "pct_customers": _number(row["pct_customers"]),
                "avg_recency_days": _number(row["avg_recency_days"]),
                "avg_purchase_days": _number(row["avg_frequency"]),
                "avg_monetary": _number(row["avg_monetary"]),
                "total_value": _number(row["total_value"]),
                "pct_value": _number(row["pct_value"]),
            }
        )
    return {**rfm_metadata(), "segments": segments}
def get_customer_rfm(customer_id: str) -> dict | None:
    """Return one customer's RFM scores and segment, or None if not in the snapshot."""
    frame = get_scored_customers()
    match = frame[frame["customer_unique_id"] == customer_id]
    if match.empty:
        return None
    return match.iloc[0].to_dict()