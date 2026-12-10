// Checks the live API responses against the fields the TypeScript types rely on.
// Usage:  node scripts/check-contract.mjs            (talks to the API directly)
//         API_BASE=http://localhost:5173 node scripts/check-contract.mjs   (through the Vite proxy)
const BASE = process.env.API_BASE ?? 'http://127.0.0.1:8002'
const failures = []
const check = (condition, message) => {
  if (!condition) failures.push(message)
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isStr = (v) => typeof v === 'string'
const isNumOrNull = (v) => v === null || isNum(v)

async function get(path) {
  const response = await fetch(BASE + path)
  if (!response.ok) throw new Error(`${path} returned HTTP ${response.status}`)
  return response.json()
}

const overview = await get('/api/analytics/overview/')
for (const name of ['olist', 'repeat_behaviour', 'segmentation', 'predictions', 'clv']) {
  const panel = overview[name]
  check(panel && ['available', 'unavailable'].includes(panel.status), `overview.${name}.status`)
}

const olist = overview.olist?.data
check(olist, 'overview.olist.data is missing')
if (olist) {
  for (const key of ['customers', 'orders', 'delivered_orders', 'delivered_share_pct', 'delivered_revenue', 'avg_delivered_order_value']) {
    check(isNum(olist[key]), `olist.${key} must be a number`)
  }
  for (const key of ['avg_review_score_delivered', 'late_delivery_rate_pct']) {
    check(isNumOrNull(olist[key]), `olist.${key} must be a number or null`)
  }
  for (const key of ['dataset', 'currency', 'revenue_definition', 'period_note']) {
    check(isStr(olist[key]), `olist.${key} must be a string`)
  }
  check(isStr(olist.period?.first_order) && isStr(olist.period?.last_order), 'olist.period.first_order/last_order')
}

const repeat = overview.repeat_behaviour?.data
check(repeat, 'overview.repeat_behaviour.data is missing')
if (repeat) {
  for (const key of ['customers', 'with_2plus_orders', 'with_2plus_purchase_days', 'multi_order_same_day_only', 'pct_2plus_orders', 'pct_2plus_purchase_days']) {
    check(isNum(repeat[key]), `repeat_behaviour.${key} must be a number`)
  }
  check(repeat.pct_2plus_purchase_days <= 100, 'pct_2plus_purchase_days looks like a fraction, not a percentage')
}

const seg = overview.segmentation?.data
check(seg, 'overview.segmentation.data is missing')
if (seg) {
  check(isStr(seg.scope), 'segmentation.scope')
  check(isStr(seg.rfm?.snapshot_date) && isNum(seg.rfm?.customers_scored) && isStr(seg.rfm?.frequency_definition), 'segmentation.rfm header fields')
  check(Array.isArray(seg.rfm?.segments) && seg.rfm.segments.length > 0, 'segmentation.rfm.segments must be a non-empty array')
  for (const s of seg.rfm?.segments ?? []) {
    check(isStr(s.segment) && isNum(s.customers), `rfm segment ${s.segment}: segment/customers`)
    for (const key of ['pct_customers', 'pct_value', 'total_value']) check(isNumOrNull(s[key]), `rfm segment ${s.segment}: ${key}`)
  }
  check(isStr(seg.kmeans?.snapshot_date) && isNum(seg.kmeans?.customers_scored) && isStr(seg.kmeans?.note), 'segmentation.kmeans header fields')
  check(Array.isArray(seg.kmeans?.clusters) && seg.kmeans.clusters.length > 0, 'segmentation.kmeans.clusters must be a non-empty array')
  for (const c of seg.kmeans?.clusters ?? []) {
    check(isStr(c.segment) && isNum(c.cluster) && isNum(c.customers), `kmeans cluster ${c.cluster}: cluster/segment/customers`)
    for (const key of ['pct_customers', 'pct_value', 'total_value']) check(isNum(c[key]), `kmeans cluster ${c.cluster}: ${key}`)
  }
}

const insights = await get('/api/analytics/customer-insights/')
check(Array.isArray(insights.insights), 'insights must be an array')
const trend = (insights.insights ?? []).find((i) => i.id === 'monthly_trend')
check(trend, 'monthly_trend insight is missing')
if (trend) {
  check(trend.status === 'available', 'monthly_trend is unavailable')
  check(isStr(trend.statement) && isStr(trend.caveat), 'monthly_trend statement/caveat')
  const months = trend.data?.months
  check(Array.isArray(months) && months.length > 0, 'monthly_trend.data.months must be a non-empty array')
  check(isNum(trend.data?.min_orders_for_complete_month), 'monthly_trend.data.min_orders_for_complete_month')
  for (const m of months ?? []) {
    check(/^\d{4}-\d{2}$/.test(m.month), `month label ${m.month}`)
    check(isNum(m.orders) && isNum(m.delivered_orders) && isNum(m.delivered_revenue), `month ${m.month}: numeric fields`)
    check(typeof m.complete_month === 'boolean', `month ${m.month}: complete_month`)
  }
  const labels = (months ?? []).map((m) => m.month)
  check(labels.every((label, i) => i === 0 || labels[i - 1] < label), 'months are not in ascending order')
}

if (failures.length > 0) {
  console.error(`CONTRACT CHECK FAILED (${failures.length}):`)
  for (const f of failures) console.error(' -', f)
  process.exit(1)
}
console.log(`contract OK against ${BASE}: ${overview.segmentation.data.rfm.segments.length} RFM segments, ${overview.segmentation.data.kmeans.clusters.length} clusters, ${trend.data.months.length} months`)
