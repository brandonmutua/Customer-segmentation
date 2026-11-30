"""Feature definitions and validation."""

from __future__ import annotations

from typing import Iterable
import pandas as pd

ID_COLUMNS = ["snapshot_date", "customer_unique_id"]
TARGET = "bought_again_180d"

NUMERIC_FEATURES = [
    "order_days",
    "n_orders",
    "monetary",
    "avg_order_value",
    "total_items",
    "recency_days",
    "tenure_days",
    "mean_gap_days",
    "avg_freight",
    "freight_ratio",
    "avg_delivery_days",
    "late_delivery_rate",
    "avg_installments",
    "credit_card_share",
    "avg_review_score",
    "low_review_share",
    "n_reviews",
]

CATEGORICAL_FEATURES = ["state"]

NOT_FEATURES = [
    "last_order_date",
    TARGET,
    "bought_again_270d",
]

DROP_FOR_LOGISTIC = [
    "tenure_days",
    "avg_order_value",
    "n_reviews",
]

FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

LOGISTIC_FEATURES = [
    c for c in FEATURES
    if c not in DROP_FOR_LOGISTIC
]

LIGHTGBM_FEATURES = NUMERIC_FEATURES.copy()


def validate_customer_features(
    df: pd.DataFrame,
    required: Iterable[str] | None = None,
) -> None:
    """Check that required model features are present."""

    columns = list(required) if required is not None else FEATURES

    missing = [
        col for col in columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required customer feature columns: {missing}"
        )

    if df.empty:
        raise ValueError(
            "No customer rows were supplied for scoring."
        )


def prepare_inference_features(
    df: pd.DataFrame,
    kind: str = "lr",
    feature_columns: list[str] | None = None,
) -> pd.DataFrame:
    """Prepare features in the correct order for inference."""

    if kind not in {"lr", "lgb"}:
        raise ValueError("kind must be 'lr' or 'lgb'")

    columns = feature_columns or (
        LOGISTIC_FEATURES
        if kind == "lr"
        else LIGHTGBM_FEATURES
    )

    validate_customer_features(df, columns)

    X = df.loc[:, columns].copy()

    numeric = [
        c for c in columns
        if c in NUMERIC_FEATURES
    ]

    for col in numeric:
        X[col] = pd.to_numeric(
            X[col],
            errors="coerce"
        ).astype(float)

    return X