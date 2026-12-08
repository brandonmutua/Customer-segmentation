"""RFM scoring and rule-based customer segmentation.

Extracted from customer_value_model.ipynb.
Expected input columns: customer_unique_id, recency_days, frequency, monetary.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEGMENT_ORDER = [
    "Champions",
    "Loyal customers",
    "At-risk customers",
    "Potential loyalists",
    "New customers",
    "Lapsed high-value",
    "Low-value or inactive",
]


def score_rfm(df: pd.DataFrame) -> pd.DataFrame:
    """Add R, F and M scores from 1 (worst) to 5 (best).

    The notebook uses qcut for recency and monetary scores, and fixed
    frequency rules because almost every customer has one order day.
    """
    required = {"recency_days", "frequency", "monetary"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required RFM columns: {sorted(missing)}")

    out = df.copy()
    out["r_score"] = pd.qcut(
        out["recency_days"], 5, labels=[5, 4, 3, 2, 1]
    ).astype(int)
    out["m_score"] = pd.qcut(
        out["monetary"], 5, labels=[1, 2, 3, 4, 5]
    ).astype(int)
    out["f_score"] = np.select(
        [out["frequency"] >= 3, out["frequency"] == 2],
        [5, 3],
        default=1,
    ).astype(int)
    return out


def assign_segment(df: pd.DataFrame) -> pd.Series:
    """Assign one RFM segment per customer; first matching rule wins."""
    required = {"frequency", "r_score", "m_score"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required segmentation columns: {sorted(missing)}")

    repeat = df["frequency"] >= 2
    recent = df["r_score"] >= 4
    high_value = df["m_score"] >= 4

    conditions = [
        repeat & recent & high_value,
        repeat & (df["r_score"] >= 3),
        repeat,
        ~repeat & recent & high_value,
        ~repeat & recent,
        ~repeat & high_value,
    ]
    return pd.Series(
        np.select(conditions, SEGMENT_ORDER[:6], default=SEGMENT_ORDER[6]),
        index=df.index,
        name="segment",
    )


def build_rfm(df: pd.DataFrame) -> pd.DataFrame:
    """Apply notebook RFM scores and the seven rule-based segments."""
    out = score_rfm(df)
    out["segment"] = assign_segment(out)
    return out


def rfm_segment_profile(rfm: pd.DataFrame) -> pd.DataFrame:
    """Return customer counts and value contribution by RFM segment."""
    required = {"customer_unique_id", "recency_days", "frequency", "monetary", "segment"}
    missing = required.difference(rfm.columns)
    if missing:
        raise ValueError(f"Missing required profile columns: {sorted(missing)}")

    profile = rfm.groupby("segment").agg(
        customers=("customer_unique_id", "size"),
        avg_recency_days=("recency_days", "mean"),
        avg_frequency=("frequency", "mean"),
        avg_monetary=("monetary", "mean"),
        total_value=("monetary", "sum"),
    ).reindex(SEGMENT_ORDER)
    profile["pct_customers"] = 100 * profile["customers"] / profile["customers"].sum()
    profile["pct_value"] = 100 * profile["total_value"] / profile["total_value"].sum()
    return profile
