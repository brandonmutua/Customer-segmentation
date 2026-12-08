"""LightGBM repeat-purchase model.

Extracted from customer_value_model.ipynb.
The production artifact is expected at models/production_lightgbm.joblib.
"""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import lightgbm as lgb

RANDOM_SEED = 42
TARGET = "bought_again_180d"

LIGHTGBM_FEATURES = [
    "order_days", "n_orders", "monetary", "avg_order_value", "total_items",
    "recency_days", "tenure_days", "mean_gap_days", "avg_freight",
    "freight_ratio", "avg_delivery_days", "late_delivery_rate",
    "avg_installments", "credit_card_share", "avg_review_score",
    "low_review_share", "n_reviews",
]

# Frozen production settings recorded in the notebook.
FINAL_LGB = {
    "num_leaves": 2,
    "min_child_samples": 200,
    "scale_pos_weight": 1.0,
}
FINAL_LGB_TREES = 352


def prepare_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build the exact LightGBM feature frame; labels are not required."""
    missing = [c for c in LIGHTGBM_FEATURES if c not in df.columns]
    if missing:
        raise ValueError(f"Missing LightGBM features: {missing}")
    return df[LIGHTGBM_FEATURES].astype(float)


def make_lightgbm_model(
    num_leaves=FINAL_LGB["num_leaves"],
    min_child_samples=FINAL_LGB["min_child_samples"],
    scale_pos_weight=FINAL_LGB["scale_pos_weight"],
    n_estimators=FINAL_LGB_TREES,
) -> lgb.LGBMClassifier:
    """Recreate the notebook's frozen LightGBM classifier configuration."""
    return lgb.LGBMClassifier(
        n_estimators=n_estimators,
        learning_rate=0.03,
        num_leaves=num_leaves,
        min_child_samples=min_child_samples,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=10.0,
        scale_pos_weight=scale_pos_weight,
        metric="average_precision",
        random_state=RANDOM_SEED,
        n_jobs=-1,
        verbosity=-1,
    )


def load_lightgbm_model(model_path="models/production_lightgbm.joblib"):
    """Load the already-trained production model. Does not retrain."""
    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(f"LightGBM artifact not found: {path}")
    return joblib.load(path)


def predict_repeat_purchase(df: pd.DataFrame, model=None, model_path=None) -> np.ndarray:
    """Return repeat-purchase scores for rows in df, in input row order."""
    if model is None:
        model = load_lightgbm_model(
            model_path or "models/production_lightgbm.joblib"
        )
    X = prepare_features(df)
    return model.predict_proba(X)[:, 1]
