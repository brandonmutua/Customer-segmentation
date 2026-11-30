"""RFM scoring and customer segment assignment."""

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
    """Add R, F and M scores."""

    required = [
        "recency_days",
        "monetary",
        "frequency",
    ]

    missing = [
        c for c in required
        if c not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing RFM columns: {missing}"
        )

    out = df.copy()

    out["r_score"] = _quantile_score(
        out["recency_days"],
        ascending=False,
    )

    out["m_score"] = _quantile_score(
        out["monetary"],
        ascending=True,
    )

    out["f_score"] = np.select(
        [
            out["frequency"] >= 3,
            out["frequency"] == 2,
        ],
        [5, 3],
        default=1,
    ).astype(int)

    return out


def _quantile_score(
    values: pd.Series,
    ascending: bool,
) -> pd.Series:

    valid = values.notna()

    result = pd.Series(
        3,
        index=values.index,
        dtype="Int64",
    )

    if valid.sum() == 0:
        return result

    ranks = values.loc[valid].rank(
        method="average",
        ascending=ascending,
    )

    bins = min(5, int(ranks.nunique()))

    if bins <= 1:
        result.loc[valid] = 3

    else:
        labels = (
            [1, 2, 3, 4, 5]
            if bins == 5
            else list(range(1, bins + 1))
        )

        scored = pd.qcut(
            ranks,
            q=bins,
            labels=labels,
        ).astype(int)

        result.loc[valid] = scored.to_numpy()

    return result.astype(int)


def assign_segment(df: pd.DataFrame) -> pd.Series:
    """Assign a segment to each customer."""

    required = [
        "frequency",
        "r_score",
        "m_score",
    ]

    missing = [
        c for c in required
        if c not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing segment columns: {missing}"
        )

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
        np.select(
            conditions,
            SEGMENT_ORDER[:6],
            default=SEGMENT_ORDER[6],
        ),
        index=df.index,
        name="segment",
    )


def build_rfm_segments(
    df: pd.DataFrame,
) -> pd.DataFrame:

    scored = score_rfm(df)

    scored["segment"] = assign_segment(scored)

    return scored


def summarize_segments(
    rfm: pd.DataFrame,
) -> pd.DataFrame:
    """Summarize customer counts and value by segment."""

    required = [
        "segment",
        "customer_unique_id",
        "recency_days",
        "frequency",
        "monetary",
    ]

    missing = [
        c for c in required
        if c not in rfm.columns
    ]

    if missing:
        raise ValueError(
            f"Missing segment summary columns: {missing}"
        )

    summary = rfm.groupby("segment").agg(
        customers=("customer_unique_id", "size"),
        avg_recency_days=("recency_days", "mean"),
        avg_frequency=("frequency", "mean"),
        avg_monetary=("monetary", "mean"),
        total_value=("monetary", "sum"),
    ).reindex(SEGMENT_ORDER)

    total_customers = summary["customers"].sum()
    total_value = summary["total_value"].sum()

    if total_customers:
        summary["pct_customers"] = (
            100 * summary["customers"] / total_customers
        )
    else:
        summary["pct_customers"] = 0

    if total_value:
        summary["pct_value"] = (
            100 * summary["total_value"] / total_value
        )
    else:
        summary["pct_value"] = 0

    return summary