// Checks the live segmentation endpoints against the fields the TypeScript types rely on, and that
// the summaries and the filtered lists agree with each other.
// Usage:  node scripts/check-segmentation-contract.mjs
//         API_BASE=http://localhost:5173 node scripts/check-segmentation-contract.mjs   (through the Vite proxy)
const BASE = process.env.API_BASE ?? 'http://127.0.0.1:8002'
const failures = []
const check = (condition, message) => {
  if (!condition) failures.push(message)
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isStr = (v) => typeof v === 'string'
const isNumOrNull = (v) => v === null || isNum(v)
const ID = /^[0-9a-f]{32}$/

async function get(path) {
  const response = await fetch(BASE + path)
  return { status: response.status, body: await response.json() }
}

function checkMeta(label, m) {
  check(isStr(m.snapshot_date) && isNum(m.customers_scored) && isStr(m.note), `${label}: snapshot_date/customers_scored/note`)
}

// ---------------- RFM
const rfmSummary = await get('/api/segmentation/rfm/summary/')
check(rfmSummary.status === 200, `rfm summary: HTTP ${rfmSummary.status}`)
const rs = rfmSummary.body
checkMeta('rfm summary', rs)
check(isStr(rs.frequency_definition) && isStr(rs.recency_definition), 'rfm summary: frequency_definition/recency_definition')
check(Array.isArray(rs.segments) && rs.segments.length > 0, 'rfm summary: segments must be a non-empty array')
let rfmCustomers = 0
let rfmPct = 0
for (const s of rs.segments ?? []) {
  check(isStr(s.segment) && isNum(s.customers), `rfm segment ${s.segment}: segment/customers`)
  for (const key of ['pct_customers', 'avg_recency_days', 'avg_purchase_days', 'avg_monetary', 'total_value', 'pct_value']) {
    check(s.customers > 0 ? isNum(s[key]) : isNumOrNull(s[key]), `rfm segment ${s.segment}: ${key}`)
  }
  rfmCustomers += s.customers
  rfmPct += s.pct_customers ?? 0
}
check(rfmCustomers === rs.customers_scored, `rfm: segment customers add up to ${rfmCustomers}, customers_scored is ${rs.customers_scored}`)
check(Math.abs(rfmPct - 100) < 0.1, `rfm: pct_customers add up to ${rfmPct.toFixed(2)}`)

const rfmFirst = (rs.segments ?? []).find((s) => s.customers > 0)
check(rfmFirst, 'rfm: no segment with customers')
if (rfmFirst) {
  const list = await get(`/api/segmentation/rfm/?segment=${encodeURIComponent(rfmFirst.segment)}&limit=3`)
  check(list.status === 200, `rfm list: HTTP ${list.status}`)
  check(list.body.count === rfmFirst.customers, `rfm list count ${list.body.count} differs from summary ${rfmFirst.customers} for ${rfmFirst.segment}`)
  check(list.body.limit === 3 && list.body.offset === 0, 'rfm list: limit/offset')
  check(Array.isArray(list.body.results) && list.body.results.length === Math.min(3, rfmFirst.customers), 'rfm list: results length')
  for (const row of list.body.results ?? []) {
    check(ID.test(row.customer_unique_id), 'rfm row: customer_unique_id')
    for (const key of ['recency_days', 'purchase_days', 'monetary']) check(isNum(row[key]), `rfm row: ${key}`)
    for (const key of ['r_score', 'f_score', 'm_score']) check(Number.isInteger(row[key]) && row[key] >= 1 && row[key] <= 5, `rfm row: ${key} must be 1-5`)
    check(row.segment === rfmFirst.segment, `rfm row: segment is "${row.segment}", expected "${rfmFirst.segment}"`)
  }
}
const rfmBad = await get('/api/segmentation/rfm/?segment=Nonsense')
check(rfmBad.status === 400 && rfmBad.body.code === 'validation_error', 'rfm: an unknown segment should be 400 validation_error')

// ---------------- K-Means
const kmSummary = await get('/api/segmentation/kmeans/summary/')
check(kmSummary.status === 200, `kmeans summary: HTTP ${kmSummary.status}`)
const ks = kmSummary.body
checkMeta('kmeans summary', ks)
check(Array.isArray(ks.features) && ks.features.length > 0 && ks.features.every(isStr), 'kmeans summary: features')
check(isNum(ks.customers_with_imputed_inputs), 'kmeans summary: customers_with_imputed_inputs')
check(Array.isArray(ks.clusters) && ks.clusters.length > 0, 'kmeans summary: clusters must be a non-empty array')
let kmCustomers = 0
let kmPct = 0
for (const c of ks.clusters ?? []) {
  check(isStr(c.segment) && isNum(c.cluster) && isNum(c.customers), `kmeans cluster ${c.cluster}: cluster/segment/customers`)
  for (const key of ['pct_customers', 'avg_recency_days', 'avg_monetary', 'avg_review_score', 'avg_delivery_days', 'avg_freight', 'pct_repeat', 'total_value', 'pct_value']) {
    check(isNum(c[key]), `kmeans cluster ${c.cluster}: ${key}`)
  }
  kmCustomers += c.customers
  kmPct += c.pct_customers
}
check(kmCustomers === ks.customers_scored, `kmeans: cluster customers add up to ${kmCustomers}, customers_scored is ${ks.customers_scored}`)
check(Math.abs(kmPct - 100) < 0.1, `kmeans: pct_customers add up to ${kmPct.toFixed(2)}`)

const kmFirst = (ks.clusters ?? []).find((c) => c.customers > 0)
check(kmFirst, 'kmeans: no cluster with customers')
if (kmFirst) {
  const list = await get(`/api/segmentation/kmeans/?segment=${encodeURIComponent(kmFirst.segment)}&limit=3`)
  check(list.status === 200, `kmeans list: HTTP ${list.status}`)
  check(list.body.count === kmFirst.customers, `kmeans list count ${list.body.count} differs from summary ${kmFirst.customers} for ${kmFirst.segment}`)
  check(Array.isArray(list.body.results) && list.body.results.length === Math.min(3, kmFirst.customers), 'kmeans list: results length')
  for (const row of list.body.results ?? []) {
    check(ID.test(row.customer_unique_id), 'kmeans row: customer_unique_id')
    for (const key of ['cluster', 'recency_days', 'purchase_days', 'monetary', 'avg_freight']) check(isNum(row[key]), `kmeans row: ${key}`)
    for (const key of ['avg_review_score', 'avg_delivery_days']) check(isNumOrNull(row[key]), `kmeans row: ${key}`)
    check(typeof row.has_imputed_inputs === 'boolean', 'kmeans row: has_imputed_inputs')
    check(row.segment === kmFirst.segment && row.cluster === kmFirst.cluster, `kmeans row: expected "${kmFirst.segment}" #${kmFirst.cluster}`)
  }
}
const kmBad = await get('/api/segmentation/kmeans/?segment=Nonsense')
check(kmBad.status === 400 && kmBad.body.code === 'validation_error', 'kmeans: an unknown segment should be 400 validation_error')

if (failures.length > 0) {
  console.error(`CONTRACT CHECK FAILED (${failures.length}):`)
  for (const f of failures) console.error(' -', f)
  process.exit(1)
}
console.log(`segmentation contract OK against ${BASE}: ${rs.segments.length} RFM segments (${rs.customers_scored} customers), ${ks.clusters.length} clusters (${ks.customers_scored} customers)`)
