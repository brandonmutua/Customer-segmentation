"""Snapshot monitoring and campaign evaluation."""

from __future__ import annotations

import math
import numpy as np
import pandas as pd


def evaluate_mature_snapshot(
    df: pd.DataFrame,
    target_col: str = "bought_again_180d",
    score_col: str = "repeat_purchase_score",
    top_fraction: float = 0.10,
) -> dict:
    """Calculate base rate, precision and lift on a mature snapshot."""

    if not 0 < top_fraction <= 1:
        raise ValueError(
            "top_fraction must be between 0 and 1"
        )

    required = [
        target_col,
        score_col,
    ]

    missing = [
        c for c in required
        if c not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing monitoring columns: {missing}"
        )

    data = df[required].dropna()

    if data.empty:
        raise ValueError(
            "No labeled rows available for monitoring"
        )

    y = data[target_col].astype(int).to_numpy()

    scores = data[score_col].astype(float).to_numpy()

    if not set(np.unique(y)).issubset({0, 1}):
        raise ValueError(
            f"{target_col} must contain only 0/1 labels"
        )

    base_rate = float(y.mean())

    k = max(
        1,
        int(math.ceil(top_fraction * len(data))),
    )

    top_idx = np.argsort(
        -scores,
        kind="stable",
    )[:k]

    top_precision = float(
        y[top_idx].mean()
    )

    lift = (
        top_precision / base_rate
        if base_rate > 0
        else float("nan")
    )

    return {
        "customers_evaluated": int(len(data)),
        "repeat_customers": int(y.sum()),
        "base_rate": base_rate,
        "top_fraction": float(top_fraction),
        "top_customers": int(k),
        "top_fraction_precision": top_precision,
        "top_fraction_lift": float(lift),
    }


def campaign_incremental_metrics(
    df: pd.DataFrame,
    group_col: str = "group_assignment",
    outcome_col: str = "purchased_within_180d",
    cost_col: str = "campaign_cost",
    margin_col: str = "contribution_margin",
) -> dict:
    """Compare randomized treatment and control campaign groups."""

    required = [
        group_col,
        outcome_col,
        cost_col,
        margin_col,
    ]

    missing = [
        c for c in required
        if c not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing campaign columns: {missing}"
        )

    data = df[required].dropna(
        subset=[
            group_col,
            outcome_col,
            margin_col,
        ]
    )

    treatment = data[
        data[group_col].str.lower() == "treatment"
    ]

    control = data[
        data[group_col].str.lower() == "control"
    ]

    if treatment.empty or control.empty:
        raise ValueError(
            "Both treatment and control groups are required"
        )

    tr_rate = float(
        treatment[outcome_col].mean()
    )

    co_rate = float(
        control[outcome_col].mean()
    )

    tr_margin = float(
        treatment[margin_col].mean()
    )

    co_margin = float(
        control[margin_col].mean()
    )

    incremental_margin = tr_margin - co_margin

    mean_cost = float(
        treatment[cost_col].fillna(0).mean()
    )

    net_incremental = (
        incremental_margin - mean_cost
    )

    total_cost = float(
        treatment[cost_col].fillna(0).sum()
    )

    total_net = (
        net_incremental * len(treatment)
    )

    roi = (
        total_net / total_cost
        if total_cost > 0
        else float("nan")
    )

    return {
        "treatment_customers": int(len(treatment)),
        "control_customers": int(len(control)),
        "treatment_purchase_rate": tr_rate,
        "control_purchase_rate": co_rate,
        "incremental_purchase_rate": tr_rate - co_rate,
        "incremental_contribution_margin_per_customer": incremental_margin,
        "campaign_cost_per_treated_customer": mean_cost,
        "net_incremental_margin_per_treated_customer": net_incremental,
        "total_campaign_cost": total_cost,
        "estimated_net_incremental_margin": total_net,
        "estimated_roi": roi,
    }