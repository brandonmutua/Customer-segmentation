"""K-Means customer segmentation.

Extracted from customer_value_model.ipynb. The selected notebook setup is:
- four clusters;
- feature set B (without frequency);
- log1p on frequency, monetary, average delivery days and average freight;
- median imputation, standardization, then K-Means;
- n_init=10 and random_state=42.
"""
from __future__ import annotations

from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

RANDOM_SEED = 42
KMEANS_K = 4

# The selected "B: without frequency" feature set from the notebook.
KMEANS_FEATURES = [
    "recency_days",
    "monetary",
    "avg_review_score",
    "avg_delivery_days",
    "avg_freight",
]
# The executed notebook output selected these columns for log1p.
LOG_COLS_KM = ["frequency", "monetary", "avg_delivery_days", "avg_freight"]


def make_kmeans_pipeline(
    columns: list[str] | None = None,
    n_clusters: int = KMEANS_K,
) -> Pipeline:
    """Build a reusable preprocessing + K-Means pipeline.

    Preprocessing is fitted together with K-Means, preventing inference-time
    preprocessing drift.
    """
    columns = KMEANS_FEATURES if columns is None else list(columns)
    to_log = [c for c in columns if c in LOG_COLS_KM]
    plain = [c for c in columns if c not in to_log]
    transformers = []

    if to_log:
        transformers.append(
            (
                "log",
                make_pipeline(
                    FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
                    SimpleImputer(strategy="median"),
                    StandardScaler(),
                ),
                to_log,
            )
        )
    if plain:
        transformers.append(
            (
                "plain",
                make_pipeline(
                    SimpleImputer(strategy="median"),
                    StandardScaler(),
                ),
                plain,
            )
        )

    prep = ColumnTransformer(transformers)
    estimator = KMeans(
        n_clusters=n_clusters,
        n_init=10,
        random_state=RANDOM_SEED,
    )
    return Pipeline([("prep", prep), ("model", estimator)])


def _validate_features(df: pd.DataFrame, columns: list[str]) -> None:
    missing = [column for column in columns if column not in df.columns]
    if missing:
        raise ValueError(f"Missing K-Means feature columns: {missing}")


def cluster_profile(df: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    """Describe clusters using the same profile fields as the notebook."""
    tmp = df.copy()
    tmp["cluster"] = np.asarray(labels)
    profile = tmp.groupby("cluster").agg(
        customers=("customer_unique_id", "size"),
        avg_recency_days=("recency_days", "mean"),
        avg_monetary=("monetary", "mean"),
        avg_review=("avg_review_score", "mean"),
        avg_delivery_days=("avg_delivery_days", "mean"),
        avg_freight=("avg_freight", "mean"),
        pct_repeat=("frequency", lambda s: 100 * (s >= 2).mean()),
        total_value=("monetary", "sum"),
    )
    profile["pct_customers"] = 100 * profile["customers"] / profile["customers"].sum()
    profile["pct_value"] = 100 * profile["total_value"] / profile["total_value"].sum()
    return profile


def name_clusters(profile: pd.DataFrame) -> dict[int, str]:
    """Name the four clusters using the notebook's profile-based rules."""
    if len(profile) != KMEANS_K:
        raise ValueError(f"Expected {KMEANS_K} clusters, received {len(profile)}")

    names: dict[int, str] = {}
    names[int(profile["avg_monetary"].idxmax())] = "High-spend, high-freight"
    names[int(profile["avg_review"].idxmin())] = "Poor delivery experience"

    remaining = profile.drop(index=list(names))
    names[int(remaining["avg_recency_days"].idxmin())] = "Recent, small basket"
    names[int(remaining["avg_recency_days"].idxmax())] = "Older, low spend"

    if len(set(names.values())) != KMEANS_K:
        raise ValueError("Cluster naming rules did not produce four unique names")
    return names


def fit_kmeans(
    df: pd.DataFrame,
    columns: list[str] | None = None,
) -> tuple[Pipeline, pd.DataFrame, dict[int, str], pd.DataFrame]:
    """Fit the selected K-Means pipeline and return model, profile, names, output.

    This function trains only when explicitly called by the application or
    training workflow. Importing this module does not train a model.
    """
    columns = KMEANS_FEATURES if columns is None else list(columns)
    required_for_profile = [
        "customer_unique_id", "recency_days", "frequency", "monetary",
        "avg_review_score", "avg_delivery_days", "avg_freight",
    ]
    _validate_features(df, columns)
    _validate_features(df, required_for_profile)

    model = make_kmeans_pipeline(columns=columns, n_clusters=KMEANS_K)
    model.fit(df[columns].astype(float))
    labels = model.predict(df[columns].astype(float))

    profile = cluster_profile(df, labels)
    names = name_clusters(profile)
    clustered = df.copy()
    clustered["cluster"] = labels
    clustered["kmeans_segment"] = pd.Series(labels, index=df.index).map(names)
    return model, profile, names, clustered


def predict_kmeans(
    model: Pipeline,
    df: pd.DataFrame,
    columns: list[str] | None = None,
    names: dict[int, str] | None = None,
) -> pd.DataFrame:
    """Assign new customers using an already-fitted pipeline; does not retrain."""
    columns = KMEANS_FEATURES if columns is None else list(columns)
    _validate_features(df, columns)
    labels = model.predict(df[columns].astype(float))
    result = pd.DataFrame({"cluster": labels}, index=df.index)
    if names is not None:
        result["kmeans_segment"] = result["cluster"].map(names)
    return result


def save_kmeans(
    model: Pipeline,
    path: str,
    names: dict[int, str] | None = None,
    columns: list[str] | None = None,
) -> None:
    """Persist the fitted pipeline and its feature/label metadata."""
    joblib.dump(
        {
            "model": model,
            "feature_columns": KMEANS_FEATURES if columns is None else list(columns),
            "cluster_names": names,
            "n_clusters": KMEANS_K,
            "random_state": RANDOM_SEED,
        },
        path,
    )


def load_kmeans(path: str) -> dict[str, Any]:
    """Load a saved K-Means artifact created by save_kmeans."""
    return joblib.load(path)
