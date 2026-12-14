# Customer Value Intelligence API reference

Generated on 2026-12-14 by `scripts/generate_api_reference.py` from the running code and the real data. Regenerate it after changing an endpoint.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/customers/` | List customers |
| GET | `/api/customers/{customer_unique_id}/` | Customer detail |
| GET | `/api/segmentation/rfm/` | RFM segments per customer |
| GET | `/api/segmentation/rfm/summary/` | RFM segment summary |
| GET | `/api/segmentation/kmeans/` | K-Means clusters per customer |
| GET | `/api/segmentation/kmeans/summary/` | K-Means cluster summary |
| GET | `/api/predictions/repeat-purchase/` | Repeat-purchase scores (reference model) |
| GET | `/api/predictions/challenger/` | Repeat-purchase scores (challenger model) |
| GET | `/api/predictions/compare/` | Compare both models |
| GET | `/api/predictions/models/` | Recorded model performance |
| GET | `/api/clv/` | CLV scores |
| GET | `/api/clv/summary/` | CLV summary |
| GET | `/api/analytics/overview/` | Dashboard overview |
| GET | `/api/analytics/customer-insights/` | Customer insights |
| GET | `/api/analytics/data-sources/` | Data sources |
| GET | `/api/analytics/retention-summary/` | Retention summary |
| GET | `/api/analytics/exports/` | CSV exports |

## Conventions

- **Access.** Every endpoint is `GET`, returns JSON (apart from the CSV downloads listed under exports) and needs no authentication. Requests are rate limited to **120/min** per client address; above that the API returns 429.
- **Browsers (CORS).** Browsers can call the API only from the origins listed in the server's `CORS_ALLOWED_ORIGINS` setting. In local development, localhost and `*.lovable.app` are also allowed.
- **Pagination.** List endpoints take `limit` and `offset` and return `count` (the total number of matches), `limit`, `offset`, `metadata` where there is one, and `results`. Sorting always breaks ties by customer id, so pages are stable.
- **Two datasets.** Olist (a Brazilian marketplace, 2016-2018) powers customers, segmentation, predictions and analytics; amounts are in BRL. Online Retail II (a UK retailer, 2009-2011) powers CLV; the currency is not recorded in the model card and is taken to be GBP from the dataset documentation. Their customer ids cannot be linked, so CLV is never joined to Olist customers.
- **Values.** Dates are `YYYY-MM-DD`. Order timestamps are `YYYY-MM-DDTHH:MM:SS` exactly as stored, with no time zone. Money is a JSON number. Missing values are `null`.
- **Revenue** in the analytics endpoints is the payment total of delivered orders.
- **Frequency.** `order_count` counts orders. `purchase_days` counts distinct purchase days. RFM and K-Means use purchase days.
- **Snapshots.** RFM and K-Means come from a single snapshot (see `metadata.snapshot_date`). Customers without a delivered order are not in it.
- **Scores are not probabilities.** Repeat-purchase scores rank customers. Show the `percentile` and the `note` text, and do not present a score as a guarantee or a percentage chance.
- **Statuses.** Sections that can be missing or can fail carry a status: `available`, `not_in_snapshot` or `unavailable`. Treat `unavailable` as an error and `not_in_snapshot` as an ordinary gap.

## Errors

Every error under `/api/` has this shape:

```json
{
  "detail": "Customer not found.",
  "code": "not_found"
}
```

Branch on `code`, show `detail`. Validation errors add an `errors` object keyed by parameter name.

| `code` | HTTP | Meaning |
|---|---|---|
| `validation_error` | 400 | A query parameter is invalid. `errors` lists the problem per parameter. |
| `unknown_snapshot` | 400 | The requested snapshot does not exist. `available_snapshots` lists the valid dates. |
| `not_found` | 404 | The customer or endpoint does not exist. |
| `method_not_allowed` | 405 | Only GET is supported. |
| `export_too_large` | 400 | A CSV download would exceed the row limit. Narrow it with the filters. |
| `throttled` | 429 | Too many requests. The `Retry-After` header says how many seconds to wait. |
| `service_unavailable` | 503 | A data source or model file is temporarily unavailable. Retry later. |
| `server_error` | 500 | Unexpected error. Details are logged on the server only. |

Lists with more than 12 items are cut to their first 3 in the examples below. The API itself returns them in full.

## Customers

### GET /api/customers/

Paginated list of customers from the Olist warehouse table `marts.customer_rfm`. `order_count` counts orders, so several orders placed on one day count separately. The segmentation endpoints count purchase days instead, so the two numbers can differ.

**Query parameters**

| Parameter | Type | Required | Default |
|---|---|---|---|
| `limit` | integer (min 1, max 200) | no | `50` |
| `offset` | integer (min 0) | no | `0` |
| `min_orders` | integer (min 1) | no |  |
| `max_recency_days` | integer (min 0) | no |  |
| `ordering` | one of `customer_unique_id`, `monetary`, `order_count`, `recency_days`, `-customer_unique_id`, `-monetary`, `-order_count`, `-recency_days` | no | `customer_unique_id` |

**Example:** First two customers, `GET /api/customers/?limit=2`

```json
{
  "count": 94990,
  "limit": 2,
  "offset": 0,
  "results": [
    {
      "customer_unique_id": "0000366f3b9a7992bf8c76cfdf3221e2",
      "first_order_date": "2018-05-10",
      "last_order_date": "2018-05-10",
      "order_count": 1,
      "monetary": 141.9,
      "avg_order_value": 141.9,
      "avg_review_score": 5.0,
      "late_delivery_rate": 0.0,
      "recency_days": 161
    },
    {
      "customer_unique_id": "0000b849f77a49e4a4ce2b2a4ca5be3f",
      "first_order_date": "2018-05-07",
      "last_order_date": "2018-05-07",
      "order_count": 1,
      "monetary": 27.19,
      "avg_order_value": 27.19,
      "avg_review_score": 4.0,
      "late_delivery_rate": 0.0,
      "recency_days": 164
    }
  ]
}
```

### GET /api/customers/{customer_unique_id}/

Profile, RFM segment, K-Means segment, repeat-purchase scores and the 10 most recent orders for one customer. `rfm`, `kmeans` and `predictions` each come with a status: `available`, `not_in_snapshot` (the customer has no row in that snapshot, so the section is `null`) or `unavailable` (that section failed; the rest of the response is still valid). IDs are 32 lowercase hex characters; anything else returns 404, as does a customer that has orders but no row in `marts.customer_rfm`.

**Query parameters:** none.

**Example:** A customer with two orders on one purchase day, `GET /api/customers/da122df9eeddfedc1dc1f5349a1a690c/`

```json
{
  "customer_unique_id": "da122df9eeddfedc1dc1f5349a1a690c",
  "profile": {
    "customer_unique_id": "da122df9eeddfedc1dc1f5349a1a690c",
    "first_order_date": "2017-04-01",
    "last_order_date": "2017-04-01",
    "order_count": 2,
    "monetary": 7571.63,
    "avg_order_value": 3785.82,
    "avg_review_score": 5.0,
    "late_delivery_rate": 0.0,
    "recency_days": 565
  },
  "segmentation_inputs": {
    "snapshot_date": "2018-09-01",
    "recency_days": 518,
    "purchase_days": 1,
    "n_orders": 2,
    "monetary": 7571.63,
    "avg_review_score": 5.0,
    "avg_delivery_days": 15.87,
    "avg_freight": 91.82
  },
  "rfm": {
    "customer_unique_id": "da122df9eeddfedc1dc1f5349a1a690c",
    "recency_days": 518,
    "purchase_days": 1,
    "monetary": 7571.63,
    "r_score": 1,
    "f_score": 1,
    "m_score": 5,
    "segment": "Lapsed high-value"
  },
  "rfm_status": "available",
  "kmeans": {
    "customer_unique_id": "da122df9eeddfedc1dc1f5349a1a690c",
    "cluster": 3,
    "segment": "High-spend, high-freight",
    "recency_days": 518,
    "purchase_days": 1,
    "monetary": 7571.63,
    "avg_review_score": 5.0,
    "avg_delivery_days": 15.87,
    "avg_freight": 91.82,
    "has_imputed_inputs": false
  },
  "kmeans_status": "available",
  "predictions": {
    "snapshot_date": "2018-03-01",
    "logistic_score": 0.015153,
    "logistic_percentile": 81.16,
    "lightgbm_score": 0.012431,
    "lightgbm_percentile": 55.86,
    "snapshot_in_training_data": true,
    "note": "Scores are as of snapshot_date, not a current forecast: the 180-day window after that date has already passed within this dataset. They rank customers; they are not calibrated probabilities or guarantees. The production models were fitted on this snapshot, so the scores are in-sample."
  },
  "predictions_status": "available",
  "recent_orders": [
    {
      "order_id": "8ea7aebc18842332aad5f41ca74b334c",
      "order_status": "delivered",
      "purchased_at": "2017-04-01T15:58:41",
      "delivered_at": "2017-04-17T14:36:23",
      "items": 1,
      "items_total": 2589.0,
      "freight_total": 32.29,
      "payment_total": 2621.29,
      "review_score": 5.0,
      "delivered_late": false
    },
    {
      "order_id": "a96610ab360d42a2e5335a3998b4718a",
      "order_status": "delivered",
      "purchased_at": "2017-04-01T15:58:40",
      "delivered_at": "2017-04-17T11:04:45",
      "items": 1,
      "items_total": 4799.0,
      "freight_total": 151.34,
      "payment_total": 4950.34,
      "review_score": 5.0,
      "delivered_late": false
    }
  ]
}
```

**Example:** A customer outside the segmentation snapshot, `GET /api/customers/001ae44fa04911a9e9577356dce6c63c/`

```json
{
  "customer_unique_id": "001ae44fa04911a9e9577356dce6c63c",
  "profile": {
    "customer_unique_id": "001ae44fa04911a9e9577356dce6c63c",
    "first_order_date": "2017-11-06",
    "last_order_date": "2017-11-06",
    "order_count": 1,
    "monetary": 116.23,
    "avg_order_value": 116.23,
    "avg_review_score": null,
    "late_delivery_rate": null,
    "recency_days": 346
  },
  "segmentation_inputs": null,
  "rfm": null,
  "rfm_status": "not_in_snapshot",
  "kmeans": null,
  "kmeans_status": "not_in_snapshot",
  "predictions": {
    "snapshot_date": "2018-03-01",
    "logistic_score": 0.008159,
    "logistic_percentile": 10.32,
    "lightgbm_score": 0.01192,
    "lightgbm_percentile": 46.93,
    "snapshot_in_training_data": true,
    "note": "Scores are as of snapshot_date, not a current forecast: the 180-day window after that date has already passed within this dataset. They rank customers; they are not calibrated probabilities or guarantees. The production models were fitted on this snapshot, so the scores are in-sample."
  },
  "predictions_status": "available",
  "recent_orders": [
    {
      "order_id": "a59ef0abffbef8ddaae23600b6ee6604",
      "order_status": "shipped",
      "purchased_at": "2017-11-06T17:35:49",
      "delivered_at": null,
      "items": 1,
      "items_total": 99.9,
      "freight_total": 16.33,
      "payment_total": 116.23,
      "review_score": null,
      "delivered_late": null
    }
  ]
}
```

## Segmentation

### GET /api/segmentation/rfm/

RFM scores (1 to 5) and one of seven rule-based segments for each customer in the segmentation snapshot. Frequency is measured in purchase days. Customers without a delivered order are not in the snapshot. Sort with `ordering`: customer ID (default), `monetary`, `recency_days` or `purchase_days`; put a minus in front for descending (not for customer ID).

**Query parameters**

| Parameter | Type | Required | Default |
|---|---|---|---|
| `limit` | integer (min 1, max 200) | no | `50` |
| `offset` | integer (min 0) | no | `0` |
| `segment` | one of `Champions`, `Loyal customers`, `At-risk customers`, `Potential loyalists`, `New customers`, `Lapsed high-value`, `Low-value or inactive` | no |  |
| `ordering` | one of `customer_unique_id`, `monetary`, `-monetary`, `recency_days`, `-recency_days`, `purchase_days`, `-purchase_days` | no | `customer_unique_id` |

**Example:** Two Champions, `GET /api/segmentation/rfm/?segment=Champions&limit=2`

```json
{
  "count": 890,
  "limit": 2,
  "offset": 0,
  "metadata": {
    "snapshot_date": "2018-09-01",
    "customers_scored": 93358,
    "frequency_definition": "distinct purchase days",
    "recency_definition": "days from last order to snapshot_date",
    "note": "Customers without a delivered order are not in the segmentation snapshot."
  },
  "results": [
    {
      "customer_unique_id": "011575986092c30523ecb71ff10cb473",
      "recency_days": 136,
      "purchase_days": 2,
      "monetary": 214.9,
      "r_score": 4,
      "f_score": 3,
      "m_score": 5,
      "segment": "Champions"
    },
    {
      "customer_unique_id": "012452d40dafae4df401bced74cdb490",
      "recency_days": 110,
      "purchase_days": 2,
      "monetary": 495.33,
      "r_score": 4,
      "f_score": 3,
      "m_score": 5,
      "segment": "Champions"
    }
  ]
}
```

### GET /api/segmentation/rfm/summary/

Customers, averages and share of customer value for each of the seven segments.

**Query parameters:** none.

**Example:** Summary, `GET /api/segmentation/rfm/summary/`

```json
{
  "snapshot_date": "2018-09-01",
  "customers_scored": 93358,
  "frequency_definition": "distinct purchase days",
  "recency_definition": "days from last order to snapshot_date",
  "note": "Customers without a delivered order are not in the segmentation snapshot.",
  "segments": [
    {
      "segment": "Champions",
      "customers": 890,
      "pct_customers": 0.9533194798517535,
      "avg_recency_days": 89.96179775280899,
      "avg_purchase_days": 2.1640449438202247,
      "avg_monetary": 373.6802134831461,
      "total_value": 332575.39,
      "pct_value": 2.1564351720224755
    },
    {
      "segment": "Loyal customers",
      "customers": 560,
      "pct_customers": 0.599841470468519,
      "avg_recency_days": 182.77142857142857,
      "avg_purchase_days": 2.0660714285714286,
      "avg_monetary": 248.69387500000002,
      "total_value": 139268.57,
      "pct_value": 0.9030242517501796
    },
    {
      "segment": "At-risk customers",
      "customers": 565,
      "pct_customers": 0.6051971978834165,
      "avg_recency_days": 369.47433628318583,
      "avg_purchase_days": 2.056637168141593,
      "avg_monetary": 309.04476106194693,
      "total_value": 174610.29,
      "pct_value": 1.1321817009762638
    },
    {
      "segment": "Potential loyalists",
      "customers": 14606,
      "pct_customers": 15.645150924398552,
      "avg_recency_days": 94.55723675201972,
      "avg_purchase_days": 1.0,
      "avg_monetary": 302.54567643434206,
      "total_value": 4418982.15,
      "pct_value": 28.65289741613022
    },
    {
      "segment": "New customers",
      "customers": 21884,
      "pct_customers": 23.44094774952334,
      "avg_recency_days": 92.78829281666971,
      "avg_purchase_days": 1.0,
      "avg_monetary": 72.97901160665326,
      "total_value": 1597072.69,
      "pct_value": 10.355497804550565
    },
    {
      "segment": "Lapsed high-value",
      "customers": 21087,
      "pct_customers": 22.58724479958868,
      "avg_recency_days": 338.77199222269644,
      "avg_purchase_days": 1.0,
      "avg_monetary": 299.18720301607624,
      "total_value": 6308960.55,
      "pct_value": 40.907610238154604
    },
    {
      "segment": "Low-value or inactive",
      "customers": 33766,
      "pct_customers": 36.16829837828574,
      "avg_recency_days": 340.7003790795475,
      "avg_purchase_days": 1.0,
      "avg_monetary": 72.58757714861103,
      "total_value": 2450992.13,
      "pct_value": 15.892353416415698
    }
  ]
}
```

### GET /api/segmentation/kmeans/

K-Means cluster (four clusters) and its name for each customer in the snapshot. `has_imputed_inputs` is true when a missing review score or delivery time was filled with the median before the cluster was assigned. Clusters are descriptive groups, not ranks.

**Query parameters**

| Parameter | Type | Required | Default |
|---|---|---|---|
| `limit` | integer (min 1, max 200) | no | `50` |
| `offset` | integer (min 0) | no | `0` |
| `segment` | one of `Recent, small basket`, `Older, low spend`, `Poor delivery experience`, `High-spend, high-freight` | no |  |

**Example:** First two customers, `GET /api/segmentation/kmeans/?limit=2`

```json
{
  "count": 93358,
  "limit": 2,
  "offset": 0,
  "metadata": {
    "snapshot_date": "2018-09-01",
    "customers_scored": 93358,
    "features": [
      "recency_days",
      "monetary",
      "avg_review_score",
      "avg_delivery_days",
      "avg_freight"
    ],
    "customers_with_imputed_inputs": 611,
    "note": "Clusters are descriptive groups named from each cluster's averages. They are not ranked and do not predict behaviour. Customers without a delivered order are not in this snapshot. pct_repeat is the share with 2+ purchase days."
  },
  "results": [
    {
      "customer_unique_id": "0000366f3b9a7992bf8c76cfdf3221e2",
      "cluster": 0,
      "segment": "Recent, small basket",
      "recency_days": 114,
      "purchase_days": 1,
      "monetary": 141.9,
      "avg_review_score": 5.0,
      "avg_delivery_days": 6.41,
      "avg_freight": 12.0,
      "has_imputed_inputs": false
    },
    {
      "customer_unique_id": "0000b849f77a49e4a4ce2b2a4ca5be3f",
      "cluster": 0,
      "segment": "Recent, small basket",
      "recency_days": 117,
      "purchase_days": 1,
      "monetary": 27.19,
      "avg_review_score": 4.0,
      "avg_delivery_days": 3.29,
      "avg_freight": 8.29,
      "has_imputed_inputs": false
    }
  ]
}
```

### GET /api/segmentation/kmeans/summary/

Profile of each cluster, including its share of customer value and the share of customers with two or more purchase days (`pct_repeat`).

**Query parameters:** none.

**Example:** Summary, `GET /api/segmentation/kmeans/summary/`

```json
{
  "snapshot_date": "2018-09-01",
  "customers_scored": 93358,
  "features": [
    "recency_days",
    "monetary",
    "avg_review_score",
    "avg_delivery_days",
    "avg_freight"
  ],
  "customers_with_imputed_inputs": 611,
  "note": "Clusters are descriptive groups named from each cluster's averages. They are not ranked and do not predict behaviour. Customers without a delivered order are not in this snapshot. pct_repeat is the share with 2+ purchase days.",
  "clusters": [
    {
      "cluster": 0,
      "segment": "Recent, small basket",
      "customers": 28602,
      "pct_customers": 30.63690310417961,
      "avg_recency_days": 131.34284315782114,
      "avg_monetary": 88.00575484231872,
      "avg_review_score": 4.614512186556157,
      "avg_delivery_days": 6.928263165256312,
      "avg_freight": 13.921252359974826,
      "pct_repeat": 1.6991818753933292,
      "total_value": 2517140.6,
      "pct_value": 16.32126334653252
    },
    {
      "cluster": 1,
      "segment": "Older, low spend",
      "customers": 30168,
      "pct_customers": 32.31431693052551,
      "avg_recency_days": 379.7863298859719,
      "avg_monetary": 105.69787357464864,
      "avg_review_score": 4.6088012702657535,
      "avg_delivery_days": 12.862250215474376,
      "avg_freight": 17.299857464863432,
      "pct_repeat": 1.1502254044020155,
      "total_value": 3188693.45,
      "pct_value": 20.675645027064963
    },
    {
      "cluster": 2,
      "segment": "Poor delivery experience",
      "customers": 13431,
      "pct_customers": 14.38655498189764,
      "avg_recency_days": 238.47122328940512,
      "avg_monetary": 162.9563010944829,
      "avg_review_score": 1.550325366689003,
      "avg_delivery_days": 21.462947133283695,
      "avg_freight": 24.61723773360137,
      "pct_repeat": 1.288064924428561,
      "total_value": 2188666.08,
      "pct_value": 14.191418417113056
    },
    {
      "cluster": 3,
      "segment": "High-spend, high-freight",
      "customers": 21157,
      "pct_customers": 22.662224983397245,
      "avg_recency_days": 190.65358982842557,
      "avg_monetary": 355.8142288604244,
      "avg_review_score": 4.546588488177693,
      "avg_delivery_days": 14.123114010209868,
      "avg_freight": 41.40069480550172,
      "pct_repeat": 4.769107151297443,
      "total_value": 7527961.64,
      "pct_value": 48.81167320928947
    }
  ]
}
```

## Predictions

### GET /api/predictions/repeat-purchase/

Logistic Regression scores for the chance of buying again within 180 days of the snapshot date. Defaults to the latest snapshot. Scores rank customers; they are not calibrated probabilities. Check `metadata.snapshot_in_training_data`: scores for snapshots the model was fitted on are in-sample.

**Query parameters**

| Parameter | Type | Required | Default |
|---|---|---|---|
| `limit` | integer (min 1, max 200) | no | `50` |
| `offset` | integer (min 0) | no | `0` |
| `snapshot` | date, YYYY-MM-DD | no |  |
| `customer_id` | string matching `^[0-9a-f]{32}$` | no |  |
| `ordering` | one of `-score`, `score`, `customer_unique_id` | no | `-score` |

**Example:** Highest-scoring customers, `GET /api/predictions/repeat-purchase/?limit=2`

```json
{
  "count": 56630,
  "limit": 2,
  "offset": 0,
  "metadata": {
    "snapshot_date": "2018-03-01",
    "customers_scored": 56630,
    "available_snapshots": [
      "2017-06-01",
      "2017-07-01",
      "2017-08-01",
      "2017-09-01",
      "2017-10-01",
      "2017-11-01",
      "2017-12-01",
      "2018-01-01",
      "2018-02-01",
      "2018-03-01"
    ],
    "target": "customer orders again on a later day within 180 days of the snapshot date",
    "snapshot_in_training_data": true,
    "note": "Scores rank customers by estimated likelihood of buying again. They are not calibrated probabilities and not guarantees. Percentile is the rank within this snapshot (100 = highest score).",
    "in_sample_warning": "The production models were fitted on this snapshot, so these scores are in-sample and say nothing about how well the models predict new customers.",
    "model": {
      "name": "Logistic Regression",
      "role": "reference"
    }
  },
  "results": [
    {
      "customer_unique_id": "3e43e6105506432c953e165fb2acf44c",
      "score": 0.917308,
      "percentile": 100.0
    },
    {
      "customer_unique_id": "8d50f5eadf50201ccdcedfb9e2ac8455",
      "score": 0.904796,
      "percentile": 100.0
    }
  ]
}
```

### GET /api/predictions/challenger/

Same shape and parameters as the reference endpoint, scored by LightGBM (the challenger).

**Query parameters**

| Parameter | Type | Required | Default |
|---|---|---|---|
| `limit` | integer (min 1, max 200) | no | `50` |
| `offset` | integer (min 0) | no | `0` |
| `snapshot` | date, YYYY-MM-DD | no |  |
| `customer_id` | string matching `^[0-9a-f]{32}$` | no |  |
| `ordering` | one of `-score`, `score`, `customer_unique_id` | no | `-score` |

**Example:** Highest-scoring customers, `GET /api/predictions/challenger/?limit=2`

```json
{
  "count": 56630,
  "limit": 2,
  "offset": 0,
  "metadata": {
    "snapshot_date": "2018-03-01",
    "customers_scored": 56630,
    "available_snapshots": [
      "2017-06-01",
      "2017-07-01",
      "2017-08-01",
      "2017-09-01",
      "2017-10-01",
      "2017-11-01",
      "2017-12-01",
      "2018-01-01",
      "2018-02-01",
      "2018-03-01"
    ],
    "target": "customer orders again on a later day within 180 days of the snapshot date",
    "snapshot_in_training_data": true,
    "note": "Scores rank customers by estimated likelihood of buying again. They are not calibrated probabilities and not guarantees. Percentile is the rank within this snapshot (100 = highest score).",
    "in_sample_warning": "The production models were fitted on this snapshot, so these scores are in-sample and say nothing about how well the models predict new customers.",
    "model": {
      "name": "LightGBM",
      "role": "challenger"
    }
  },
  "results": [
    {
      "customer_unique_id": "63cfc61cee11cbe306bff5857d00bfe4",
      "score": 0.36952,
      "percentile": 100.0
    },
    {
      "customer_unique_id": "b39dde6dd619943190a8cc9aa6db38a4",
      "score": 0.358086,
      "percentile": 100.0
    }
  ]
}
```

### GET /api/predictions/compare/

Both models' scores and percentiles side by side. `metadata.rank_correlation_spearman` shows how similarly the two models order customers.

**Query parameters**

| Parameter | Type | Required | Default |
|---|---|---|---|
| `limit` | integer (min 1, max 200) | no | `50` |
| `offset` | integer (min 0) | no | `0` |
| `snapshot` | date, YYYY-MM-DD | no |  |
| `customer_id` | string matching `^[0-9a-f]{32}$` | no |  |
| `ordering` | one of `-logistic_score`, `logistic_score`, `-lightgbm_score`, `lightgbm_score`, `customer_unique_id` | no | `-logistic_score` |

**Example:** Highest logistic scores, `GET /api/predictions/compare/?limit=2`

```json
{
  "count": 56630,
  "limit": 2,
  "offset": 0,
  "metadata": {
    "snapshot_date": "2018-03-01",
    "customers_scored": 56630,
    "available_snapshots": [
      "2017-06-01",
      "2017-07-01",
      "2017-08-01",
      "2017-09-01",
      "2017-10-01",
      "2017-11-01",
      "2017-12-01",
      "2018-01-01",
      "2018-02-01",
      "2018-03-01"
    ],
    "target": "customer orders again on a later day within 180 days of the snapshot date",
    "snapshot_in_training_data": true,
    "note": "Scores rank customers by estimated likelihood of buying again. They are not calibrated probabilities and not guarantees. Percentile is the rank within this snapshot (100 = highest score).",
    "in_sample_warning": "The production models were fitted on this snapshot, so these scores are in-sample and say nothing about how well the models predict new customers.",
    "rank_correlation_spearman": 0.876,
    "models": [
      {
        "name": "Logistic Regression",
        "role": "reference"
      },
      {
        "name": "LightGBM",
        "role": "challenger"
      }
    ]
  },
  "results": [
    {
      "customer_unique_id": "3e43e6105506432c953e165fb2acf44c",
      "logistic_score": 0.917308,
      "logistic_percentile": 100.0,
      "lightgbm_score": 0.310553,
      "lightgbm_percentile": 99.99
    },
    {
      "customer_unique_id": "8d50f5eadf50201ccdcedfb9e2ac8455",
      "logistic_score": 0.904796,
      "logistic_percentile": 100.0,
      "lightgbm_score": 0.262776,
      "lightgbm_percentile": 99.98
    }
  ]
}
```

### GET /api/predictions/models/

Evaluation results recorded in the project's results file, with their provenance. Nothing is recomputed. Read the caveats: the figures describe the models as fitted before the final refit, so the served models have no held-out evaluation.

**Query parameters:** none.

**Example:** Performance, `GET /api/predictions/models/`

```json
{
  "task": "will the customer order again on a later day within 180 days",
  "reference_model": "Logistic Regression",
  "challenger_model": "LightGBM",
  "promotion_note": "Logistic Regression remains the reference model. LightGBM is the challenger and has not been promoted to production.",
  "evaluation": {
    "snapshot_date": "2018-03-01",
    "customers": 56630,
    "repeat_buyers": 670,
    "design": "Final out-of-time test: per the notebook design, the evaluated models were trained on earlier snapshots only.",
    "caveats": [
      "These figures describe the models as fitted before the final refit. The models served by this API were refit on all ten snapshots, including this one, so they have no held-out evaluation. The recorded figures were reproduced by the pre-refit artifacts during backend development.",
      "The test snapshot was scored twice in earlier notebook versions before the final run (disclosed in the notebook as PRIOR_TEST_LOOKS = 2).",
      "Scores rank customers and are not calibrated probabilities."
    ]
  },
  "served_models": {
    "trained_on_snapshots": [
      "2017-06-01",
      "2017-07-01",
      "2017-08-01",
      "2017-09-01",
      "2017-10-01",
      "2017-11-01",
      "2017-12-01",
      "2018-01-01",
      "2018-02-01",
      "2018-03-01"
    ],
    "train_rows": 310870,
    "train_positives": 4247,
    "created_at": "2026-12-09T13:41:28.671244",
    "note": "Scores rank customers. They are not calibrated probabilities and not causal effects."
  },
  "metrics": [
    {
      "model": "Historical rate",
      "base_rate_pct": 1.1831184884336925,
      "pr_auc": 0.011831184884336925,
      "pr_auc_lift": 1.0,
      "roc_auc": 0.5,
      "precision_at_10pct": 0.010771675790217199,
      "recall_at_10pct": 0.09104477611940298,
      "lift_at_10pct": 0.9104477611940297,
      "brier": 0.011708047614771653,
      "pr_auc_95ci": "0.0109 to 0.0126",
      "role": "baseline"
    },
    {
      "model": "RFM rule",
      "base_rate_pct": 1.1831184884336925,
      "pr_auc": 0.024606499463536477,
      "pr_auc_lift": 2.0798000964478667,
      "roc_auc": 0.5601960488835309,
      "precision_at_10pct": 0.022602860674554123,
      "recall_at_10pct": 0.191044776119403,
      "lift_at_10pct": 1.9104477611940298,
      "brier": null,
      "pr_auc_95ci": "0.0186 to 0.0348",
      "role": "baseline"
    },
    {
      "model": "Logistic Regression",
      "base_rate_pct": 1.1831184884336925,
      "pr_auc": 0.03415558734001899,
      "pr_auc_lift": 2.8869118075601126,
      "roc_auc": 0.5921513234399838,
      "precision_at_10pct": 0.024721878862793572,
      "recall_at_10pct": 0.208955223880597,
      "lift_at_10pct": 2.08955223880597,
      "brier": 0.01162016292321493,
      "pr_auc_95ci": "0.0253 to 0.0467",
      "role": "reference"
    },
    {
      "model": "LightGBM",
      "base_rate_pct": 1.1831184884336925,
      "pr_auc": 0.023880404623699267,
      "pr_auc_lift": 2.018428826626999,
      "roc_auc": 0.5989298059381434,
      "precision_at_10pct": 0.02507504856083348,
      "recall_at_10pct": 0.21194029850746268,
      "lift_at_10pct": 2.1194029850746268,
      "brier": 0.011650536680317227,
      "pr_auc_95ci": "0.0202 to 0.0285",
      "role": "challenger"
    }
  ]
}
```

## Customer lifetime value

### GET /api/clv/

Customer lifetime value from the separate Online Retail II dataset (UK retailer, different customers from Olist). Revenue, not profit. `clv_12m` is an extrapolation beyond the validated 180 days. `spend_basis` says whether the expected order value comes from the customer's own repeat purchases or is estimated from the first purchase.

**Query parameters**

| Parameter | Type | Required | Default |
|---|---|---|---|
| `limit` | integer (min 1, max 200) | no | `50` |
| `offset` | integer (min 0) | no | `0` |
| `tier` | one of `Top 10%`, `Next 40%`, `Bottom 50%` | no |  |
| `customer_id` | integer (min 1) | no |  |
| `ordering` | one of `-clv_12m`, `clv_12m`, `-clv_6m`, `clv_6m`, `-historical_revenue`, `historical_revenue`, `-p_alive`, `p_alive`, `customer_id`, `-customer_id` | no | `-clv_12m` |

**Example:** Highest CLV customers, `GET /api/clv/?limit=2`

```json
{
  "count": 5838,
  "limit": 2,
  "offset": 0,
  "metadata": {
    "dataset": "Online Retail II (UK online retailer)",
    "data_period": {
      "start": "2009-12-01",
      "end": "2011-12-09"
    },
    "customers_scored": 5838,
    "customers_without_repeat_purchases": 1667,
    "currency": "GBP (sterling, per the Online Retail II documentation; the currency is not recorded in the model card)",
    "measure": "Expected revenue, not profit. No costs or margins are modelled, so this is not customer lifetime profit.",
    "horizons": {
      "clv_6m": "180 days, the horizon validated on a holdout",
      "clv_12m": "360 days (12 x 30-day months), extrapolated beyond the validated 180 days"
    },
    "discount_annual_rate": 0.1,
    "tiers": "By percentile rank of clv_12m: Bottom 50%, Next 40%, Top 10%.",
    "spend_basis_note": "Customers with no repeat purchase get an expected order value estimated from their first purchase; customers with repeat purchases use their own average.",
    "distribution_note": "CLV is heavily skewed: a few customers dominate totals, so prefer medians.",
    "identifier_note": "customer_id is an Online Retail II identifier. It cannot be linked to Olist customer_unique_id values: the datasets come from different businesses and do not overlap in time (2009-2011 versus 2016-2018)."
  },
  "results": [
    {
      "customer_id": 18102,
      "tier": "Top 10%",
      "clv_6m": 126432.28,
      "clv_12m": 245340.38,
      "expected_order_value": 8729.13,
      "spend_basis": "own_repeat_average",
      "p_alive": 0.9989,
      "repeat_purchase_days": 66,
      "days_since_last_purchase": 0,
      "customer_age_days": 738,
      "first_order_value": 2286.24,
      "historical_revenue": 578408.64
    },
    {
      "customer_id": 14646,
      "tier": "Top 10%",
      "clv_6m": 113355.07,
      "clv_12m": 219964.52,
      "expected_order_value": 5746.38,
      "spend_basis": "own_repeat_average",
      "p_alive": 0.9991,
      "repeat_purchase_days": 90,
      "days_since_last_purchase": 1,
      "customer_age_days": 737,
      "first_order_value": 5711.04,
      "historical_revenue": 522885.29
    }
  ]
}
```

### GET /api/clv/summary/

Totals and distribution by tier, plus the recorded holdout evaluation and its caveats.

**Query parameters:** none.

**Example:** Summary, `GET /api/clv/summary/`

```json
{
  "dataset": "Online Retail II (UK online retailer)",
  "data_period": {
    "start": "2009-12-01",
    "end": "2011-12-09"
  },
  "customers_scored": 5838,
  "customers_without_repeat_purchases": 1667,
  "currency": "GBP (sterling, per the Online Retail II documentation; the currency is not recorded in the model card)",
  "measure": "Expected revenue, not profit. No costs or margins are modelled, so this is not customer lifetime profit.",
  "horizons": {
    "clv_6m": "180 days, the horizon validated on a holdout",
    "clv_12m": "360 days (12 x 30-day months), extrapolated beyond the validated 180 days"
  },
  "discount_annual_rate": 0.1,
  "tiers": [
    {
      "tier": "Top 10%",
      "customers": 584,
      "pct_customers": 10.0,
      "total_clv_12m": 4802817.78,
      "pct_of_total_clv_12m": 59.41,
      "mean_clv_12m": 8224.0,
      "median_clv_12m": 4348.57,
      "min_clv_12m": 2700.66,
      "max_clv_12m": 245340.38,
      "customers_without_repeat_purchases": 2
    },
    {
      "tier": "Next 40%",
      "customers": 2335,
      "pct_customers": 40.0,
      "total_clv_12m": 2697345.69,
      "pct_of_total_clv_12m": 33.36,
      "mean_clv_12m": 1155.18,
      "median_clv_12m": 978.87,
      "min_clv_12m": 471.68,
      "max_clv_12m": 2700.6,
      "customers_without_repeat_purchases": 348
    },
    {
      "tier": "Bottom 50%",
      "customers": 2919,
      "pct_customers": 50.0,
      "total_clv_12m": 584333.14,
      "pct_of_total_clv_12m": 7.23,
      "mean_clv_12m": 200.18,
      "median_clv_12m": 172.82,
      "min_clv_12m": 0.0,
      "max_clv_12m": 471.45,
      "customers_without_repeat_purchases": 1317
    }
  ],
  "spend_basis_note": "Customers with no repeat purchase get an expected order value estimated from their first purchase; customers with repeat purchases use their own average.",
  "distribution_note": "CLV is heavily skewed: a few customers dominate totals, so prefer medians.",
  "identifier_note": "customer_id is an Online Retail II identifier. It cannot be linked to Olist customer_unique_id values: the datasets come from different businesses and do not overlap in time (2009-2011 versus 2016-2018).",
  "overall": {
    "customers": 5838,
    "total_clv_6m": 4182113.57,
    "total_clv_12m": 8084496.61,
    "mean_clv_12m": 1384.81,
    "median_clv_12m": 471.57,
    "total_historical_revenue": 16390734.19
  },
  "holdout_evaluation": {
    "source": "Project CLV evaluation summary (180-day holdout)",
    "method": "BG/NBD x spend rule (selected)",
    "horizon_days": 180,
    "customers": 4942,
    "predicted_revenue": 3499507.155,
    "actual_revenue": 4238031.01,
    "total_error_pct": -17.426,
    "mae": 539.467,
    "spearman": 0.626,
    "top10_capture_pct": 63.297,
    "caveats": [
      "Holdout revenue was under-predicted by 17.4% (10.4% excluding the 10 highest-revenue holdout customers, who held 20.6% of holdout revenue).",
      "Order value for the same customers changed by +8.3% between calibration and holdout.",
      "Only the 180-day horizon was validated; the 12-month figure is an extrapolation."
    ]
  }
}
```

## Analytics

### GET /api/analytics/overview/

Headline numbers in independent panels, each with its own `status`. A panel that fails shows `unavailable` and the rest of the response is still valid, so check each panel's status. The `clv` panel is a separate dataset and is never mixed with Olist figures.

**Query parameters:** none.

**Example:** Overview, `GET /api/analytics/overview/`

```json
{
  "olist": {
    "status": "available",
    "data": {
      "dataset": "Olist Brazilian e-commerce marketplace",
      "currency": "BRL (Brazilian real, as labelled in the project notebook)",
      "period": {
        "first_order": "2016-09-04",
        "last_order": "2018-10-17"
      },
      "period_note": "Months at the start and end of the period have very few orders; see the monthly trend and its complete_month flag.",
      "customers": 96096,
      "orders": 99441,
      "delivered_orders": 96478,
      "delivered_share_pct": 97.02,
      "delivered_revenue": 15422461.77,
      "revenue_definition": "Sum of payment_total over delivered orders. Orders in other statuses are excluded: canceled and unavailable orders carry payment amounts that are not revenue.",
      "avg_delivered_order_value": 159.85,
      "avg_review_score_delivered": 4.16,
      "late_delivery_rate_pct": 8.11
    }
  },
  "repeat_behaviour": {
    "status": "available",
    "data": {
      "customers": 96096,
      "with_2plus_orders": 2997,
      "with_2plus_purchase_days": 2149,
      "multi_order_same_day_only": 848,
      "pct_2plus_orders": 3.12,
      "pct_2plus_purchase_days": 2.24,
      "definitions": {
        "orders": "Each order counts once, whatever its status.",
        "purchase_days": "Orders on the same calendar day count as one purchase. RFM and K-Means use this definition.",
        "scope": "All customers with at least one order, in any status. RFM and K-Means cover only customers with a delivered order."
      }
    }
  },
  "segmentation": {
    "status": "available",
    "data": {
      "scope": "Customers with at least one delivered order.",
      "rfm": {
        "snapshot_date": "2018-09-01",
        "customers_scored": 93358,
        "frequency_definition": "distinct purchase days",
        "segments": [
          {
            "segment": "Champions",
            "customers": 890,
            "pct_customers": 0.9533194798517535,
            "pct_value": 2.1564351720224755,
            "total_value": 332575.39
          },
          {
            "segment": "Loyal customers",
            "customers": 560,
            "pct_customers": 0.599841470468519,
            "pct_value": 0.9030242517501796,
            "total_value": 139268.57
          },
          {
            "segment": "At-risk customers",
            "customers": 565,
            "pct_customers": 0.6051971978834165,
            "pct_value": 1.1321817009762638,
            "total_value": 174610.29
          },
          {
            "segment": "Potential loyalists",
            "customers": 14606,
            "pct_customers": 15.645150924398552,
            "pct_value": 28.65289741613022,
            "total_value": 4418982.15
          },
          {
            "segment": "New customers",
            "customers": 21884,
            "pct_customers": 23.44094774952334,
            "pct_value": 10.355497804550565,
            "total_value": 1597072.69
          },
          {
            "segment": "Lapsed high-value",
            "customers": 21087,
            "pct_customers": 22.58724479958868,
            "pct_value": 40.907610238154604,
            "total_value": 6308960.55
          },
          {
            "segment": "Low-value or inactive",
            "customers": 33766,
            "pct_customers": 36.16829837828574,
            "pct_value": 15.892353416415698,
            "total_value": 2450992.13
          }
        ]
      },
      "kmeans": {
        "snapshot_date": "2018-09-01",
        "customers_scored": 93358,
        "note": "Clusters are descriptive groups named from each cluster's averages. They are not ranked and do not predict behaviour. Customers without a delivered order are not in this snapshot. pct_repeat is the share with 2+ purchase days.",
        "clusters": [
          {
            "cluster": 0,
            "segment": "Recent, small basket",
            "customers": 28602,
            "pct_customers": 30.63690310417961,
            "pct_value": 16.32126334653252,
            "total_value": 2517140.6
          },
          {
            "cluster": 1,
            "segment": "Older, low spend",
            "customers": 30168,
            "pct_customers": 32.31431693052551,
            "pct_value": 20.675645027064963,
            "total_value": 3188693.45
          },
          {
            "cluster": 2,
            "segment": "Poor delivery experience",
            "customers": 13431,
            "pct_customers": 14.38655498189764,
            "pct_value": 14.191418417113056,
            "total_value": 2188666.08
          },
          {
            "cluster": 3,
            "segment": "High-spend, high-freight",
            "customers": 21157,
            "pct_customers": 22.662224983397245,
            "pct_value": 48.81167320928947,
            "total_value": 7527961.64
          }
        ]
      }
    }
  },
  "predictions": {
    "status": "available",
    "data": {
      "snapshot_date": "2018-03-01",
      "customers_scored": 56630,
      "target": "customer orders again on a later day within 180 days of the snapshot date",
      "snapshot_in_training_data": true,
      "in_sample_warning": "The production models were fitted on this snapshot, so these scores are in-sample and say nothing about how well the models predict new customers.",
      "rank_correlation_spearman": 0.876,
      "reference_model": "Logistic Regression",
      "challenger_model": "LightGBM",
      "note": "Scores rank customers by estimated likelihood of buying again. They are not calibrated probabilities and not guarantees. Percentile is the rank within this snapshot (100 = highest score).",
      "performance_endpoint": "/api/predictions/models/"
    }
  },
  "clv": {
    "status": "available",
    "data": {
      "separate_dataset": true,
      "dataset": "Online Retail II (UK online retailer)",
      "data_period": {
        "start": "2009-12-01",
        "end": "2011-12-09"
      },
      "currency": "GBP (sterling, per the Online Retail II documentation; the currency is not recorded in the model card)",
      "measure": "Expected revenue, not profit. No costs or margins are modelled, so this is not customer lifetime profit.",
      "horizons": {
        "clv_6m": "180 days, the horizon validated on a holdout",
        "clv_12m": "360 days (12 x 30-day months), extrapolated beyond the validated 180 days"
      },
      "customers_scored": 5838,
      "overall": {
        "customers": 5838,
        "total_clv_6m": 4182113.57,
        "total_clv_12m": 8084496.61,
        "mean_clv_12m": 1384.81,
        "median_clv_12m": 471.57,
        "total_historical_revenue": 16390734.19
      },
      "tiers": [
        {
          "tier": "Top 10%",
          "customers": 584,
          "pct_customers": 10.0,
          "pct_of_total_clv_12m": 59.41,
          "median_clv_12m": 4348.57
        },
        {
          "tier": "Next 40%",
          "customers": 2335,
          "pct_customers": 40.0,
          "pct_of_total_clv_12m": 33.36,
          "median_clv_12m": 978.87
        },
        {
          "tier": "Bottom 50%",
          "customers": 2919,
          "pct_customers": 50.0,
          "pct_of_total_clv_12m": 7.23,
          "median_clv_12m": 172.82
        }
      ],
      "identifier_note": "customer_id is an Online Retail II identifier. It cannot be linked to Olist customer_unique_id values: the datasets come from different businesses and do not overlap in time (2009-2011 versus 2016-2018).",
      "distribution_note": "CLV is heavily skewed: a few customers dominate totals, so prefer medians.",
      "detail_endpoint": "/api/clv/summary/"
    }
  },
  "notes": [
    "Olist revenue is the payment total of delivered orders, in BRL. The CLV panel is a separate dataset (UK retailer, GBP) and is never combined with Olist figures.",
    "RFM and K-Means cover customers with at least one delivered order; the olist and repeat panels count all customers with any order.",
    "Each panel reports its own status. A panel that fails shows 'unavailable' and the rest of the dashboard still loads."
  ]
}
```

### GET /api/analytics/customer-insights/

Descriptive findings, each with a generated `statement`, the supporting `data`, how it was `measure`d and a `caveat`. They describe associations in historical data, not causes.

**Query parameters:** none.

**Example:** Insights, `GET /api/analytics/customer-insights/`

```json
{
  "insights": [
    {
      "id": "rfm_value_concentration",
      "title": "Where customer value sits across RFM segments",
      "statement": "Lapsed high-value customers are 22.6% of customers but 40.9% of delivered revenue (average spend 299.19 BRL per customer).",
      "data": [
        {
          "segment": "Lapsed high-value",
          "customers": 21087,
          "pct_customers": 22.58724479958868,
          "pct_value": 40.907610238154604,
          "avg_monetary": 299.18720301607624
        },
        {
          "segment": "Potential loyalists",
          "customers": 14606,
          "pct_customers": 15.645150924398552,
          "pct_value": 28.65289741613022,
          "avg_monetary": 302.54567643434206
        },
        {
          "segment": "Low-value or inactive",
          "customers": 33766,
          "pct_customers": 36.16829837828574,
          "pct_value": 15.892353416415698,
          "avg_monetary": 72.58757714861103
        },
        {
          "segment": "New customers",
          "customers": 21884,
          "pct_customers": 23.44094774952334,
          "pct_value": 10.355497804550565,
          "avg_monetary": 72.97901160665326
        },
        {
          "segment": "Champions",
          "customers": 890,
          "pct_customers": 0.9533194798517535,
          "pct_value": 2.1564351720224755,
          "avg_monetary": 373.6802134831461
        },
        {
          "segment": "At-risk customers",
          "customers": 565,
          "pct_customers": 0.6051971978834165,
          "pct_value": 1.1321817009762638,
          "avg_monetary": 309.04476106194693
        },
        {
          "segment": "Loyal customers",
          "customers": 560,
          "pct_customers": 0.599841470468519,
          "pct_value": 0.9030242517501796,
          "avg_monetary": 248.69387500000002
        }
      ],
      "measure": "Share of total customer spend (payment total of delivered orders, BRL) by RFM segment, ordered by value share.",
      "caveat": "Segments are rule-based descriptive groups. They do not predict behaviour.",
      "status": "available"
    },
    {
      "id": "kmeans_value_concentration",
      "title": "Where customer value sits across K-Means clusters",
      "statement": "High-spend, high-freight customers are 22.7% of customers but 48.8% of delivered revenue (average spend 355.81 BRL per customer).",
      "data": [
        {
          "cluster": 3,
          "segment": "High-spend, high-freight",
          "customers": 21157,
          "pct_customers": 22.662224983397245,
          "pct_value": 48.81167320928947,
          "avg_monetary": 355.8142288604244
        },
        {
          "cluster": 1,
          "segment": "Older, low spend",
          "customers": 30168,
          "pct_customers": 32.31431693052551,
          "pct_value": 20.675645027064963,
          "avg_monetary": 105.69787357464864
        },
        {
          "cluster": 0,
          "segment": "Recent, small basket",
          "customers": 28602,
          "pct_customers": 30.63690310417961,
          "pct_value": 16.32126334653252,
          "avg_monetary": 88.00575484231872
        },
        {
          "cluster": 2,
          "segment": "Poor delivery experience",
          "customers": 13431,
          "pct_customers": 14.38655498189764,
          "pct_value": 14.191418417113056,
          "avg_monetary": 162.9563010944829
        }
      ],
      "measure": "Share of total customer spend by K-Means cluster, ordered by value share.",
      "caveat": "Clusters are descriptive groups named from their averages. They are not ranked and do not predict behaviour.",
      "status": "available"
    },
    {
      "id": "delivery_and_reviews",
      "title": "Late deliveries and review scores",
      "statement": "Delivered orders that arrived late average a 2.57 review score, versus 4.29 for on-time orders; 8.1% of delivered orders were late.",
      "data": {
        "on_time": {
          "orders": 88644,
          "reviewed_orders": 88163,
          "avg_review_score": 4.29
        },
        "late": {
          "orders": 7826,
          "reviewed_orders": 7661,
          "avg_review_score": 2.57
        },
        "late_share_pct": 8.11
      },
      "measure": "Average review score of delivered orders by delivered_late. Orders without a review are not counted in the averages.",
      "caveat": "This is an association in historical data. It does not prove that lateness causes lower scores.",
      "status": "available"
    },
    {
      "id": "repeat_buying",
      "title": "How many customers buy again",
      "statement": "2,149 of 96,096 customers (2.24%) bought on two or more different days; another 848 placed several orders on a single day only.",
      "data": {
        "customers": 96096,
        "with_2plus_orders": 2997,
        "with_2plus_purchase_days": 2149,
        "multi_order_same_day_only": 848,
        "pct_2plus_orders": 3.12,
        "pct_2plus_purchase_days": 2.24,
        "definitions": {
          "orders": "Each order counts once, whatever its status.",
          "purchase_days": "Orders on the same calendar day count as one purchase. RFM and K-Means use this definition.",
          "scope": "All customers with at least one order, in any status. RFM and K-Means cover only customers with a delivered order."
        }
      },
      "measure": "Customers with 2+ purchase days among all customers with any order.",
      "caveat": "Most customers buy once, so repeat-purchase models work with a very small share of positive cases.",
      "status": "available"
    },
    {
      "id": "monthly_trend",
      "title": "Orders and revenue by month",
      "statement": "Complete months (at least 500 orders) run from 2017-01 to 2018-08; the busiest was 2017-11 with 7,544 orders.",
      "data": {
        "months": [
          {
            "month": "2016-09",
            "orders": 4,
            "delivered_orders": 1,
            "delivered_revenue": 0.0,
            "complete_month": false
          },
          {
            "month": "2016-10",
            "orders": 324,
            "delivered_orders": 265,
            "delivered_revenue": 46566.71,
            "complete_month": false
          },
          {
            "month": "2016-12",
            "orders": 1,
            "delivered_orders": 1,
            "delivered_revenue": 19.62,
            "complete_month": false
          }
        ],
        "min_orders_for_complete_month": 500
      },
      "measure": "Orders (all statuses) and delivered revenue (BRL) by purchase month.",
      "caveat": "Months with fewer orders than the threshold are flagged complete_month=false and should not be compared; some calendar months have no orders at all.",
      "status": "available"
    }
  ],
  "notes": [
    "Findings describe associations in historical data. They do not show cause and effect.",
    "Revenue and spend mean the payment total of delivered orders, in BRL."
  ]
}
```

### GET /api/analytics/data-sources/

The data and models the API is built on: dataset names and periods, plain-language descriptions of the tables with their row counts, model training facts and live consistency checks (`pass`, `info` or `fail`). Each panel has its own `status`. `freshness` reports when the pipeline recorded its last data refresh and whether the current data still matches that record: until one is recorded it says `recorded: false`. Snapshot dates describe the data, not when it was loaded.

**Query parameters:** none.

**Example:** Data sources, `GET /api/analytics/data-sources/`

```json
{
  "olist": {
    "status": "available",
    "data": {
      "dataset": "Olist Brazilian e-commerce marketplace",
      "currency": "BRL (Brazilian real, as labelled in the project notebook)",
      "period": {
        "first_order": "2016-09-04",
        "last_order": "2018-10-17"
      },
      "customers": 96096,
      "orders": 99441,
      "delivered_orders": 96478,
      "tables": [
        {
          "name": "Orders",
          "description": "One row per order, with its status, timing, totals and review score.",
          "rows": 99441
        },
        {
          "name": "Customer summary",
          "description": "One row per customer: order count, spend, recency and review averages.",
          "rows": 94990
        },
        {
          "name": "Segmentation snapshot",
          "description": "One row per customer with a delivered order, as of the snapshot date. Customers without a delivered order are not included. Used for RFM and K-Means.",
          "rows": 93358,
          "snapshot_date": "2018-09-01"
        },
        {
          "name": "Repeat-purchase features",
          "description": "One row per customer per monthly snapshot, with the features and the outcome used by the repeat-purchase models.",
          "rows": 310870,
          "snapshots": 10,
          "first_snapshot": "2017-06-01",
          "last_snapshot": "2018-03-01"
        }
      ]
    }
  },
  "clv": {
    "status": "available",
    "data": {
      "dataset": "Online Retail II (UK online retailer)",
      "data_period": {
        "start": "2009-12-01",
        "end": "2011-12-09"
      },
      "customers_scored": 5838,
      "currency": "GBP (sterling, per the Online Retail II documentation; the currency is not recorded in the model card)",
      "note": "A separate dataset from the Olist data: the customers cannot be linked."
    }
  },
  "models": {
    "status": "available",
    "data": {
      "repeat_purchase": {
        "reference_model": "Logistic Regression",
        "challenger_model": "LightGBM",
        "trained_on_snapshots": [
          "2017-06-01",
          "2017-07-01",
          "2017-08-01",
          "2017-09-01",
          "2017-10-01",
          "2017-11-01",
          "2017-12-01",
          "2018-01-01",
          "2018-02-01",
          "2018-03-01"
        ],
        "train_rows": 310870,
        "train_positives": 4247,
        "created_at": "2026-12-09T13:41:28.671244"
      },
      "kmeans": {
        "clusters": 4,
        "features": [
          "recency_days",
          "monetary",
          "avg_review_score",
          "avg_delivery_days",
          "avg_freight"
        ]
      },
      "rfm": {
        "customers_fitted": 93358
      }
    }
  },
  "quality": {
    "status": "available",
    "data": {
      "checks": [
        {
          "id": "one_row_per_order",
          "title": "Each order appears once",
          "status": "pass",
          "detail": "99,441 order rows and 99,441 distinct orders."
        },
        {
          "id": "revenue_reconciles",
          "title": "Customer spend adds up to delivered revenue",
          "status": "pass",
          "detail": "Customer spend in the segmentation snapshot totals 15,422,461.77 BRL; delivered revenue is 15,422,461.77 BRL."
        },
        {
          "id": "segmentation_single_snapshot",
          "title": "The segmentation snapshot has a single date",
          "status": "pass",
          "detail": "1 snapshot date(s) in the segmentation snapshot."
        },
        {
          "id": "segmentation_customers_in_summary",
          "title": "Every segmented customer is in the customer summary",
          "status": "pass",
          "detail": "0 segmented customers have no row in the customer summary."
        },
        {
          "id": "features_no_duplicates",
          "title": "Repeat-purchase features have one row per customer per snapshot",
          "status": "pass",
          "detail": "0 customer and snapshot combinations appear more than once."
        },
        {
          "id": "customers_without_summary_row",
          "title": "Customers with orders but no customer summary row",
          "status": "info",
          "detail": "1,106 customers with orders have no row in the customer summary, so their customer pages report 'not found'."
        }
      ],
      "summary": {
        "pass": 5,
        "info": 1,
        "fail": 0
      }
    }
  },
  "freshness": {
    "status": "available",
    "data": {
      "recorded": true,
      "recorded_at": "2026-12-13T17:27:04.039702+00:00",
      "note": "Recorded for data loaded earlier; the original load time was not captured",
      "recorded_figures": {
        "orders": 99441,
        "customer_summary_rows": 94990,
        "segmentation_rows": 93358,
        "feature_rows": 310870,
        "delivered_revenue": 15422461.77,
        "segmentation_snapshot_date": "2018-09-01",
        "last_feature_snapshot": "2018-03-01"
      },
      "matches_current_data": true,
      "differences": [],
      "explanation": "This is the time the pipeline's refresh step was last recorded, with a short note written then. The row counts and delivered revenue recorded at that time match the current data. A change that leaves those figures unchanged would not show up here."
    }
  },
  "notes": [
    "Each panel reports its own status. A panel that fails shows 'unavailable' and the rest of the response is still valid.",
    "No uploads are accepted or stored, so there is no upload history."
  ]
}
```

### GET /api/analytics/retention-summary/

One row per RFM segment with the number of customers, how many of them have repeat-purchase scores (`coverage_pct`) and the median and mean score and mean percentile for both models. The segments treated as needing attention (`needs_attention`) are chosen by a project rule, not by a model. The segments and the scores come from different snapshot dates, so read the `notes` before using the table: it shows how earlier scores line up with later segments, not the risk profile of a segment today.

**Query parameters:** none.

**Example:** Retention summary, `GET /api/analytics/retention-summary/`

```json
{
  "rfm": {
    "snapshot_date": "2018-09-01",
    "customers": 93358,
    "frequency_definition": "distinct purchase days"
  },
  "scores": {
    "snapshot_date": "2018-03-01",
    "customers_scored": 56630,
    "snapshot_in_training_data": true,
    "in_sample_warning": "The production models were fitted on this snapshot, so these scores are in-sample and say nothing about how well the models predict new customers.",
    "models": {
      "logistic": "Logistic Regression (reference model)",
      "lightgbm": "LightGBM (challenger model)"
    },
    "note": "Scores rank customers by estimated likelihood of buying again. They are not calibrated probabilities and not guarantees. Percentile is the rank within this snapshot (100 = highest score)."
  },
  "coverage": {
    "segmented_customers": 93358,
    "with_scores": 55539,
    "scored_not_in_segmentation": 1091
  },
  "attention_rule": "Segments treated as needing attention are chosen by a rule for this project, not by a model: At-risk customers: Customers with two or more purchase days whose last purchase was long ago (recency score 1 or 2). Lapsed high-value: Customers with a single purchase day and a high spend (monetary score 4 or 5) whose last purchase was not recent (recency score 1 to 3).",
  "segments": [
    {
      "segment": "Champions",
      "needs_attention": false,
      "attention_description": null,
      "customers": 890,
      "customers_with_scores": 542,
      "coverage_pct": 60.9,
      "logistic": {
        "median_score": 0.012785,
        "mean_score": 0.026813,
        "mean_percentile": 61.2
      },
      "lightgbm": {
        "median_score": 0.013505,
        "mean_score": 0.02265,
        "mean_percentile": 63.3
      }
    },
    {
      "segment": "Loyal customers",
      "needs_attention": false,
      "attention_description": null,
      "customers": 560,
      "customers_with_scores": 480,
      "coverage_pct": 85.71,
      "logistic": {
        "median_score": 0.050992,
        "mean_score": 0.0604,
        "mean_percentile": 90.96
      },
      "lightgbm": {
        "median_score": 0.045681,
        "mean_score": 0.047447,
        "mean_percentile": 90.24
      }
    },
    {
      "segment": "At-risk customers",
      "needs_attention": true,
      "attention_description": "Customers with two or more purchase days whose last purchase was long ago (recency score 1 or 2).",
      "customers": 565,
      "customers_with_scores": 565,
      "coverage_pct": 100.0,
      "logistic": {
        "median_score": 0.039604,
        "mean_score": 0.046563,
        "mean_percentile": 98.26
      },
      "lightgbm": {
        "median_score": 0.041092,
        "mean_score": 0.044512,
        "mean_percentile": 98.27
      }
    },
    {
      "segment": "Potential loyalists",
      "needs_attention": false,
      "attention_description": null,
      "customers": 14606,
      "customers_with_scores": 5,
      "coverage_pct": 0.03,
      "logistic": {
        "median_score": 0.005969,
        "mean_score": 0.006202,
        "mean_percentile": 2.71
      },
      "lightgbm": {
        "median_score": 0.010256,
        "mean_score": 0.009373,
        "mean_percentile": 18.78
      }
    },
    {
      "segment": "New customers",
      "needs_attention": false,
      "attention_description": null,
      "customers": 21884,
      "customers_with_scores": 7,
      "coverage_pct": 0.03,
      "logistic": {
        "median_score": 0.00702,
        "mean_score": 0.016758,
        "mean_percentile": 30.09
      },
      "lightgbm": {
        "median_score": 0.009673,
        "mean_score": 0.011702,
        "mean_percentile": 37.27
      }
    },
    {
      "segment": "Lapsed high-value",
      "needs_attention": true,
      "attention_description": "Customers with a single purchase day and a high spend (monetary score 4 or 5) whose last purchase was not recent (recency score 1 to 3).",
      "customers": 21087,
      "customers_with_scores": 20719,
      "coverage_pct": 98.25,
      "logistic": {
        "median_score": 0.011187,
        "mean_score": 0.011958,
        "mean_percentile": 46.4
      },
      "lightgbm": {
        "median_score": 0.012143,
        "mean_score": 0.01257,
        "mean_percentile": 49.79
      }
    },
    {
      "segment": "Low-value or inactive",
      "needs_attention": false,
      "attention_description": null,
      "customers": 33766,
      "customers_with_scores": 33221,
      "coverage_pct": 98.39,
      "logistic": {
        "median_score": 0.011815,
        "mean_score": 0.012418,
        "mean_percentile": 51.91
      },
      "lightgbm": {
        "median_score": 0.01208,
        "mean_score": 0.012396,
        "mean_percentile": 49.31
      }
    }
  ],
  "notes": [
    "RFM segments are as of 2018-09-01; repeat-purchase scores are as of 2018-03-01. The 180 days after 2018-03-01 had already passed by 2018-09-01, so a customer's segment partly reflects purchases made after the scores were computed. Read this table as how earlier scores line up with later segments, not as the risk profile of a segment today.",
    "Only customers who had ordered before the score date have scores. Coverage shows how many customers of each segment that is; a segment with low coverage is described by few customers.",
    "Scores rank customers and are not probabilities, so an average score is not an average chance of buying again. Medians and average percentiles are shown because a few very high scores pull averages up. Percentile is the rank within the score snapshot (100 = highest score).",
    "Segments treated as needing attention are chosen by a rule for this project, not by a model: At-risk customers: Customers with two or more purchase days whose last purchase was long ago (recency score 1 or 2). Lapsed high-value: Customers with a single purchase day and a high spend (monetary score 4 or 5) whose last purchase was not recent (recency score 1 to 3).",
    "The production models were fitted on this snapshot, so these scores are in-sample and say nothing about how well the models predict new customers."
  ]
}
```

### GET /api/analytics/exports/

Lists the CSV downloads. Each one is at `/api/analytics/exports/{key}.csv` and contains the same data as the matching list endpoint, without pagination, with the same filters and sort orders (the filters of each download are listed here). A download returns `text/csv` with a header row, and an empty cell means the value is missing. A file above `max_rows` is refused with the error code `export_too_large`; narrow it with the filters. Downloads have a stricter rate limit than other endpoints. Each download has `notes` that carry the same caveats as the page it matches.

**Query parameters:** none.

**Example:** List of exports, `GET /api/analytics/exports/`

```json
{
  "max_rows": 100000,
  "exports": [
    {
      "key": "customers",
      "title": "Customers",
      "description": "Olist customers from the customer summary, with the same filters and sort orders as the customer list.",
      "path": "/api/analytics/exports/customers.csv",
      "filters": [
        {
          "name": "min_orders",
          "type": "whole number (minimum 1)",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "max_recency_days",
          "type": "whole number (minimum 0)",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "ordering",
          "type": "one of the allowed values",
          "allowed": [
            "customer_unique_id",
            "monetary",
            "order_count",
            "recency_days",
            "-customer_unique_id",
            "-monetary",
            "-order_count",
            "-recency_days"
          ],
          "required": false,
          "default": "customer_unique_id"
        }
      ],
      "columns": [
        {
          "name": "customer_unique_id",
          "description": "Customer ID: 32 lowercase hexadecimal characters. Open this column as text in a spreadsheet."
        },
        {
          "name": "first_order_date",
          "description": "Date of the customer's first order (YYYY-MM-DD)."
        },
        {
          "name": "last_order_date",
          "description": "Date of the customer's last order (YYYY-MM-DD)."
        },
        {
          "name": "order_count",
          "description": "Number of orders. Several orders placed on one day count separately."
        },
        {
          "name": "total_spent_brl",
          "description": "Total spent, as recorded in the customer summary, in Brazilian real (BRL)."
        },
        {
          "name": "avg_order_value_brl",
          "description": "Average value of an order, in BRL."
        },
        {
          "name": "avg_review_score",
          "description": "Average review score, from 1 to 5."
        },
        {
          "name": "days_since_last_order",
          "description": "Days from the last order to the dataset's reference date."
        }
      ],
      "notes": [
        "Customers who have orders but no row in the customer summary are not in this file.",
        "The customer summary's late-delivery rate is left out until its definition is documented."
      ]
    },
    {
      "key": "rfm-segments",
      "title": "RFM segments",
      "description": "Each customer's RFM scores and segment, with the same filter and sort orders as the RFM list.",
      "path": "/api/analytics/exports/rfm-segments.csv",
      "filters": [
        {
          "name": "segment",
          "type": "one of the allowed values",
          "allowed": [
            "Champions",
            "Loyal customers",
            "At-risk customers",
            "Potential loyalists",
            "New customers",
            "Lapsed high-value",
            "Low-value or inactive"
          ],
          "required": false,
          "default": null
        },
        {
          "name": "ordering",
          "type": "one of the allowed values",
          "allowed": [
            "customer_unique_id",
            "monetary",
            "-monetary",
            "recency_days",
            "-recency_days",
            "purchase_days",
            "-purchase_days"
          ],
          "required": false,
          "default": "customer_unique_id"
        }
      ],
      "columns": [
        {
          "name": "customer_unique_id",
          "description": "Customer ID (open as text in a spreadsheet)."
        },
        {
          "name": "segment",
          "description": "RFM segment, one of seven rule-based groups."
        },
        {
          "name": "r_score",
          "description": "Recency score from 1 to 5 (5 = most recent)."
        },
        {
          "name": "f_score",
          "description": "Frequency score from 1 to 5 (5 = most purchase days)."
        },
        {
          "name": "m_score",
          "description": "Monetary score from 1 to 5 (5 = highest spend)."
        },
        {
          "name": "days_since_last_order",
          "description": "Days from the last order to snapshot_date."
        },
        {
          "name": "purchase_days",
          "description": "Number of distinct days with an order. Several orders on one day count once."
        },
        {
          "name": "total_spent_brl",
          "description": "Payment total of the customer's delivered orders, in BRL."
        },
        {
          "name": "snapshot_date",
          "description": "The date the segmentation refers to (YYYY-MM-DD)."
        }
      ],
      "notes": [
        "Customers without a delivered order are not in the segmentation snapshot, so they are not in this file.",
        "Purchase days count distinct days with an order. Several orders on one day count once."
      ]
    },
    {
      "key": "kmeans-clusters",
      "title": "K-Means clusters",
      "description": "Each customer's K-Means cluster, with the same filter as the cluster list.",
      "path": "/api/analytics/exports/kmeans-clusters.csv",
      "filters": [
        {
          "name": "segment",
          "type": "one of the allowed values",
          "allowed": [
            "Recent, small basket",
            "Older, low spend",
            "Poor delivery experience",
            "High-spend, high-freight"
          ],
          "required": false,
          "default": null
        }
      ],
      "columns": [
        {
          "name": "customer_unique_id",
          "description": "Customer ID (open as text in a spreadsheet)."
        },
        {
          "name": "cluster",
          "description": "Cluster number."
        },
        {
          "name": "segment",
          "description": "Cluster name, describing the cluster's averages."
        },
        {
          "name": "days_since_last_order",
          "description": "Days from the last order to snapshot_date."
        },
        {
          "name": "purchase_days",
          "description": "Number of distinct days with an order."
        },
        {
          "name": "total_spent_brl",
          "description": "Payment total of the customer's delivered orders, in BRL."
        },
        {
          "name": "avg_review_score",
          "description": "Average review score, from 1 to 5. Empty when missing."
        },
        {
          "name": "avg_delivery_days",
          "description": "Average days from purchase to delivery. Empty when missing."
        },
        {
          "name": "avg_freight_brl",
          "description": "Average freight cost per order, in BRL."
        },
        {
          "name": "input_filled_in",
          "description": "true when a missing review score or delivery time was filled with the median before the cluster was assigned."
        },
        {
          "name": "snapshot_date",
          "description": "The date the clustering refers to (YYYY-MM-DD)."
        }
      ],
      "notes": [
        "Clusters are descriptive groups named from each cluster's averages. They are not ranked and do not predict behaviour.",
        "Empty review score or delivery cells are original missing values; input_filled_in marks the rows where the model filled them with the median.",
        "Customers without a delivered order are not included."
      ]
    },
    {
      "key": "repeat-purchase",
      "title": "Repeat-purchase scores: Logistic Regression (reference model)",
      "description": "The reference model's stored scores for one snapshot, with the same filters as the scores list.",
      "path": "/api/analytics/exports/repeat-purchase.csv",
      "filters": [
        {
          "name": "snapshot",
          "type": "date, YYYY-MM-DD",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "customer_id",
          "type": "text matching ^[0-9a-f]{32}$",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "ordering",
          "type": "one of the allowed values",
          "allowed": [
            "-score",
            "score",
            "customer_unique_id"
          ],
          "required": false,
          "default": "-score"
        }
      ],
      "columns": [
        {
          "name": "customer_unique_id",
          "description": "Customer ID (open as text in a spreadsheet)."
        },
        {
          "name": "score",
          "description": "Ranking score. Higher means a higher rank. Not a probability."
        },
        {
          "name": "percentile",
          "description": "Rank within the snapshot, where 100 is the highest score."
        },
        {
          "name": "model",
          "description": "Which model produced the score."
        },
        {
          "name": "snapshot_date",
          "description": "The date the scores refer to (YYYY-MM-DD)."
        },
        {
          "name": "snapshot_in_training_data",
          "description": "true when the model was fitted on this snapshot (in-sample scores)."
        }
      ],
      "notes": [
        "score ranks customers. It is not a probability or a percentage chance.",
        "percentile is the rank within the snapshot (100 = highest score).",
        "snapshot_in_training_data is true when the model was fitted on this snapshot, so the scores are in-sample.",
        "Scores are as of snapshot_date and describe the 180 days after it."
      ]
    },
    {
      "key": "repeat-purchase-challenger",
      "title": "Repeat-purchase scores: LightGBM (challenger model)",
      "description": "The challenger model's stored scores for one snapshot. The challenger has not been promoted.",
      "path": "/api/analytics/exports/repeat-purchase-challenger.csv",
      "filters": [
        {
          "name": "snapshot",
          "type": "date, YYYY-MM-DD",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "customer_id",
          "type": "text matching ^[0-9a-f]{32}$",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "ordering",
          "type": "one of the allowed values",
          "allowed": [
            "-score",
            "score",
            "customer_unique_id"
          ],
          "required": false,
          "default": "-score"
        }
      ],
      "columns": [
        {
          "name": "customer_unique_id",
          "description": "Customer ID (open as text in a spreadsheet)."
        },
        {
          "name": "score",
          "description": "Ranking score. Higher means a higher rank. Not a probability."
        },
        {
          "name": "percentile",
          "description": "Rank within the snapshot, where 100 is the highest score."
        },
        {
          "name": "model",
          "description": "Which model produced the score."
        },
        {
          "name": "snapshot_date",
          "description": "The date the scores refer to (YYYY-MM-DD)."
        },
        {
          "name": "snapshot_in_training_data",
          "description": "true when the model was fitted on this snapshot (in-sample scores)."
        }
      ],
      "notes": [
        "score ranks customers. It is not a probability or a percentage chance.",
        "percentile is the rank within the snapshot (100 = highest score).",
        "snapshot_in_training_data is true when the model was fitted on this snapshot, so the scores are in-sample.",
        "Scores are as of snapshot_date and describe the 180 days after it."
      ]
    },
    {
      "key": "repeat-purchase-compare",
      "title": "Repeat-purchase scores: both models",
      "description": "Both models' stored scores side by side for one snapshot.",
      "path": "/api/analytics/exports/repeat-purchase-compare.csv",
      "filters": [
        {
          "name": "snapshot",
          "type": "date, YYYY-MM-DD",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "customer_id",
          "type": "text matching ^[0-9a-f]{32}$",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "ordering",
          "type": "one of the allowed values",
          "allowed": [
            "-logistic_score",
            "logistic_score",
            "-lightgbm_score",
            "lightgbm_score",
            "customer_unique_id"
          ],
          "required": false,
          "default": "-logistic_score"
        }
      ],
      "columns": [
        {
          "name": "customer_unique_id",
          "description": "Customer ID (open as text in a spreadsheet)."
        },
        {
          "name": "logistic_score",
          "description": "Logistic Regression (reference model) ranking score. Not a probability."
        },
        {
          "name": "logistic_percentile",
          "description": "Logistic Regression rank within the snapshot (100 = highest)."
        },
        {
          "name": "lightgbm_score",
          "description": "LightGBM (challenger model) ranking score. Not a probability."
        },
        {
          "name": "lightgbm_percentile",
          "description": "LightGBM rank within the snapshot (100 = highest)."
        },
        {
          "name": "snapshot_date",
          "description": "The date the scores refer to (YYYY-MM-DD)."
        },
        {
          "name": "snapshot_in_training_data",
          "description": "true when the models were fitted on this snapshot (in-sample scores)."
        }
      ],
      "notes": [
        "score ranks customers. It is not a probability or a percentage chance.",
        "percentile is the rank within the snapshot (100 = highest score).",
        "snapshot_in_training_data is true when the model was fitted on this snapshot, so the scores are in-sample.",
        "Scores are as of snapshot_date and describe the 180 days after it."
      ]
    },
    {
      "key": "clv",
      "title": "Customer lifetime value (Online Retail II)",
      "description": "Customer lifetime value from the separate Online Retail II dataset, with the same filters and sort orders as the CLV list.",
      "path": "/api/analytics/exports/clv.csv",
      "filters": [
        {
          "name": "tier",
          "type": "one of the allowed values",
          "allowed": [
            "Top 10%",
            "Next 40%",
            "Bottom 50%"
          ],
          "required": false,
          "default": null
        },
        {
          "name": "customer_id",
          "type": "whole number (minimum 1)",
          "allowed": null,
          "required": false,
          "default": null
        },
        {
          "name": "ordering",
          "type": "one of the allowed values",
          "allowed": [
            "-clv_12m",
            "clv_12m",
            "-clv_6m",
            "clv_6m",
            "-historical_revenue",
            "historical_revenue",
            "-p_alive",
            "p_alive",
            "customer_id",
            "-customer_id"
          ],
          "required": false,
          "default": "-clv_12m"
        }
      ],
      "columns": [
        {
          "name": "customer_id",
          "description": "Online Retail II customer number. It cannot be linked to the Olist customers."
        },
        {
          "name": "tier",
          "description": "Top 10%, Next 40% or Bottom 50% of customers by 12-month CLV."
        },
        {
          "name": "clv_6m_gbp",
          "description": "Expected revenue over the next 180 days (the validated horizon), in pounds sterling."
        },
        {
          "name": "clv_12m_gbp",
          "description": "Expected revenue over 360 days, in pounds sterling. An extrapolation beyond the validated 180 days."
        },
        {
          "name": "expected_order_value_gbp",
          "description": "Expected value of one order, in pounds sterling."
        },
        {
          "name": "spend_basis",
          "description": "own_repeat_average, or estimated_from_first_purchase for customers with no repeat purchase."
        },
        {
          "name": "probability_still_active",
          "description": "The model's estimate, between 0 and 1, that the customer has not stopped buying."
        },
        {
          "name": "repeat_purchase_days",
          "description": "Repeat purchase days (the first purchase is not counted)."
        },
        {
          "name": "days_since_last_purchase",
          "description": "Days since the customer's last purchase."
        },
        {
          "name": "customer_age_days",
          "description": "Days from the first purchase to the end of the data."
        },
        {
          "name": "first_order_value_gbp",
          "description": "Value of the first purchase, in pounds sterling."
        },
        {
          "name": "historical_revenue_gbp",
          "description": "Total revenue from the customer so far, in pounds sterling."
        }
      ],
      "notes": [
        "A separate dataset (Online Retail II, a UK retailer). Its customers cannot be linked to the Olist customers.",
        "Amounts are expected revenue, not profit. They are in pounds sterling (GBP), as stated in the dataset documentation.",
        "clv_6m_gbp covers 180 days, the validated horizon. clv_12m_gbp covers 360 days and is an extrapolation.",
        "spend_basis says whether expected_order_value_gbp comes from the customer's own repeat purchases or is estimated from the first purchase."
      ]
    }
  ],
  "notes": [
    "A download contains the same data as the matching list, without pagination. Filters and sort orders work the same way.",
    "Files are UTF-8 comma-separated text with a header row. An empty cell means the value is missing; it is never zero.",
    "Text that starts with = + - or @ is written with a leading apostrophe so spreadsheets do not run it as a formula. Numbers are written as numbers.",
    "A file with more than 100,000 rows is refused (error code export_too_large). Narrow it with the filters.",
    "Files are built when you ask for them. Nothing is stored.",
    "Amounts in the Olist files are in Brazilian real (_brl). The CLV file uses a separate dataset and amounts in pounds sterling (_gbp). Never add the two together."
  ]
}
```
