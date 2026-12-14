#!/usr/bin/env python
"""Generate docs/API_REFERENCE.md from the code and the real data.

Every example response is fetched from the API itself (through Django's test client, against
the real warehouse and model files), and every parameter table is read from the query
serializers, so the document cannot drift from the code. Run with the virtual environment
active, from anywhere:   python scripts/generate_api_reference.py
Nothing is written if any request fails.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.test import Client  # noqa: E402
from rest_framework import serializers  # noqa: E402
from rest_framework.fields import empty  # noqa: E402

from clv.serializers import CLVListQuerySerializer  # noqa: E402
from customers.serializers import CustomerListQuerySerializer  # noqa: E402
from predictions.serializers import CompareQuerySerializer, PredictionQuerySerializer  # noqa: E402
from segmentation.serializers import KMeansListQuerySerializer, RFMListQuerySerializer  # noqa: E402

FENCE = "`" * 3
LIST_CUT = 12   # lists longer than this are cut to their first LIST_KEEP items in examples
LIST_KEEP = 3

SAME_DAY = "da122df9eeddfedc1dc1f5349a1a690c"   # 2 orders on 1 purchase day
OUTSIDE = "001ae44fa04911a9e9577356dce6c63c"    # in customer_rfm, not in the segmentation snapshot

ENDPOINTS = [
    {
        "group": "Customers", "title": "List customers", "path": "/api/customers/",
        "description": (
            "Paginated list of customers from the Olist warehouse table `marts.customer_rfm`. "
            "`order_count` counts orders, so several orders placed on one day count separately. "
            "The segmentation endpoints count purchase days instead, so the two numbers can differ."
        ),
        "query": CustomerListQuerySerializer,
        "examples": [("First two customers", "/api/customers/?limit=2")],
    },
    {
        "group": "Customers", "title": "Customer detail", "path": "/api/customers/{customer_unique_id}/",
        "description": (
            "Profile, RFM segment, K-Means segment, repeat-purchase scores and the 10 most recent "
            "orders for one customer. `rfm`, `kmeans` and `predictions` each come with a status: "
            "`available`, `not_in_snapshot` (the customer has no row in that snapshot, so the "
            "section is `null`) or `unavailable` (that section failed; the rest of the response is "
            "still valid). IDs are 32 lowercase hex characters; anything else returns 404, as does a "
            "customer that has orders but no row in `marts.customer_rfm`."
        ),
        "query": None,
        "examples": [
            ("A customer with two orders on one purchase day", f"/api/customers/{SAME_DAY}/"),
            ("A customer outside the segmentation snapshot", f"/api/customers/{OUTSIDE}/"),
        ],
    },
    {
        "group": "Segmentation", "title": "RFM segments per customer", "path": "/api/segmentation/rfm/",
        "description": (
            "RFM scores (1 to 5) and one of seven rule-based segments for each customer in the "
            "segmentation snapshot. Frequency is measured in purchase days. Customers without a "
            "delivered order are not in the snapshot. Sort with `ordering`: customer ID (default), `monetary`, "
            "`recency_days` or `purchase_days`; put a minus in front for descending (not for customer ID)."
        ),
        "query": RFMListQuerySerializer,
        "examples": [("Two Champions", "/api/segmentation/rfm/?segment=Champions&limit=2")],
    },
    {
        "group": "Segmentation", "title": "RFM segment summary", "path": "/api/segmentation/rfm/summary/",
        "description": "Customers, averages and share of customer value for each of the seven segments.",
        "query": None,
        "examples": [("Summary", "/api/segmentation/rfm/summary/")],
    },
    {
        "group": "Segmentation", "title": "K-Means clusters per customer", "path": "/api/segmentation/kmeans/",
        "description": (
            "K-Means cluster (four clusters) and its name for each customer in the snapshot. "
            "`has_imputed_inputs` is true when a missing review score or delivery time was filled "
            "with the median before the cluster was assigned. Clusters are descriptive groups, not ranks."
        ),
        "query": KMeansListQuerySerializer,
        "examples": [("First two customers", "/api/segmentation/kmeans/?limit=2")],
    },
    {
        "group": "Segmentation", "title": "K-Means cluster summary", "path": "/api/segmentation/kmeans/summary/",
        "description": (
            "Profile of each cluster, including its share of customer value and the share of customers "
            "with two or more purchase days (`pct_repeat`)."
        ),
        "query": None,
        "examples": [("Summary", "/api/segmentation/kmeans/summary/")],
    },
    {
        "group": "Predictions", "title": "Repeat-purchase scores (reference model)",
        "path": "/api/predictions/repeat-purchase/",
        "description": (
            "Logistic Regression scores for the chance of buying again within 180 days of the "
            "snapshot date. Defaults to the latest snapshot. Scores rank customers; they are not "
            "calibrated probabilities. Check `metadata.snapshot_in_training_data`: scores for "
            "snapshots the model was fitted on are in-sample."
        ),
        "query": PredictionQuerySerializer,
        "examples": [("Highest-scoring customers", "/api/predictions/repeat-purchase/?limit=2")],
    },
    {
        "group": "Predictions", "title": "Repeat-purchase scores (challenger model)",
        "path": "/api/predictions/challenger/",
        "description": "Same shape and parameters as the reference endpoint, scored by LightGBM (the challenger).",
        "query": PredictionQuerySerializer,
        "examples": [("Highest-scoring customers", "/api/predictions/challenger/?limit=2")],
    },
    {
        "group": "Predictions", "title": "Compare both models", "path": "/api/predictions/compare/",
        "description": (
            "Both models' scores and percentiles side by side. `metadata.rank_correlation_spearman` "
            "shows how similarly the two models order customers."
        ),
        "query": CompareQuerySerializer,
        "examples": [("Highest logistic scores", "/api/predictions/compare/?limit=2")],
    },
    {
        "group": "Predictions", "title": "Recorded model performance", "path": "/api/predictions/models/",
        "description": (
            "Evaluation results recorded in the project's results file, with their provenance. "
            "Nothing is recomputed. Read the caveats: the figures describe the models as fitted "
            "before the final refit, so the served models have no held-out evaluation."
        ),
        "query": None,
        "examples": [("Performance", "/api/predictions/models/")],
    },
    {
        "group": "Predictions", "title": "Input schema for scoring new rows", "path": "/api/predictions/input-schema/",
        "description": (
            "What `POST /api/predictions/score/` needs. Lists the engineered features each model uses, whether each is "
            "required, the range observed in the reference snapshot, the request format and limits, and an example row "
            "built from the median values. Scoring takes JSON `{\"model\": \"both\", \"rows\": [{\"id\": \"...\", "
            "\"features\": {...}}]}` and returns a score and a percentile per model for each row. Every row is "
            "validated first and nothing is scored if any row is invalid. Nothing is stored. Scores are rankings, not "
            "probabilities."
        ),
        "query": None,
        "examples": [("Input schema", "/api/predictions/input-schema/")],
    },
    {
        "group": "Customer lifetime value", "title": "CLV scores", "path": "/api/clv/",
        "description": (
            "Customer lifetime value from the separate Online Retail II dataset (UK retailer, "
            "different customers from Olist). Revenue, not profit. `clv_12m` is an extrapolation "
            "beyond the validated 180 days. `spend_basis` says whether the expected order value "
            "comes from the customer's own repeat purchases or is estimated from the first purchase."
        ),
        "query": CLVListQuerySerializer,
        "examples": [("Highest CLV customers", "/api/clv/?limit=2")],
    },
    {
        "group": "Customer lifetime value", "title": "CLV summary", "path": "/api/clv/summary/",
        "description": "Totals and distribution by tier, plus the recorded holdout evaluation and its caveats.",
        "query": None,
        "examples": [("Summary", "/api/clv/summary/")],
    },
    {
        "group": "Analytics", "title": "Dashboard overview", "path": "/api/analytics/overview/",
        "description": (
            "Headline numbers in independent panels, each with its own `status`. A panel that fails "
            "shows `unavailable` and the rest of the response is still valid, so check each panel's "
            "status. The `clv` panel is a separate dataset and is never mixed with Olist figures."
        ),
        "query": None,
        "examples": [("Overview", "/api/analytics/overview/")],
    },
    {
        "group": "Analytics", "title": "Customer insights", "path": "/api/analytics/customer-insights/",
        "description": (
            "Descriptive findings, each with a generated `statement`, the supporting `data`, how it "
            "was `measure`d and a `caveat`. They describe associations in historical data, not causes."
        ),
        "query": None,
        "examples": [("Insights", "/api/analytics/customer-insights/")],
    },
    {
        "group": "Analytics", "title": "Data sources", "path": "/api/analytics/data-sources/",
        "description": (
            "The data and models the API is built on: dataset names and periods, plain-language descriptions "
            "of the tables with their row counts, model training facts and live consistency checks "
            "(`pass`, `info` or `fail`). Each panel has its own `status`. `freshness` reports when the pipeline recorded its last data refresh and whether the current data still matches that record: "
            "until one is recorded it says `recorded: false`. Snapshot dates describe the data, not when it was loaded."
        ),
        "query": None,
        "examples": [("Data sources", "/api/analytics/data-sources/")],
    },
    {
        "group": "Analytics", "title": "Retention summary", "path": "/api/analytics/retention-summary/",
        "description": (
            "One row per RFM segment with the number of customers, how many of them have repeat-purchase scores "
            "(`coverage_pct`) and the median and mean score and mean percentile for both models. The segments "
            "treated as needing attention (`needs_attention`) are chosen by a project rule, not by a model. The "
            "segments and the scores come from different snapshot dates, so read the `notes` before using the "
            "table: it shows how earlier scores line up with later segments, not the risk profile of a segment today."
        ),
        "query": None,
        "examples": [("Retention summary", "/api/analytics/retention-summary/")],
    },
    {
        "group": "Analytics", "title": "CSV exports", "path": "/api/analytics/exports/",
        "description": (
            "Lists the CSV downloads. Each one is at `/api/analytics/exports/{key}.csv` and contains the same data "
            "as the matching list endpoint, without pagination, with the same filters and sort orders (the filters of "
            "each download are listed here). A download returns `text/csv` with a header row, and an empty cell means "
            "the value is missing. A file above `max_rows` is refused with the error code `export_too_large`; narrow "
            "it with the filters. Downloads have a stricter rate limit than other endpoints. Each download has `notes` "
            "that carry the same caveats as the page it matches."
        ),
        "query": None,
        "examples": [("List of exports", "/api/analytics/exports/")],
    },
    {
        "group": "Analytics", "title": "Cohort retention", "path": "/api/analytics/cohorts/",
        "description": (
            "Customers grouped by the month of their first delivered order, followed month by month: how many "
            "bought in each later month (`active_*`) and how many bought again by then (`returned_by_*`, "
            "cumulative). Only complete months are used, and a month that cannot be observed yet is absent, not "
            "zero. Cohorts from months with few orders have `complete_cohort` set to false. `overall` pools the "
            "complete cohorts. Most customers buy once, so percentages are small."
        ),
        "query": None,
        "examples": [("Cohort retention", "/api/analytics/cohorts/")],
    },
]

ERROR_CODES = [
    ("validation_error", 400, "A query parameter is invalid. `errors` lists the problem per parameter."),
    ("unknown_snapshot", 400, "The requested snapshot does not exist. `available_snapshots` lists the valid dates."),
    ("not_found", 404, "The customer or endpoint does not exist."),
    ("method_not_allowed", 405, "This endpoint does not support that method."),
    ("invalid_rows", 400, "Some rows sent for scoring are invalid. `errors.rows` lists the problems per row; nothing was scored."),
    ("too_many_rows", 400, "More rows were sent for scoring than the limit allows."),
    ("payload_too_large", 413, "The request body is larger than the limit."),
    ("export_too_large", 400, "A CSV download would exceed the row limit. Narrow it with the filters."),
    ("throttled", 429, "Too many requests. The `Retry-After` header says how many seconds to wait."),
    ("service_unavailable", 503, "A data source or model file is temporarily unavailable. Retry later."),
    ("server_error", 500, "Unexpected error. Details are logged on the server only."),
]


def shorten(value):
    """Cut very long lists in examples (for example 25 monthly rows) to their first items."""
    if isinstance(value, list):
        items = value if len(value) <= LIST_CUT else value[:LIST_KEEP]
        return [shorten(v) for v in items]
    if isinstance(value, dict):
        return {k: shorten(v) for k, v in value.items()}
    return value


def describe_type(field) -> str:
    if isinstance(field, serializers.ChoiceField):
        return "one of " + ", ".join(f"`{choice}`" for choice in field.choices)
    if isinstance(field, serializers.IntegerField):
        bounds = []
        if field.min_value is not None:
            bounds.append(f"min {field.min_value}")
        if field.max_value is not None:
            bounds.append(f"max {field.max_value}")
        return "integer" + (f" ({', '.join(bounds)})" if bounds else "")
    if isinstance(field, serializers.DateField):
        return "date, YYYY-MM-DD"
    if isinstance(field, serializers.RegexField):
        pattern = next((v.regex.pattern for v in field.validators if hasattr(v, "regex")), "")
        return f"string matching `{pattern}`"
    return type(field).__name__


def parameter_table(serializer_class) -> list[str]:
    lines = ["| Parameter | Type | Required | Default |", "|---|---|---|---|"]
    for name, field in serializer_class().fields.items():
        default = "" if field.default is empty else f"`{field.default}`"
        lines.append(f"| `{name}` | {describe_type(field)} | {'yes' if field.required else 'no'} | {default} |")
    return lines


def main() -> None:
    client = Client(SERVER_NAME="localhost")

    def fetch(url: str):
        response = client.get(url)
        if response.status_code != 200:
            raise SystemExit(f"{url} returned HTTP {response.status_code}; nothing was written")
        return response.json()

    rate = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["anon"]
    out: list[str] = []
    w = out.append

    w("# Customer Value Intelligence API reference")
    w("")
    w(f"Generated on {datetime.now(timezone.utc):%Y-%m-%d} by `scripts/generate_api_reference.py` from the "
      "running code and the real data. Regenerate it after changing an endpoint.")
    w("")
    w("## Endpoints")
    w("")
    w("| Method | Path | Purpose |")
    w("|---|---|---|")
    for e in ENDPOINTS:
        w(f"| GET | `{e['path']}` | {e['title']} |")
    w("")
    w("## Conventions")
    w("")
    w("- **Access.** Every endpoint is a `GET` request, except scoring (`POST /api/predictions/score/`), and returns JSON (apart from the CSV downloads listed under exports) and needs no authentication. "
      f"Requests are rate limited to **{rate}** per client address; above that the API returns 429.")
    w("- **Browsers (CORS).** Browsers can call the API only from the origins listed in the server's "
      "`CORS_ALLOWED_ORIGINS` setting. In local development, localhost and `*.lovable.app` are also allowed.")
    w("- **Pagination.** List endpoints take `limit` and `offset` and return `count` (the total number "
      "of matches), `limit`, `offset`, `metadata` where there is one, and `results`. Sorting always "
      "breaks ties by customer id, so pages are stable.")
    w("- **Two datasets.** Olist (a Brazilian marketplace, 2016-2018) powers customers, segmentation, "
      "predictions and analytics; amounts are in BRL. Online Retail II (a UK retailer, 2009-2011) powers "
      "CLV; the currency is not recorded in the model card and is taken to be GBP from the dataset "
      "documentation. Their customer ids cannot be linked, so CLV is never joined to Olist customers.")
    w("- **Values.** Dates are `YYYY-MM-DD`. Order timestamps are `YYYY-MM-DDTHH:MM:SS` exactly as stored, "
      "with no time zone. Money is a JSON number. Missing values are `null`.")
    w("- **Revenue** in the analytics endpoints is the payment total of delivered orders.")
    w("- **Frequency.** `order_count` counts orders. `purchase_days` counts distinct purchase days. RFM "
      "and K-Means use purchase days.")
    w("- **Snapshots.** RFM and K-Means come from a single snapshot (see `metadata.snapshot_date`). "
      "Customers without a delivered order are not in it.")
    w("- **Scores are not probabilities.** Repeat-purchase scores rank customers. Show the `percentile` "
      "and the `note` text, and do not present a score as a guarantee or a percentage chance.")
    w("- **Statuses.** Sections that can be missing or can fail carry a status: `available`, "
      "`not_in_snapshot` or `unavailable`. Treat `unavailable` as an error and `not_in_snapshot` as "
      "an ordinary gap.")
    w("")
    w("## Errors")
    w("")
    w("Every error under `/api/` has this shape:")
    w("")
    w(FENCE + "json")
    w(json.dumps({"detail": "Customer not found.", "code": "not_found"}, indent=2))
    w(FENCE)
    w("")
    w("Branch on `code`, show `detail`. Validation errors add an `errors` object keyed by parameter name.")
    w("")
    w("| `code` | HTTP | Meaning |")
    w("|---|---|---|")
    for code, status, meaning in ERROR_CODES:
        w(f"| `{code}` | {status} | {meaning} |")
    w("")
    w("Lists with more than 12 items are cut to their first 3 in the examples below. The API itself "
      "returns them in full.")
    current_group = None
    for e in ENDPOINTS:
        if e["group"] != current_group:
            current_group = e["group"]
            w("")
            w(f"## {current_group}")
        w("")
        w(f"### GET {e['path']}")
        w("")
        w(e["description"])
        w("")
        if e["query"]:
            w("**Query parameters**")
            w("")
            out.extend(parameter_table(e["query"]))
        else:
            w("**Query parameters:** none.")
        for caption, url in e["examples"]:
            w("")
            w(f"**Example:** {caption}, `GET {url}`")
            w("")
            w(FENCE + "json")
            w(json.dumps(shorten(fetch(url)), indent=2, ensure_ascii=False))
            w(FENCE)

    target = REPO_ROOT / "docs" / "API_REFERENCE.md"
    target.parent.mkdir(exist_ok=True)
    target.write_text("\n".join(out) + "\n", encoding="utf-8")
    examples = sum(len(e["examples"]) for e in ENDPOINTS)
    print(f"wrote {target.relative_to(REPO_ROOT)}: {len(ENDPOINTS)} endpoints, {examples} live examples")


main()
