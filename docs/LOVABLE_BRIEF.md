# Brief for the frontend (Lovable)

Build a read-only dashboard on top of the Customer Value Intelligence API. Paste this brief together with
`API_REFERENCE.md`, which has every endpoint, its parameters and a real example response. Do not invent
endpoints, fields or numbers: show what the API returns.

## Configuration
- Keep the API base URL in one place (a single constant or environment setting). Never hard-code it elsewhere.
- Every endpoint is a `GET` that returns JSON and needs no login.

## Suggested pages
1. **Overview**: `/api/analytics/overview/` (panels: olist, repeat_behaviour, segmentation, predictions, clv).
2. **Insights**: `/api/analytics/customer-insights/`. Show each insight's `statement`, a chart of its `data`, and its `caveat`.
3. **Customers**: `/api/customers/` (paginated table) linking to `/api/customers/{customer_unique_id}/`.
4. **Segments**: RFM and K-Means summaries, with a list per segment (`?segment=`).
5. **Repeat-purchase scores**: the reference model, the challenger and the comparison, plus `/api/predictions/models/`.
6. **Customer lifetime value**: `/api/clv/` and `/api/clv/summary/`, presented as a separate dataset.

## Rules the interface must follow
- **Errors.** Every error is `{"detail", "code"}`. Show `detail`, branch on `code`. A 429 includes a `Retry-After`
  header: wait that long. Validation errors add `errors` per parameter.
- **Statuses.** A section with a `status` field is `available`, `not_in_snapshot` or `unavailable`. `not_in_snapshot`
  is a normal gap ("no data for this customer in this snapshot"); `unavailable` is a failure (show a retry message).
  The overview returns HTTP 200 even when one panel is unavailable, so check each panel.
- **Nulls.** Any field can be `null`. Show "n/a", never zero.
- **Pagination.** Use `count`, `limit` and `offset` from the response. Do not assume the page size.
- **Repeat-purchase scores are rankings, not probabilities.** Show `percentile` as the main figure and do not display a
  score as a percentage chance. Display the `note`. When `metadata.snapshot_in_training_data` is true, show the
  `in_sample_warning` prominently: those scores are in-sample.
- **Models.** Logistic Regression is the reference model; LightGBM is the challenger and has not been promoted.
  Show both labels. Show the performance figures from `/api/predictions/models/` exactly as returned, with all
  caveats. Never compute, round up or invent performance figures in the frontend.
- **Two datasets, never mixed.** Olist (a Brazilian marketplace) amounts are in BRL. The CLV page uses Online Retail II
  (a UK retailer, GBP per the dataset documentation). Their customers cannot be linked, so never put CLV on an Olist
  customer page and never add CLV and Olist figures together. Label the dataset and the currency wherever amounts appear.
- **CLV is revenue, not profit.** The 6-month figure covers the validated 180 days; the 12-month figure is an
  extrapolation and should say so. CLV is heavily skewed, so show medians next to means.
- **Frequency.** `order_count` counts orders; `purchase_days` counts distinct purchase days. Do not treat them as the
  same measure.
- **Use the API's own text** (`statement`, `caveat`, `note`, `measure`, the `metadata` blocks) instead of writing your own
  descriptions of the data.
- **Attribution.** Credit both datasets (Olist and Online Retail II) in the footer and follow each licence. Check the
  exact licence terms before publishing.
