// Checks the live customer endpoints against the fields the TypeScript types rely on.
// Usage:  node scripts/check-customers-contract.mjs
//         API_BASE=http://localhost:5173 node scripts/check-customers-contract.mjs   (through the Vite proxy)
const BASE = process.env.API_BASE ?? 'http://127.0.0.1:8002'
const SAME_DAY = 'da122df9eeddfedc1dc1f5349a1a690c' // 2 orders on 1 purchase day; in every snapshot
const OUTSIDE = '001ae44fa04911a9e9577356dce6c63c' // has a profile but is not in the segmentation snapshot

const failures = []
const check = (condition, message) => {
  if (!condition) failures.push(message)
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isStr = (v) => typeof v === 'string'
const isNumOrNull = (v) => v === null || isNum(v)
const isStrOrNull = (v) => v === null || isStr(v)
const isBoolOrNull = (v) => v === null || typeof v === 'boolean'
const STATUSES = ['available', 'not_in_snapshot', 'unavailable']

async function get(path) {
  const response = await fetch(BASE + path)
  return { status: response.status, body: await response.json() }
}

function checkProfile(label, p) {
  check(p && isStr(p.customer_unique_id) && /^[0-9a-f]{32}$/.test(p.customer_unique_id), `${label}: customer_unique_id`)
  for (const key of ['order_count', 'monetary', 'avg_order_value', 'avg_review_score', 'late_delivery_rate', 'recency_days']) {
    check(isNumOrNull(p?.[key]), `${label}: ${key} must be a number or null`)
  }
  for (const key of ['first_order_date', 'last_order_date']) {
    check(isStrOrNull(p?.[key]), `${label}: ${key} must be a string or null`)
  }
}

// ---- list
const list = await get('/api/customers/?limit=5&ordering=-order_count')
check(list.status === 200, `list: HTTP ${list.status}`)
const body = list.body
check(isNum(body.count) && body.limit === 5 && body.offset === 0, 'list: count/limit/offset')
check(Array.isArray(body.results) && body.results.length === 5, 'list: results must have 5 rows')
for (const row of body.results ?? []) checkProfile(`list row ${row.customer_unique_id}`, row)
const counts = (body.results ?? []).map((r) => r.order_count)
check(counts.every((c, i) => i === 0 || counts[i - 1] >= c), 'list: -order_count is not descending')

// ---- detail
function checkDetail(label, d) {
  check(isStr(d.customer_unique_id), `${label}: customer_unique_id`)
  checkProfile(`${label} profile`, d.profile)
  for (const key of ['rfm_status', 'kmeans_status', 'predictions_status']) {
    check(STATUSES.includes(d[key]), `${label}: ${key} is "${d[key]}"`)
  }
  for (const [section, status] of [['rfm', 'rfm_status'], ['kmeans', 'kmeans_status'], ['predictions', 'predictions_status']]) {
    if (d[status] === 'available') check(d[section] && typeof d[section] === 'object', `${label}: ${section} must be an object when available`)
    else check(d[section] === null, `${label}: ${section} must be null when ${d[status]}`)
  }
  if (d.rfm) {
    for (const key of ['recency_days', 'purchase_days', 'monetary', 'r_score', 'f_score', 'm_score']) check(isNum(d.rfm[key]), `${label}: rfm.${key}`)
    check(isStr(d.rfm.segment), `${label}: rfm.segment`)
  }
  if (d.kmeans) {
    for (const key of ['cluster', 'recency_days', 'purchase_days', 'monetary', 'avg_freight']) check(isNum(d.kmeans[key]), `${label}: kmeans.${key}`)
    for (const key of ['avg_review_score', 'avg_delivery_days']) check(isNumOrNull(d.kmeans[key]), `${label}: kmeans.${key}`)
    check(isStr(d.kmeans.segment) && typeof d.kmeans.has_imputed_inputs === 'boolean', `${label}: kmeans.segment/has_imputed_inputs`)
  }
  if (d.predictions) {
    for (const key of ['logistic_score', 'logistic_percentile', 'lightgbm_score', 'lightgbm_percentile']) check(isNum(d.predictions[key]), `${label}: predictions.${key}`)
    check(isStr(d.predictions.snapshot_date) && isStr(d.predictions.note) && typeof d.predictions.snapshot_in_training_data === 'boolean', `${label}: predictions text/flag fields`)
  }
  if (d.segmentation_inputs) {
    const s = d.segmentation_inputs
    for (const key of ['recency_days', 'purchase_days', 'n_orders', 'monetary', 'avg_review_score', 'avg_delivery_days', 'avg_freight']) check(isNumOrNull(s[key]), `${label}: segmentation_inputs.${key}`)
    check(isStrOrNull(s.snapshot_date), `${label}: segmentation_inputs.snapshot_date`)
  }
  check(Array.isArray(d.recent_orders) && d.recent_orders.length <= 10, `${label}: recent_orders must be an array of at most 10`)
  for (const o of d.recent_orders ?? []) {
    check(isStr(o.order_id), `${label}: order_id`)
    for (const key of ['order_status']) check(isStrOrNull(o[key]), `${label}: order ${key}`)
    for (const key of ['purchased_at', 'delivered_at']) check(o[key] === null || /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/.test(o[key]), `${label}: order ${key} format`)
    for (const key of ['items', 'items_total', 'freight_total', 'payment_total', 'review_score']) check(isNumOrNull(o[key]), `${label}: order ${key}`)
    check(isBoolOrNull(o.delivered_late), `${label}: order delivered_late`)
  }
}

const sameDay = await get(`/api/customers/${SAME_DAY}/`)
check(sameDay.status === 200, `same-day customer: HTTP ${sameDay.status}`)
checkDetail('same-day customer', sameDay.body)
check(sameDay.body.profile?.order_count === 2, 'same-day customer: order_count should be 2')
check(sameDay.body.segmentation_inputs?.purchase_days === 1, 'same-day customer: purchase_days should be 1')
for (const key of ['rfm_status', 'kmeans_status', 'predictions_status']) check(sameDay.body[key] === 'available', `same-day customer: ${key} should be available`)

const outside = await get(`/api/customers/${OUTSIDE}/`)
check(outside.status === 200, `outside customer: HTTP ${outside.status}`)
checkDetail('outside customer', outside.body)
check(outside.body.rfm_status === 'not_in_snapshot' && outside.body.kmeans_status === 'not_in_snapshot', 'outside customer: rfm/kmeans should be not_in_snapshot')
check(outside.body.segmentation_inputs === null, 'outside customer: segmentation_inputs should be null')

const unknown = await get('/api/customers/00000000000000000000000000000000/')
check(unknown.status === 404 && unknown.body.code === 'not_found' && isStr(unknown.body.detail), 'unknown customer: expected 404 with {detail, code: not_found}')

if (failures.length > 0) {
  console.error(`CONTRACT CHECK FAILED (${failures.length}):`)
  for (const f of failures) console.error(' -', f)
  process.exit(1)
}
console.log(`customers contract OK against ${BASE}: list of ${body.count} customers, 2 detail shapes, 404 shape`)
