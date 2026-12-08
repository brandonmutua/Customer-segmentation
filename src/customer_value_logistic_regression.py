"""Logistic Regression repeat-purchase model.

Extracted from customer_value_model.ipynb.
The production artifact is expected at models/production_logistic_regression.joblib.
"""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

RANDOM_SEED = 42
TARGET = "bought_again_180d"

NUMERIC_FEATURES = [
    "order_days", "n_orders", "monetary", "avg_order_value", "total_items",
    "recency_days", "tenure_days", "mean_gap_days", "avg_freight",
    "freight_ratio", "avg_delivery_days", "late_delivery_rate",
    "avg_installments", "credit_card_share", "avg_review_score",
    "low_review_share", "n_reviews",
]
DROP_FOR_LOGISTIC = ["tenure_days", "avg_order_value", "n_reviews"]
LOGISTIC_FEATURES = [c for c in NUMERIC_FEATURES if c not in DROP_FOR_LOGISTIC]

# These are the columns selected by the notebook's skewness comparison.
LOG_COLUMNS = [
    "order_days", "n_orders", "monetary", "recency_days",
    "mean_gap_days", "avg_freight", "avg_delivery_days",
]
OTHER_COLUMNS = [c for c in LOGISTIC_FEATURES if c not in LOG_COLUMNS]

FINAL_LR_C = 100.0
FINAL_LR_CLASS_WEIGHT = None


def prepare_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build the exact Logistic Regression feature frame; labels are not required."""
    missing = [c for c in LOGISTIC_FEATURES if c not in df.columns]
    if missing:
        raise ValueError(f"Missing Logistic Regression features: {missing}")
    X = df[LOGISTIC_FEATURES].copy()
    X[LOGISTIC_FEATURES] = X[LOGISTIC_FEATURES].astype(float)
    return X


def make_logistic_pipeline(
    C: float = FINAL_LR_C,
    class_weight=None,
) -> Pipeline:
    """Recreate the notebook's selected preprocessing + Logistic Regression pipeline."""
    log_block = make_pipeline(
        FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
        SimpleImputer(strategy="median", add_indicator=True),
        StandardScaler(),
    )
    other_block = make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        StandardScaler(),
    )
    prep = ColumnTransformer([
        ("log", log_block, LOG_COLUMNS),
        ("num", other_block, OTHER_COLUMNS),
        ("state", "drop", ["state"]),
    ])
    clf = LogisticRegression(
        C=C, class_weight=class_weight, max_iter=2000,
        random_state=RANDOM_SEED,
    )
    return Pipeline([("prep", prep), ("clf", clf)])


def load_logistic_model(model_path="models/production_logistic_regression.joblib"):
    """Load the already-trained production model. Does not retrain."""
    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(f"Logistic Regression artifact not found: {path}")
    return joblib.load(path)


def predict_repeat_purchase(df: pd.DataFrame, model=None, model_path=None) -> np.ndarray:
    """Return repeat-purchase scores for rows in df, in input row order."""
    if model is None:
        model = load_logistic_model(
            model_path or "models/production_logistic_regression.joblib"
        )
    X = prepare_features(df)
    return model.predict_proba(X)[:, 1]
