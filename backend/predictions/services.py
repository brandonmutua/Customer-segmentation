"""Repeat-purchase prediction service.

Scores customers with the two production artifacts, using the project's own prediction
functions. Nothing is retrained. Scores rank customers; they are not calibrated probabilities.
"""

import json
import logging
import math
import threading
import time
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd
from django.conf import settings
from django.db import connections
from sklearn.pipeline import Pipeline

from src import customer_value_lightgbm_model as lgbm
from src import customer_value_logistic_regression as lr

logger = logging.getLogger(__name__)

LR_ARTIFACT = "production_logistic_regression.joblib"
LGB_ARTIFACT = "production_lightgbm.joblib"
MODEL_CARD = "model_card.json"
RESULTS_FILE = "final_test_results.csv"
CACHE_TTL_SECONDS = 15 * 60
HORIZON_DAYS = 180

FEATURE_COLUMNS = sorted(set(lgbm.LIGHTGBM_FEATURES) | set(lr.LOGISTIC_FEATURES))
SORT_COLUMNS = {"customer_unique_id", "logistic_score", "lightgbm_score"}

# Test snapshot behind final_test_results.csv (notebook TEST_SNAPSHOT). Customer and
# repeat-buyer counts were verified against marts.pit_features. Update if the models are re-evaluated.
EVALUATION_SNAPSHOT = "2018-03-01"
EVALUATION_CUSTOMERS = 56630
EVALUATION_REPEAT_BUYERS = 670

RESULT_COLUMNS = {
    "model": "model",
    "base_rate_%": "base_rate_pct",
    "pr_auc": "pr_auc",
    "lift": "pr_auc_lift",
    "roc_auc": "roc_auc",
    "precision@10%": "precision_at_10pct",
    "recall@10%": "recall_at_10pct",
    "lift@10%": "lift_at_10pct",
    "brier": "brier",
    "pr_auc_95ci": "pr_auc_95ci",
}
ROLES = {
    "Logistic Regression": "reference",
    "LightGBM": "challenger",
    "Historical rate": "baseline",
    "RFM rule": "baseline",
}


class PredictionsUnavailable(Exception):
    """Raised when artifacts, data or result files cannot produce valid output."""


class SnapshotNotFound(Exception):
    def __init__(self, available: list[str]):
        super().__init__("Unknown snapshot date.")
        self.available = available


@lru_cache(maxsize=1)
def load_models() -> dict:
    """Load and validate both production artifacts. Only our own artifacts are ever loaded."""
    try:
        logistic = joblib.load(settings.MODEL_DIR / LR_ARTIFACT)
        lgb_model = joblib.load(settings.MODEL_DIR / LGB_ARTIFACT)
        card = json.loads((settings.MODEL_DIR / MODEL_CARD).read_text(encoding="utf-8"))
    except Exception as exc:
        raise PredictionsUnavailable("Prediction artifacts could not be loaded") from exc

    if not isinstance(logistic, Pipeline):
        raise PredictionsUnavailable("Logistic Regression artifact is not a fitted pipeline")
    # The pipeline lists 'state' as an input but drops it, so scoring works without it.
    inputs = [c for c in getattr(logistic, "feature_names_in_", []) if c != "state"]
    if inputs != lr.LOGISTIC_FEATURES:
        raise PredictionsUnavailable("Logistic Regression features differ from the source code")
    if list(getattr(lgb_model, "feature_name_", [])) != lgbm.LIGHTGBM_FEATURES:
        raise PredictionsUnavailable("LightGBM features differ from the source code")
    if int(lgb_model.n_estimators) != lgbm.FINAL_LGB_TREES:
        raise PredictionsUnavailable("LightGBM tree count differs from the frozen settings")
    if card.get("primary_model") != "logistic_regression" or card.get("challenger_model") != "lightgbm":
        raise PredictionsUnavailable("Model card roles do not match the expected setup")
    if not card.get("trained_on_snapshots"):
        raise PredictionsUnavailable("Model card does not list training snapshots")
    return {"logistic": logistic, "lightgbm": lgb_model, "card": card}


def score_frame(df: pd.DataFrame, models: dict) -> pd.DataFrame:
    """Score customers with both models (project functions); add within-frame percentiles.

    Missing feature values are passed through as NaN: the logistic pipeline imputes
    medians and LightGBM handles NaN natively.
    """
    out = pd.DataFrame({"customer_unique_id": df["customer_unique_id"].to_numpy()})
    out["logistic_score"] = lr.predict_repeat_purchase(df, model=models["logistic"])
    out["lightgbm_score"] = lgbm.predict_repeat_purchase(df, model=models["lightgbm"])
    for name in ("logistic", "lightgbm"):
        scores = out[f"{name}_score"]
        if not np.isfinite(scores).all() or not scores.between(0, 1).all():
            raise PredictionsUnavailable(f"{name} model produced invalid scores")
        out[f"{name}_percentile"] = (scores.rank(pct=True) * 100).round(2)  # 100 = highest score
        out[f"{name}_score"] = scores.round(6)
    return out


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


def available_snapshots() -> list[str]:
    def build():
        with connections["warehouse"].cursor() as cursor:
            cursor.execute("SELECT DISTINCT snapshot_date FROM marts.pit_features ORDER BY 1")
            return [row[0].isoformat() for row in cursor.fetchall()]

    return _cached("snapshots", build)


def resolve_snapshot(requested) -> str:
    """Return the requested snapshot (a date) as ISO text, or the latest if None."""
    available = available_snapshots()
    if not available:
        raise PredictionsUnavailable("No snapshots found in the warehouse")
    if requested is None:
        return available[-1]
    value = requested.isoformat()
    if value not in available:
        raise SnapshotNotFound(available)
    return value


def _build_scored_snapshot(snapshot: str) -> pd.DataFrame:
    models = load_models()
    sql = (
        "SELECT customer_unique_id, " + ", ".join(FEATURE_COLUMNS)
        + " FROM marts.pit_features WHERE snapshot_date = %s"
    )
    with connections["warehouse"].cursor() as cursor:
        cursor.execute(sql, [snapshot])
        df = pd.DataFrame(cursor.fetchall(), columns=[col[0] for col in cursor.description])

    if df.empty:
        raise PredictionsUnavailable("No customers found for this snapshot")
    if not df["customer_unique_id"].is_unique:
        raise PredictionsUnavailable("Snapshot contains duplicate customers")
    for column in FEATURE_COLUMNS:
        df[column] = df[column].map(lambda value: np.nan if value is None else float(value))
    df = df.sort_values("customer_unique_id").reset_index(drop=True)
    return score_frame(df, models)


def get_scored_snapshot(snapshot: str) -> pd.DataFrame:
    return _cached(("scored", snapshot), lambda: _build_scored_snapshot(snapshot))


def list_predictions(
    *, snapshot: str, limit: int, offset: int, sort_column: str,
    descending: bool, customer_id: str | None = None,
) -> tuple[int, list[dict]]:
    """Return (total_matching, page_of_rows) with a stable ordering."""
    if sort_column not in SORT_COLUMNS:
        raise ValueError(f"Unsupported sort column: {sort_column}")
    frame = get_scored_snapshot(snapshot)
    if customer_id:
        frame = frame[frame["customer_unique_id"] == customer_id]
    if sort_column == "customer_unique_id":
        keys, ascending = ["customer_unique_id"], [not descending]
    else:
        keys, ascending = [sort_column, "customer_unique_id"], [not descending, True]
    frame = frame.sort_values(keys, ascending=ascending)
    return len(frame), frame.iloc[offset : offset + limit].to_dict("records")


def prediction_metadata(snapshot: str, include_comparison: bool = False) -> dict:
    card = load_models()["card"]
    frame = get_scored_snapshot(snapshot)
    in_sample = snapshot in card["trained_on_snapshots"]
    metadata = {
        "snapshot_date": snapshot,
        "customers_scored": len(frame),
        "available_snapshots": available_snapshots(),
        "target": f"customer orders again on a later day within {HORIZON_DAYS} days of the snapshot date",
        "snapshot_in_training_data": in_sample,
        "note": (
            "Scores rank customers by estimated likelihood of buying again. They are not "
            "calibrated probabilities and not guarantees. Percentile is the rank within this "
            "snapshot (100 = highest score)."
        ),
    }
    if in_sample:
        metadata["in_sample_warning"] = (
            "The production models were fitted on this snapshot, so these scores are in-sample "
            "and say nothing about how well the models predict new customers."
        )
    if include_comparison:
        correlation = frame["logistic_score"].corr(frame["lightgbm_score"], method="spearman")
        metadata["rank_correlation_spearman"] = round(float(correlation), 3)
    return metadata


def model_performance() -> dict:
    """Serve the recorded evaluation results verbatim, with their provenance. Nothing is recomputed."""
    card = load_models()["card"]
    try:
        raw = pd.read_csv(settings.OUTPUT_DIR / RESULTS_FILE)
    except Exception as exc:
        raise PredictionsUnavailable("Evaluation results could not be read") from exc
    if set(RESULT_COLUMNS) - set(raw.columns):
        raise PredictionsUnavailable("Evaluation results do not have the expected columns")

    table = raw[list(RESULT_COLUMNS)].rename(columns=RESULT_COLUMNS)
    metrics = []
    for record in table.to_dict("records"):
        clean = {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in record.items()}
        clean["role"] = ROLES.get(clean["model"], "other")
        metrics.append(clean)

    return {
        "task": card.get("task"),
        "reference_model": "Logistic Regression",
        "challenger_model": "LightGBM",
        "promotion_note": (
            "Logistic Regression remains the reference model. LightGBM is the challenger "
            "and has not been promoted to production."
        ),
        "evaluation": {
            "snapshot_date": EVALUATION_SNAPSHOT,
            "customers": EVALUATION_CUSTOMERS,
            "repeat_buyers": EVALUATION_REPEAT_BUYERS,
            "design": (
                "Final out-of-time test: per the notebook design, the evaluated models were "
                "trained on earlier snapshots only."
            ),
            "caveats": [
                "These figures describe the models as fitted before the final refit. The models "
                "served by this API were refit on all ten snapshots, including this one, so they "
                "have no held-out evaluation. The recorded figures were reproduced by the "
                "pre-refit artifacts during backend development.",
                "The test snapshot was scored twice in earlier notebook versions before the final "
                "run (disclosed in the notebook as PRIOR_TEST_LOOKS = 2).",
                "Scores rank customers and are not calibrated probabilities.",
            ],
        },
        "served_models": {
            "trained_on_snapshots": card["trained_on_snapshots"],
            "train_rows": card.get("train_rows"),
            "train_positives": card.get("train_positives"),
            "created_at": card.get("created_at"),
            "note": card.get("note"),
        },
        "metrics": metrics,
    }


PREDICTION_NOTE = (
    "Scores are as of snapshot_date, not a current forecast: the 180-day window after that "
    "date has already passed within this dataset. They rank customers; they are not calibrated "
    "probabilities or guarantees. The production models were fitted on this snapshot, so the "
    "scores are in-sample."
)


def get_customer_predictions(customer_id: str) -> dict | None:
    """Both models' scores for one customer from the latest snapshot, or None if absent."""
    snapshot = resolve_snapshot(None)
    frame = get_scored_snapshot(snapshot)
    match = frame[frame["customer_unique_id"] == customer_id]
    if match.empty:
        return None
    row = match.iloc[0]
    return {
        "snapshot_date": snapshot,
        "logistic_score": float(row["logistic_score"]),
        "logistic_percentile": float(row["logistic_percentile"]),
        "lightgbm_score": float(row["lightgbm_score"]),
        "lightgbm_percentile": float(row["lightgbm_percentile"]),
        "snapshot_in_training_data": snapshot in load_models()["card"]["trained_on_snapshots"],
        "note": PREDICTION_NOTE,
    }
