"""Customer Lifetime Value modelling from Online Retail II transactions.

Extracted from clv_refactored.ipynb. Implements the notebook's transaction
cleaning, cancellation netting, purchase-day aggregation, BG/NBD purchase
forecast, first-purchase spend rule, discounted CLV and tier assignment.

No model is trained at import time. Call fit_final_clv() explicitly.
"""
from __future__ import annotations

import json
import re
import platform
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import lifetimes
from lifetimes import BetaGeoFitter
from lifetimes.utils import (
    calibration_and_holdout_data,
    summary_data_from_transaction_data,
)

PRODUCT_CODE = r"^\d{5}"
HOLDOUT_DAYS = 180
BGNBD_PENALIZER = 0.001
ANNUAL_DISCOUNT_RATE = 0.10
TIER_CUTS = [0, 0.5, 0.9, 1.0]
TIER_LABELS = ["Bottom 50%", "Next 40%", "Top 10%"]
TIER_ORDER = ["Top 10%", "Next 40%", "Bottom 50%"]

RENAME = {
    "Invoice": "invoice",
    "StockCode": "stockcode",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoicedate",
    "Price": "price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def load_raw(path: str | Path) -> pd.DataFrame:
    """Load and stack all workbook sheets, preserving invoice and stock codes."""
    sheets = pd.read_excel(
        path,
        sheet_name=None,
        dtype={"Invoice": str, "StockCode": str},
    )
    return pd.concat(
        [frame.rename(columns=RENAME).assign(sheet=name)
         for name, frame in sheets.items()],
        ignore_index=True,
    )


def find_sheet_overlap(raw: pd.DataFrame) -> tuple[str, set]:
    """Return later sheet and invoices shared across all workbook sheets."""
    sheet_ranges = raw.groupby("sheet")["invoicedate"].agg(["size", "min", "max"])
    if len(sheet_ranges) < 2:
        return str(sheet_ranges.index[0]), set()
    later_sheet = sheet_ranges["min"].idxmax()
    shared_invoices = set.intersection(
        *raw.groupby("sheet")["invoice"].agg(set).tolist()
    )
    return later_sheet, shared_invoices


def clean_transactions(
    raw: pd.DataFrame,
    later_sheet: str,
    shared_invoices: set,
    product_code: str = PRODUCT_CODE,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Return gross purchases, known-customer product cancellations and funnel."""
    d = raw[
        ~((raw["sheet"] == later_sheet) & raw["invoice"].isin(shared_invoices))
    ].copy()
    funnel: dict[str, int] = {"rows after overlap removal": len(d)}

    is_cancellation = d["invoice"].str.startswith("C")
    cancellations = d[
        is_cancellation
        & d["customer_id"].notna()
        & d["stockcode"].str.match(product_code, na=False)
    ].copy()
    cancellations["customer_id"] = cancellations["customer_id"].astype(int)

    def keep_step(label: str, frame: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
        funnel[f"removed: {label}"] = int((~mask).sum())
        return frame[mask]

    d = keep_step("missing customer_id", d, d["customer_id"].notna())
    d = keep_step("cancellation rows", d, ~d["invoice"].str.startswith("C"))
    d = keep_step(
        "quantity or price <= 0",
        d,
        (d["quantity"] > 0) & (d["price"] > 0),
    )
    d = keep_step(
        "non-product stock codes",
        d,
        d["stockcode"].str.match(product_code, na=False),
    ).copy()

    d["customer_id"] = d["customer_id"].astype(int)
    d["line_value"] = d["quantity"] * d["price"]
    d["day"] = pd.to_datetime(d["invoicedate"]).dt.normalize()
    funnel["rows kept"] = len(d)
    return d, cancellations, pd.Series(funnel, name="rows")


def net_cancellations(
    purchases: pd.DataFrame,
    cancellations: pd.DataFrame,
) -> tuple[pd.DataFrame, float]:
    """Net cancellation quantities against the customer's latest matching purchases."""
    pur = purchases.reset_index(drop=True).copy()
    qleft = pur["quantity"].to_numpy(dtype=float).copy()
    dates = pur["invoicedate"].to_numpy()
    groups = pur.groupby(["customer_id", "stockcode"]).indices
    unmatched = 0.0

    canc = cancellations.assign(qty=cancellations["quantity"].abs()).sort_values(
        "invoicedate"
    )
    for row in canc.itertuples():
        need = float(row.qty)
        when = np.datetime64(row.invoicedate)
        positions = groups.get((row.customer_id, row.stockcode))
        if positions is not None:
            candidates = sorted(
                (
                    pos for pos in positions
                    if dates[pos] <= when and qleft[pos] > 0
                ),
                key=lambda pos: dates[pos],
                reverse=True,
            )
            for pos in candidates:
                taken = min(need, qleft[pos])
                qleft[pos] -= taken
                need -= taken
                if need <= 0:
                    break
        unmatched += max(need, 0.0)

    pur["qty_left"] = qleft
    pur["net_value"] = pur["qty_left"] * pur["price"]
    return pur, unmatched


def build_customer_days(purchases: pd.DataFrame) -> pd.DataFrame:
    """Aggregate invoices into one row per customer per purchase calendar day."""
    if "qty_left" in purchases.columns:
        data = purchases[purchases["qty_left"] > 0].copy()
    else:
        data = purchases.copy()
    value_col = "net_value" if "net_value" in data.columns else "line_value"
    return data.groupby(
        ["customer_id", "day"], as_index=False
    ).agg(
        value=(value_col, "sum"),
        n_invoices=("invoice", "nunique"),
    )


def prepare_transactions(
    raw: pd.DataFrame,
    later_sheet: str | None = None,
    shared_invoices: set | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run the notebook's full cleaning and purchase-day preparation pipeline."""
    if later_sheet is None or shared_invoices is None:
        detected_later, detected_shared = find_sheet_overlap(raw)
        later_sheet = detected_later if later_sheet is None else later_sheet
        shared_invoices = detected_shared if shared_invoices is None else shared_invoices

    gross, cancellations, funnel = clean_transactions(
        raw, later_sheet, shared_invoices
    )
    net, unmatched_units = net_cancellations(gross, cancellations)
    transactions = build_customer_days(net)

    if transactions.empty:
        raise ValueError("No customer purchase-day transactions remain after cleaning")
    if not (transactions["value"] > 0).all():
        raise ValueError("Non-positive purchase-day value found")
    if transactions.duplicated(["customer_id", "day"]).any():
        raise ValueError("More than one row per customer per purchase day")

    metadata = {
        "later_sheet": later_sheet,
        "shared_invoice_count": len(shared_invoices),
        "funnel": funnel.to_dict(),
        "unmatched_cancellation_units": float(unmatched_units),
        "gross_revenue": float(net["line_value"].sum()),
        "net_revenue": float(net["net_value"].sum()),
    }
    return transactions, metadata


def make_calibration(
    transactions: pd.DataFrame,
    holdout_days: int = HOLDOUT_DAYS,
) -> tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp]:
    """Build the calibration/holdout customer table used by the notebook."""
    end = transactions["day"].max()
    calibration_end = end - pd.Timedelta(days=holdout_days)
    cal = calibration_and_holdout_data(
        transactions,
        "customer_id",
        "day",
        calibration_period_end=calibration_end,
        observation_period_end=end,
        monetary_value_col="value",
        freq="D",
    )
    cal = cal[cal["T_cal"] > 0].copy()
    cal["first_value"] = (
        transactions[transactions["day"] <= calibration_end]
        .sort_values("day")
        .groupby("customer_id")["value"]
        .first()
        .reindex(cal.index)
    )
    cal["actual_rev"] = (
        transactions[transactions["day"] > calibration_end]
        .groupby("customer_id")["value"]
        .sum()
        .reindex(cal.index)
        .fillna(0.0)
    )
    return cal, calibration_end, end


def fit_bgnbd(
    frequency: pd.Series,
    recency: pd.Series,
    age: pd.Series,
    penalizer: float = BGNBD_PENALIZER,
) -> BetaGeoFitter:
    """Fit the notebook's BG/NBD purchase-frequency model."""
    return BetaGeoFitter(penalizer_coef=penalizer).fit(frequency, recency, age)


def expected_purchases(
    model: BetaGeoFitter,
    frequency: pd.Series,
    recency: pd.Series,
    age: pd.Series,
    days: int,
) -> pd.Series:
    """Expected purchases during the next `days` for each customer."""
    values = model.conditional_expected_number_of_purchases_up_to_time(
        days, frequency, recency, age
    )
    return pd.Series(np.asarray(values), index=frequency.index)


def fit_spend_rule(
    frequency: pd.Series,
    average_value: pd.Series,
    first_value: pd.Series,
) -> dict[str, float | int]:
    """Fit the notebook's log-linear first-order spend fallback rule."""
    repeaters = frequency > 0
    x = np.log(first_value[repeaters])
    y = np.log(average_value[repeaters])
    slope, intercept = np.polyfit(x, y, 1)
    smear = float(np.mean(np.exp(y - (intercept + slope * x))))
    return {
        "a": float(intercept),
        "b": float(slope),
        "smear": smear,
        "r2": float(np.corrcoef(x, y)[0, 1] ** 2),
        "n_fit": int(repeaters.sum()),
    }


def apply_spend_rule(
    rule: dict[str, float | int],
    frequency: pd.Series,
    average_value: pd.Series,
    first_value: pd.Series,
) -> pd.Series:
    """Use own average spend for repeaters and first-value estimate otherwise."""
    fallback = rule["smear"] * np.exp(
        rule["a"] + rule["b"] * np.log(first_value)
    )
    return average_value.where(frequency > 0, fallback)


def discounted_purchases(
    model: BetaGeoFitter,
    summary: pd.DataFrame,
    months: int,
    annual_rate: float = ANNUAL_DISCOUNT_RATE,
) -> pd.Series:
    """Discount expected purchases month by month, matching the notebook."""
    total = np.zeros(len(summary))
    previous = np.zeros(len(summary))
    for month in range(1, months + 1):
        cumulative = np.asarray(
            model.conditional_expected_number_of_purchases_up_to_time(
                30 * month,
                summary["frequency"],
                summary["recency"],
                summary["T"],
            )
        )
        total += (cumulative - previous) / (
            1 + annual_rate
        ) ** ((month - 0.5) / 12)
        previous = cumulative
    return pd.Series(total, index=summary.index)


def assign_tier(
    clv: pd.Series,
    cuts: list[float] = TIER_CUTS,
    labels: list[str] = TIER_LABELS,
) -> pd.Series:
    """Assign Bottom 50%, Next 40% and Top 10% using CLV percentile rank."""
    return pd.cut(
        clv.rank(pct=True, method="first"),
        cuts,
        labels=labels,
    )


def fit_final_clv(
    transactions: pd.DataFrame,
    penalizer: float = BGNBD_PENALIZER,
    annual_rate: float = ANNUAL_DISCOUNT_RATE,
) -> tuple[pd.DataFrame, BetaGeoFitter, dict[str, float | int], pd.Timestamp]:
    """Fit BG/NBD and spend rule on all supplied history; return customer CLV scores."""
    end = transactions["day"].max()
    summary = summary_data_from_transaction_data(
        transactions,
        "customer_id",
        "day",
        monetary_value_col="value",
        observation_period_end=end,
        freq="D",
    )
    summary["first_value"] = (
        transactions.sort_values("day")
        .groupby("customer_id")["value"]
        .first()
        .reindex(summary.index)
    )
    summary = summary[
        (summary["T"] > 0) & (summary["first_value"] > 0)
    ].copy()

    model = fit_bgnbd(
        summary["frequency"], summary["recency"], summary["T"], penalizer
    )
    spend_rule = fit_spend_rule(
        summary["frequency"],
        summary["monetary_value"],
        summary["first_value"],
    )
    summary["spend"] = apply_spend_rule(
        spend_rule,
        summary["frequency"],
        summary["monetary_value"],
        summary["first_value"],
    )
    summary["p_alive"] = np.asarray(
        model.conditional_probability_alive(
            summary["frequency"], summary["recency"], summary["T"]
        )
    )
    summary["days_since_last"] = summary["T"] - summary["recency"]
    summary["clv_6m"] = (
        discounted_purchases(model, summary, 6, annual_rate) * summary["spend"]
    )
    summary["clv_12m"] = (
        discounted_purchases(model, summary, 12, annual_rate) * summary["spend"]
    )
    summary["tier"] = assign_tier(summary["clv_12m"])
    summary["hist_revenue"] = (
        transactions.groupby("customer_id")["value"].sum().reindex(summary.index)
    )

    if not summary[["spend", "p_alive", "clv_6m", "clv_12m"]].notna().all().all():
        raise ValueError("CLV output contains missing values")
    if (summary["spend"] <= 0).any() or (summary["clv_12m"] < 0).any():
        raise ValueError("CLV output contains invalid spend or CLV values")
    return summary, model, spend_rule, end


def score_customer_days(
    model: BetaGeoFitter,
    spend_rule: dict[str, float | int],
    summary: pd.DataFrame,
    annual_rate: float = ANNUAL_DISCOUNT_RATE,
) -> pd.DataFrame:
    """Recalculate CLV fields for a compatible BG/NBD summary table."""
    result = summary.copy()
    result["spend"] = apply_spend_rule(
        spend_rule,
        result["frequency"],
        result["monetary_value"],
        result["first_value"],
    )
    result["p_alive"] = np.asarray(
        model.conditional_probability_alive(
            result["frequency"], result["recency"], result["T"]
        )
    )
    result["days_since_last"] = result["T"] - result["recency"]
    result["clv_6m"] = discounted_purchases(model, result, 6, annual_rate) * result["spend"]
    result["clv_12m"] = discounted_purchases(model, result, 12, annual_rate) * result["spend"]
    result["tier"] = assign_tier(result["clv_12m"])
    return result


def save_clv_artifacts(
    model: BetaGeoFitter,
    spend_rule: dict[str, float | int],
    scores: pd.DataFrame,
    data_end: pd.Timestamp,
    model_dir: str | Path = "models",
    output_dir: str | Path = "outputs",
    penalizer: float = BGNBD_PENALIZER,
    annual_rate: float = ANNUAL_DISCOUNT_RATE,
) -> dict[str, Path]:
    """Save fitted model, model card and customer scores for backend loading."""
    model_dir, output_dir = Path(model_dir), Path(output_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    model_path = model_dir / "bgnbd.pkl"
    card_path = model_dir / "clv_card.json"
    scores_path = output_dir / "clv_scores.csv"

    try:
        model.save_model(
            str(model_path),
            save_data=False,
            save_generate_data_method=False,
        )
    except Exception:
        joblib.dump(model, model_path)

    card = {
        "model": "BG/NBD expected purchases x spend rule; revenue CLV, not profit",
        "data_end": str(pd.Timestamp(data_end).date()),
        "customers_scored": int(len(scores)),
        "bgnbd_params": {key: float(value) for key, value in model.params_.items()},
        "bgnbd_penalizer": float(penalizer),
        "spend_rule": spend_rule,
        "discount_annual_rate": float(annual_rate),
        "horizons_days": {"validated": HOLDOUT_DAYS, "extrapolated": 360},
        "tiers": {"cuts": TIER_CUTS, "labels": TIER_LABELS},
        "versions": {
            "python": platform.python_version(),
            "lifetimes": lifetimes.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
    }
    card_path.write_text(json.dumps(card, indent=2), encoding="utf-8")
    scores.reset_index().to_csv(scores_path, index=False)
    return {"model": model_path, "card": card_path, "scores": scores_path}


def load_clv_artifacts(
    card_path: str | Path = "models/clv_card.json",
) -> tuple[BetaGeoFitter, dict[str, Any]]:
    """Reconstruct the fitted BG/NBD model from the saved parameter card."""
    card = json.loads(Path(card_path).read_text(encoding="utf-8"))
    model = BetaGeoFitter(penalizer_coef=card["bgnbd_penalizer"])
    model.params_ = pd.Series(card["bgnbd_params"], dtype=float)
    return model, card
