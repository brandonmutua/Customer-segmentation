"""Scoring of new rows with the two production models.

Nothing is stored: a request is validated, scored and answered. The caller supplies the engineered features of one
customer per row (the same features the warehouse builds); this module cannot derive them from raw orders.
A row is scored exactly as the stored scores were, by the project's own predict functions. Percentiles compare
each score with the stored scores of the latest reference snapshot, so a row gets the same answer alone or in a batch.
"""

import math
import re

import numpy as np
import pandas as pd
from django.conf import settings
from django.db import DatabaseError, connections

from src import customer_value_lightgbm_model as lgbm
from src import customer_value_logistic_regression as lr

from . import services

DEFAULT_MAX_SCORE_ROWS = 2000
DEFAULT_MAX_BODY_BYTES = 2_000_000
MAX_ID_LENGTH = 64
MAX_REPORTED_ROW_ERRORS = 20
MODEL_CHOICES = ("logistic", "lightgbm", "both")

MODEL_FEATURES = {"logistic": list(lr.LOGISTIC_FEATURES), "lightgbm": list(lgbm.LIGHTGBM_FEATURES)}
ALL_FEATURES = list(dict.fromkeys(MODEL_FEATURES["lightgbm"] + MODEL_FEATURES["logistic"]))
MODEL_LABELS = {
    "logistic": "Logistic Regression (reference model)",
    "lightgbm": "LightGBM (challenger model)",
}

# Only definitions that follow directly from the warehouse's feature SQL. Features not listed are shown with no
# description rather than a guess.
DESCRIPTIONS = {
    "n_orders": "Number of orders placed before the snapshot date.",
    "order_days": "Number of distinct days with an order before the snapshot date.",
    "recency_days": "Days from the customer's last order to the snapshot date.",
    "tenure_days": "Days from the customer's first order to the snapshot date.",
}

UNAVAILABLE_ERRORS = (DatabaseError, services.PredictionsUnavailable)

_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
assert all(_NAME.match(name) for name in ALL_FEATURES)  # these names are put into SQL text


def max_rows() -> int:
    return int(getattr(settings, "SCORE_MAX_ROWS", DEFAULT_MAX_SCORE_ROWS))


def max_body_bytes() -> int:
    return int(getattr(settings, "SCORE_MAX_BODY_BYTES", DEFAULT_MAX_BODY_BYTES))


def needed_features(model: str) -> list[str]:
    return list(ALL_FEATURES) if model == "both" else list(MODEL_FEATURES[model])


class ScoreRequestError(Exception):
    """A request the caller must fix. Carries the error code and details for the response."""

    def __init__(self, code: str, detail: str, errors: dict | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.errors = errors


# ---------------------------------------------------------------- the reference snapshot

def _reference_sql() -> str:
    parts = ["count(*) AS n"]
    for name in ALL_FEATURES:
        col = f"{name}::double precision"
        parts += [
            f"min({col}) AS {name}__min",
            f"max({col}) AS {name}__max",
            f"percentile_cont(0.5) WITHIN GROUP (ORDER BY {col}) AS {name}__median",
            f"count(*) FILTER (WHERE {name} IS NULL) AS {name}__missing",
        ]
    return "SELECT " + ", ".join(parts) + " FROM marts.pit_features WHERE snapshot_date = %s"


REFERENCE_SQL = _reference_sql()


def _number(value):
    return None if value is None else float(value)


def feature_reference() -> dict:
    """Observed minimum, maximum, median and missing share of every feature in the latest snapshot."""
    snapshot = services.resolve_snapshot(None)

    def build() -> dict:
        with connections["warehouse"].cursor() as cursor:
            cursor.execute(REFERENCE_SQL, [snapshot])
            names = [column[0] for column in cursor.description]
            values = dict(zip(names, cursor.fetchone()))
        customers = int(values["n"])
        if not customers:
            raise services.PredictionsUnavailable("The reference snapshot has no customers")
        features = {}
        for name in ALL_FEATURES:
            missing = int(values[f"{name}__missing"])
            features[name] = {
                "min": _number(values[f"{name}__min"]),
                "max": _number(values[f"{name}__max"]),
                "median": _number(values[f"{name}__median"]),
                "missing": missing,
                "missing_share": missing / customers,
            }
        return {"snapshot_date": snapshot, "customers": customers, "features": features}

    return services._cached(("feature_reference", snapshot), build)


def reference_distribution() -> tuple[str, dict]:
    """The stored scores of the reference snapshot, sorted, for each model."""
    snapshot = services.resolve_snapshot(None)

    def build() -> dict:
        frame = services.get_scored_snapshot(snapshot)
        return {
            "logistic": np.sort(frame["logistic_score"].to_numpy(dtype=float)),
            "lightgbm": np.sort(frame["lightgbm_score"].to_numpy(dtype=float)),
        }

    return snapshot, services._cached(("score_reference", snapshot), build)


def percentiles(values: np.ndarray, reference_sorted: np.ndarray) -> np.ndarray:
    """Share (0 to 100) of the reference customers whose score is at or below each value."""
    return np.round(100.0 * np.searchsorted(reference_sorted, values, side="right") / len(reference_sorted), 2)


# ---------------------------------------------------------------- the input schema

def input_schema() -> dict:
    reference = feature_reference()
    snapshot, _ = reference_distribution()
    in_sample = snapshot in services.load_models()["card"]["trained_on_snapshots"]

    features = []
    for name in ALL_FEATURES:
        stats = reference["features"][name]
        features.append(
            {
                "name": name,
                "type": "number",
                "used_by": [key for key in ("logistic", "lightgbm") if name in MODEL_FEATURES[key]],
                "required": stats["missing"] == 0,
                "non_negative": stats["min"] is not None and stats["min"] >= 0,
                "description": DESCRIPTIONS.get(name),
                "observed": {"min": stats["min"], "median": stats["median"], "max": stats["max"]},
                "missing_in_reference_pct": round(100 * stats["missing_share"], 2),
            }
        )
    return {
        "models": [
            {"key": key, "name": MODEL_LABELS[key], "features": MODEL_FEATURES[key]} for key in ("logistic", "lightgbm")
        ],
        "default_model": "both",
        "reference": {
            "snapshot_date": snapshot,
            "customers": reference["customers"],
            "snapshot_in_training_data": in_sample,
        },
        "features": features,
        "limits": {"max_rows": max_rows(), "max_body_bytes": max_body_bytes()},
        "request_format": {
            "method": "POST",
            "path": "/api/predictions/score/",
            "content_type": "application/json",
            "body": {
                "model": "logistic, lightgbm or both (optional, default both)",
                "rows": [{"id": f"optional label, up to {MAX_ID_LENGTH} characters", "features": {"<feature name>": "number or null"}}],
            },
        },
        "example_row": {
            name: round(reference["features"][name]["median"], 4)
            for name in ALL_FEATURES
            if reference["features"][name]["median"] is not None
        },
        "notes": [
            "Each row holds the engineered features of one customer, as the warehouse builds them. This API cannot "
            "compute them from raw orders, so they must be calculated the same way.",
            "A required feature must be present. An optional feature (one that is sometimes missing in the reference "
            "snapshot) may be null or left out; both models handle that: Logistic Regression fills it with the median "
            "and adds a missing-value indicator, LightGBM reads it as missing.",
            "Only features a chosen model uses are needed. Other known features in a row are ignored and listed in "
            "ignored_features.",
            "Scores rank customers and are not probabilities. A percentile compares a score with the stored scores of "
            "the reference snapshot's customers, so it does not depend on the other rows you send.",
            "Values outside the observed range still get a score, with a warning on that row.",
            "Nothing you send is stored.",
        ],
    }


# ---------------------------------------------------------------- validation

def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_request(body, reference_features: dict) -> dict:
    """Check a request and return the model, row labels, a feature table and the ignored features.

    Every problem is reported by row; nothing is corrected silently and nothing is scored if any row is invalid.
    """
    if not isinstance(body, dict):
        raise ScoreRequestError("validation_error", "The request body must be a JSON object with a 'rows' list.")
    unexpected = sorted(set(body) - {"model", "rows"})
    if unexpected:
        raise ScoreRequestError("validation_error", "The request has fields that are not allowed.", {"unexpected_fields": unexpected})
    model = body.get("model", "both")
    if model not in MODEL_CHOICES:
        raise ScoreRequestError("validation_error", "Unknown model.", {"model": [f"Choose one of: {', '.join(MODEL_CHOICES)}."]})
    rows = body.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ScoreRequestError("validation_error", "'rows' must be a non-empty list.")
    limit = max_rows()
    if len(rows) > limit:
        raise ScoreRequestError(
            "too_many_rows", f"The request has {len(rows):,} rows and the limit is {limit:,}.", {"max_rows": limit}
        )

    needed = needed_features(model)
    needed_set = set(needed)
    labels: list = []
    table: list[list[float]] = []
    ignored: set[str] = set()
    reported: list[dict] = []
    invalid = 0

    for index, row in enumerate(rows):
        problems: list[str] = []
        label = None
        vector = [math.nan] * len(needed)
        if not isinstance(row, dict):
            problems.append("must be an object with a 'features' object")
        else:
            extra = sorted(set(row) - {"id", "features"})
            if extra:
                problems.append(f"has fields that are not allowed: {', '.join(extra)}")
            raw_id = row.get("id")
            if raw_id is not None:
                if (isinstance(raw_id, str) and len(raw_id) <= MAX_ID_LENGTH) or (_is_number(raw_id) and isinstance(raw_id, int)):
                    label = str(raw_id)
                else:
                    problems.append(f"id must be text of at most {MAX_ID_LENGTH} characters, or a whole number")
            features = row.get("features")
            if not isinstance(features, dict):
                problems.append("'features' must be an object")
            else:
                for name in sorted(set(features) - set(ALL_FEATURES)):
                    problems.append(f"unknown feature '{name}'")
                ignored.update(set(features) & set(ALL_FEATURES) - needed_set)
                for position, name in enumerate(needed):
                    info = reference_features[name]
                    value = features.get(name)
                    if value is None:
                        if info["missing"] == 0:
                            problems.append(f"{name} is required")
                        continue
                    if not _is_number(value):
                        problems.append(f"{name} must be a number")
                    elif not math.isfinite(value):
                        problems.append(f"{name} must be a finite number")
                    elif info["min"] is not None and info["min"] >= 0 and value < 0:
                        problems.append(f"{name} must not be negative")
                    else:
                        vector[position] = float(value)
        if problems:
            invalid += 1
            if len(reported) < MAX_REPORTED_ROW_ERRORS:
                reported.append({"row": index, "id": label, "problems": problems})
        labels.append(label)
        table.append(vector)

    if invalid:
        raise ScoreRequestError(
            "invalid_rows",
            f"{invalid:,} of {len(rows):,} rows have problems. Nothing was scored.",
            {"invalid_rows": invalid, "shown": len(reported), "rows": reported},
        )
    return {
        "model": model,
        "labels": labels,
        "frame": pd.DataFrame(table, columns=needed, dtype=float),
        "ignored": sorted(ignored),
    }


def range_warnings(frame: pd.DataFrame, reference_features: dict) -> list[list[str]]:
    """Per row: values outside the range seen in the reference snapshot."""
    warnings: list[list[str]] = [[] for _ in range(len(frame))]
    for name in frame.columns:
        low, high = reference_features[name]["min"], reference_features[name]["max"]
        for position, value in enumerate(frame[name].to_numpy()):
            if np.isnan(value):
                continue
            if low is not None and value < low:
                warnings[position].append(f"{name} ({value:g}) is below the lowest value seen in the reference snapshot ({low:g}).")
            elif high is not None and value > high:
                warnings[position].append(f"{name} ({value:g}) is above the highest value seen in the reference snapshot ({high:g}).")
    return warnings


# ---------------------------------------------------------------- scoring

def score(model: str, frame: pd.DataFrame) -> dict:
    """Scores from the project's own predict functions, checked and rounded like the stored scores."""
    models = services.load_models()
    out = {}
    if model in ("logistic", "both"):
        out["logistic"] = lr.predict_repeat_purchase(frame, model=models["logistic"])
    if model in ("lightgbm", "both"):
        out["lightgbm"] = lgbm.predict_repeat_purchase(frame, model=models["lightgbm"])
    for name, values in out.items():
        values = np.asarray(values, dtype=float)
        if not np.isfinite(values).all() or ((values < 0) | (values > 1)).any():
            raise services.PredictionsUnavailable(f"The {name} model produced invalid scores")
        out[name] = np.round(values, 6)
    return out


def score_request(body) -> dict:
    reference = feature_reference()
    validated = validate_request(body, reference["features"])
    scores = score(validated["model"], validated["frame"])
    snapshot, distribution = reference_distribution()
    ranks = {name: percentiles(values, distribution[name]) for name, values in scores.items()}
    warnings = range_warnings(validated["frame"], reference["features"])

    results = []
    for position, label in enumerate(validated["labels"]):
        item = {"index": position, "id": label, "warnings": warnings[position]}
        for name in scores:
            item[name] = {"score": float(scores[name][position]), "percentile": float(ranks[name][position])}
        results.append(item)

    return {
        "model": validated["model"],
        "models": [MODEL_LABELS[key] for key in scores],
        "count": len(results),
        "reference": {
            "snapshot_date": snapshot,
            "customers": reference["customers"],
            "snapshot_in_training_data": snapshot in services.load_models()["card"]["trained_on_snapshots"],
        },
        "ignored_features": validated["ignored"],
        "results": results,
        "notes": [
            "Scores rank customers. They are not probabilities or guarantees.",
            f"Percentile is the share of the {reference['customers']:,} customers in the {snapshot} reference snapshot "
            "whose stored score is at or below this score. That snapshot was part of the models' training data, so "
            "the comparison is with in-sample scores.",
            "A row's score and percentile do not depend on the other rows in the request.",
        ],
    }
