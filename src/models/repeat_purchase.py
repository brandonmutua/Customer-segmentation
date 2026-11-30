"""Load and use saved repeat-purchase models."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.features.customer_features import (
    prepare_inference_features,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = PROJECT_ROOT / "models"


def load_model_card(model_dir=MODEL_DIR):
    """Load metadata for the production models."""

    path = Path(model_dir) / "model_card.json"

    if not path.exists():
        raise FileNotFoundError(
            f"Model card not found: {path}"
        )

    with open(path, "r") as file:
        return json.load(file)


class RepeatPurchaseModel:
    """Load saved models and score customers."""

    def __init__(self, model_dir=MODEL_DIR):

        self.model_dir = Path(model_dir)

        self.card = load_model_card(self.model_dir)

        self.lr_features = self.card["logistic_features"]
        self.lgb_features = self.card["lightgbm_features"]

        lr_path = (
            self.model_dir
            / "production_logistic_regression.joblib"
        )

        lgb_path = (
            self.model_dir
            / "production_lightgbm.joblib"
        )

        if not lr_path.exists():
            raise FileNotFoundError(
                f"Logistic Regression model missing: {lr_path}"
            )

        if not lgb_path.exists():
            raise FileNotFoundError(
                f"LightGBM model missing: {lgb_path}"
            )

        self.lr = joblib.load(lr_path)
        self.lgb = joblib.load(lgb_path)

    def score(self, df, model="primary"):
        """Predict repeat-purchase scores and rank customers."""

        if model == "primary":
            estimator = self.lr
            features = self.lr_features
            kind = "lr"
            model_name = "Logistic Regression"

        elif model == "challenger":
            estimator = self.lgb
            features = self.lgb_features
            kind = "lgb"
            model_name = "LightGBM"

        else:
            raise ValueError(
                "model must be 'primary' or 'challenger'"
            )

        X = prepare_inference_features(
            df,
            kind=kind,
            feature_columns=features,
        )

        scores = estimator.predict_proba(X)[:, 1]

        if not np.isfinite(scores).all():
            raise ValueError(
                "Model generated invalid scores."
            )

        result = df.copy()

        result["repeat_purchase_score"] = scores
        result["model_name"] = model_name

        result["customer_rank"] = (
            result["repeat_purchase_score"]
            .rank(
                method="first",
                ascending=False,
            )
            .astype(int)
        )

        return (
            result
            .sort_values("customer_rank")
            .reset_index(drop=True)
        )

    def score_top_fraction(
        self,
        df,
        fraction=0.10,
        model="primary",
    ):
        """Return the highest-ranked fraction of customers."""

        if not 0 < fraction <= 1:
            raise ValueError(
                "fraction must be between 0 and 1"
            )

        scored = self.score(df, model=model)

        n_top = max(
            1,
            int(np.ceil(fraction * len(scored))),
        )

        return scored.head(n_top).copy()