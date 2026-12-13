"""Retention view: which RFM segments are treated as needing attention, and how the repeat-purchase scores
line up with the RFM segments.

The segments and the scores come from different snapshots, so the response carries both dates and notes
that say how the table must be read. Everything is built from the already validated services: nothing is
recomputed from raw data and nothing is written.
"""

from datetime import date, timedelta

import pandas as pd
from django.db import DatabaseError

from predictions import services as prediction_services
from segmentation import services as rfm_services
from src.customer_value_rfm import SEGMENT_ORDER

from .services import _cached, plain

HORIZON_DAYS = 180

# A project rule, not a model output. The wording follows the RFM rules in src/customer_value_rfm.py.
ATTENTION_SEGMENTS = {
    "At-risk customers": (
        "Customers with two or more purchase days whose last purchase was long ago (recency score 1 or 2)."
    ),
    "Lapsed high-value": (
        "Customers with a single purchase day and a high spend (monetary score 4 or 5) whose last purchase "
        "was not recent (recency score 1 to 3)."
    ),
}
ATTENTION_RULE = (
    "Segments treated as needing attention are chosen by a rule for this project, not by a model: "
    + " ".join(f"{name}: {description}" for name, description in ATTENTION_SEGMENTS.items())
)

# Everything a request can fail with, so the view can answer 503 instead of a traceback.
UNAVAILABLE_ERRORS = (DatabaseError, rfm_services.RFMUnavailable, prediction_services.PredictionsUnavailable)


def _model_stats(scored: pd.DataFrame, prefix: str) -> dict:
    if scored.empty:
        return {"median_score": None, "mean_score": None, "mean_percentile": None}
    return {
        "median_score": round(float(scored[f"{prefix}_score"].median()), 6),
        "mean_score": round(float(scored[f"{prefix}_score"].mean()), 6),
        "mean_percentile": round(float(scored[f"{prefix}_percentile"].mean()), 2),
    }


def segment_rows(segments: pd.DataFrame, scores: pd.DataFrame) -> list[dict]:
    """One row per RFM segment, in the project's segment order. Pure function: no data access."""
    merged = segments[["customer_unique_id", "segment"]].merge(scores, on="customer_unique_id", how="left")
    rows = []
    for name in SEGMENT_ORDER:
        part = merged[merged["segment"] == name]
        scored = part[part["logistic_score"].notna()]
        customers = len(part)
        rows.append(
            {
                "segment": name,
                "needs_attention": name in ATTENTION_SEGMENTS,
                "attention_description": ATTENTION_SEGMENTS.get(name),
                "customers": customers,
                "customers_with_scores": len(scored),
                "coverage_pct": round(100 * len(scored) / customers, 2) if customers else None,
                "logistic": _model_stats(scored, "logistic"),
                "lightgbm": _model_stats(scored, "lightgbm"),
            }
        )
    return rows


def build_notes(rfm_date: str, score_date: str, in_sample_warning: str | None) -> list[str]:
    window_end = date.fromisoformat(score_date) + timedelta(days=HORIZON_DAYS)
    if window_end <= date.fromisoformat(rfm_date):
        timing = (
            f"The {HORIZON_DAYS} days after {score_date} had already passed by {rfm_date}, so a customer's "
            "segment partly reflects purchases made after the scores were computed."
        )
    else:
        timing = (
            f"The {HORIZON_DAYS}-day window after {score_date} is not complete by {rfm_date}, so the scores "
            "and the segments describe overlapping periods."
        )
    notes = [
        f"RFM segments are as of {rfm_date}; repeat-purchase scores are as of {score_date}. {timing} Read this "
        "table as how earlier scores line up with later segments, not as the risk profile of a segment today.",
        "Only customers who had ordered before the score date have scores. Coverage shows how many customers of "
        "each segment that is; a segment with low coverage is described by few customers.",
        "Scores rank customers and are not probabilities, so an average score is not an average chance of buying "
        "again. Medians and average percentiles are shown because a few very high scores pull averages up. "
        "Percentile is the rank within the score snapshot (100 = highest score).",
        ATTENTION_RULE,
    ]
    if in_sample_warning:
        notes.append(in_sample_warning)
    return notes


def build_summary(
    segments: pd.DataFrame,
    scores: pd.DataFrame,
    *,
    rfm_date: str,
    frequency_definition: str,
    score_date: str,
    in_sample: bool,
    in_sample_warning: str | None,
    score_note: str,
) -> dict:
    """The full response from the two frames and their reference data. Pure function: no data access."""
    rows = segment_rows(segments, scores)
    return {
        "rfm": {
            "snapshot_date": rfm_date,
            "customers": len(segments),
            "frequency_definition": frequency_definition,
        },
        "scores": {
            "snapshot_date": score_date,
            "customers_scored": len(scores),
            "snapshot_in_training_data": in_sample,
            "in_sample_warning": in_sample_warning if in_sample else None,
            "models": {
                "logistic": "Logistic Regression (reference model)",
                "lightgbm": "LightGBM (challenger model)",
            },
            "note": score_note,
        },
        "coverage": {
            "segmented_customers": len(segments),
            "with_scores": sum(row["customers_with_scores"] for row in rows),
            "scored_not_in_segmentation": int(
                (~scores["customer_unique_id"].isin(segments["customer_unique_id"])).sum()
            ),
        },
        "attention_rule": ATTENTION_RULE,
        "segments": rows,
        "notes": build_notes(rfm_date, score_date, in_sample_warning if in_sample else None),
    }


def retention_summary() -> dict:
    """Built from the cached RFM and score tables, then cached for 15 minutes like the other analytics."""

    def build() -> dict:
        segments = rfm_services.get_scored_customers()
        snapshot = prediction_services.resolve_snapshot(None)
        scores = prediction_services.get_scored_snapshot(snapshot)
        meta = prediction_services.prediction_metadata(snapshot)
        rfm_meta = rfm_services.rfm_metadata()
        return build_summary(
            segments,
            scores,
            rfm_date=plain(rfm_meta["snapshot_date"]),
            frequency_definition=rfm_meta["frequency_definition"],
            score_date=meta["snapshot_date"],
            in_sample=meta["snapshot_in_training_data"],
            in_sample_warning=meta.get("in_sample_warning"),
            score_note=meta["note"],
        )

    return _cached("retention_summary", build)
