"""K-Means customer segmentation service.

Loads the fitted pipeline from production_kmeans_segmenter.joblib and assigns customers
to clusters. Nothing is retrained: only model.predict is called.
"""

import logging
import math
import threading
import time
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd
import sklearn
from django.conf import settings
from django.db import connections

from src import customer_value_kmeans as km

logger = logging.getLogger(__name__)

ARTIFACT_NAME = "production_kmeans_segmenter.joblib"
REQUIRED_KEYS = {
    "pipeline", "feature_columns", "log_columns", "cluster_names", "k", "sklearn_version",
}
CACHE_TTL_SECONDS = 15 * 60

COLUMNS = [
    "customer_unique_id", "snapshot_date", "recency_days", "frequency", "monetary",
    "avg_review_score", "avg_delivery_days", "avg_freight",
]
NUMERIC_COLUMNS = COLUMNS[2:]
# Missing review score or delivery time is imputed by the pipeline; these must be complete.
REQUIRED_COMPLETE = ["recency_days", "frequency", "monetary", "avg_freight"]
SNAPSHOT_SQL = "SELECT " + ", ".join(COLUMNS) + " FROM marts.segmentation_features"


class KMeansUnavailable(Exception):
    """Raised when the artifact or warehouse data cannot produce valid K-Means output."""


@lru_cache(maxsize=1)
def load_artifact() -> dict:
    """Load and validate the saved K-Means artifact. Only our own artifact is ever loaded."""
    try:
        artifact = joblib.load(settings.MODEL_DIR / ARTIFACT_NAME)
    except Exception as exc:  # any failure to read or unpickle means the model is unusable
        raise KMeansUnavailable("K-Means artifact could not be loaded") from exc

    if not isinstance(artifact, dict) or REQUIRED_KEYS - set(artifact):
        raise KMeansUnavailable("K-Means artifact does not have the expected structure")

    features = list(artifact["feature_columns"])
    pipeline = artifact["pipeline"]
    names = {int(key): value for key, value in artifact["cluster_names"].items()}

    if features != km.KMEANS_FEATURES:
        raise KMeansUnavailable("K-Means artifact features differ from the source code")
    if list(getattr(pipeline, "feature_names_in_", features)) != features:
        raise KMeansUnavailable("K-Means pipeline was fitted on different columns")
    if int(artifact["k"]) != km.KMEANS_K:
        raise KMeansUnavailable("K-Means artifact has an unexpected cluster count")
    if set(names) != set(range(km.KMEANS_K)) or len(set(names.values())) != km.KMEANS_K:
        raise KMeansUnavailable("K-Means cluster names are invalid")
    if artifact["sklearn_version"] != sklearn.__version__:
        logger.warning(
            "K-Means artifact was saved with scikit-learn %s but %s is installed",
            artifact["sklearn_version"], sklearn.__version__,
        )
    return {**artifact, "feature_columns": features, "cluster_names": names}


def predict_frame(df: pd.DataFrame, artifact: dict) -> pd.DataFrame:
    """Assign clusters with the fitted pipeline; flag rows whose inputs were imputed."""
    features = artifact["feature_columns"]
    out = df.copy()
    out["has_imputed_inputs"] = out[features].isna().any(axis=1)
    prediction = km.predict_kmeans(
        artifact["pipeline"], out, columns=features, names=artifact["cluster_names"]
    )
    out["cluster"] = prediction["cluster"].to_numpy()
    out["kmeans_segment"] = prediction["kmeans_segment"].to_numpy()
    return out


def _build_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    artifact = load_artifact()
    with connections["warehouse"].cursor() as cursor:
        cursor.execute(SNAPSHOT_SQL)
        df = pd.DataFrame(cursor.fetchall(), columns=[col[0] for col in cursor.description])

    if df.empty:
        raise KMeansUnavailable("No customers found for K-Means segmentation")
    if df["snapshot_date"].nunique() != 1:
        raise KMeansUnavailable("Segmentation table mixes several snapshot dates")
    for column in NUMERIC_COLUMNS:
        df[column] = df[column].map(lambda value: np.nan if value is None else float(value))
    incomplete = [c for c in REQUIRED_COMPLETE if df[c].isna().any()]
    if incomplete:
        raise KMeansUnavailable(f"Null values found in {incomplete}")

    df = df.sort_values("customer_unique_id").reset_index(drop=True)
    frame = predict_frame(df, artifact)

    # Safety check: the saved names must still describe the clusters we just predicted.
    profile = km.cluster_profile(frame, frame["cluster"].to_numpy())
    try:
        recomputed = km.name_clusters(profile)
    except ValueError as exc:
        raise KMeansUnavailable("Cluster profile no longer supports the cluster names") from exc
    if recomputed != artifact["cluster_names"]:
        raise KMeansUnavailable("Saved cluster names disagree with the cluster profile")
    return frame, profile


_cache = {"data": None, "loaded_at": 0.0}
_lock = threading.RLock()


def get_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    with _lock:
        age = time.monotonic() - _cache["loaded_at"]
        if _cache["data"] is None or age > CACHE_TTL_SECONDS:
            _cache["data"] = _build_data()
            _cache["loaded_at"] = time.monotonic()
        return _cache["data"]


OUTPUT_COLUMNS = [
    "customer_unique_id", "cluster", "kmeans_segment", "recency_days", "frequency",
    "monetary", "avg_review_score", "avg_delivery_days", "avg_freight", "has_imputed_inputs",
]


def _records(frame: pd.DataFrame) -> list[dict]:
    """Rows as dicts with NaN replaced by None (NaN is not valid JSON)."""
    return [
        {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in row.items()}
        for row in frame[OUTPUT_COLUMNS].to_dict("records")
    ]


def list_kmeans_customers(*, limit: int, offset: int, segment: str | None = None):
    frame, _ = get_data()
    if segment:
        frame = frame[frame["kmeans_segment"] == segment]
    return len(frame), _records(frame.iloc[offset : offset + limit])


def get_customer_kmeans(customer_id: str) -> dict | None:
    frame, _ = get_data()
    match = frame[frame["customer_unique_id"] == customer_id]
    return _records(match)[0] if len(match) else None


def kmeans_metadata() -> dict:
    frame, _ = get_data()
    return {
        "snapshot_date": frame["snapshot_date"].iloc[0],
        "customers_scored": len(frame),
        "features": load_artifact()["feature_columns"],
        "customers_with_imputed_inputs": int(frame["has_imputed_inputs"].sum()),
        "note": (
            "Clusters are descriptive groups named from each cluster's averages. They are "
            "not ranked and do not predict behaviour. Customers without a delivered order "
            "are not in this snapshot. pct_repeat is the share with 2+ purchase days."
        ),
    }


def kmeans_summary() -> dict:
    _, profile = get_data()
    names = load_artifact()["cluster_names"]
    clusters = []
    for cluster_id, row in profile.sort_index().iterrows():
        clusters.append(
            {
                "cluster": int(cluster_id),
                "segment": names[int(cluster_id)],
                "customers": int(row["customers"]),
                "pct_customers": float(row["pct_customers"]),
                "avg_recency_days": float(row["avg_recency_days"]),
                "avg_monetary": float(row["avg_monetary"]),
                "avg_review_score": float(row["avg_review"]),
                "avg_delivery_days": float(row["avg_delivery_days"]),
                "avg_freight": float(row["avg_freight"]),
                "pct_repeat": float(row["pct_repeat"]),
                "total_value": float(row["total_value"]),
                "pct_value": float(row["pct_value"]),
            }
        )
    return {**kmeans_metadata(), "clusters": clusters}
