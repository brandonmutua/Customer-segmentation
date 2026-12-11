// Checks the live CLV endpoints against the fields the TypeScript types rely on, and that the
// summary and the list agree with each other.
// Usage:  node scripts/check-clv-contract.mjs
//         API_BASE=http://localhost:5173 node scripts/check-clv-contract.mjs   (through the Vite proxy)
const BASE = process.env.API_BASE ?? 'http://127.0.0.1:8002'
const failures = []
const check = (condition, message) => {
  if (!condition) failures.push(message)
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isStr = (v) => typeof v === 'string'
const near = (a, b, tolerance) => isNum(a) && Math.abs(a - b) <= tolerance

async function get(path) {
  const response = await fetch(BASE + path)
  return { status: response.status, body: await response.json() }
}

// ---------------- summary
const summaryResponse = await get('/api/clv/summary/')
check(summaryResponse.status === 200, `summary: HTTP ${summaryResponse.status}`)
const s = summaryResponse.body
for (const key of ['dataset', 'currency', 'measure', 'spend_basis_note', 'distribution_note', 'identifier_note']) {
  check(isStr(s[key]), `summary.${key} must be a string`)
}
check(/^GBP/.test(s.currency ?? ''), 'summary.currency must start with GBP (the frontend formats amounts as pounds)')
check(isStr(s.data_period?.start) && isStr(s.data_period?.end), 'summary.data_period')
for (const key of ['customers_scored', 'customers_without_repeat_purchases', 'discount_annual_rate']) {
  check(isNum(s[key]), `summary.${key} must be a number`)
}
check(isStr(s.horizons?.clv_6m) && isStr(s.horizons?.clv_12m), 'summary.horizons')

const o = s.overall ?? {}
for (const key of ['customers', 'total_clv_6m', 'total_clv_12m', 'mean_clv_12m', 'median_clv_12m', 'total_historical_revenue']) {
  check(isNum(o[key]), `summary.overall.${key} must be a number`)
}
check(o.customers === s.customers_scored, 'overall.customers should equal customers_scored')
check(o.total_clv_12m >= o.total_clv_6m, 'total 12-month CLV should not be below total 6-month CLV')
check(o.mean_clv_12m >= 0 && o.median_clv_12m >= 0, 'mean and median must be non-negative')

check(Array.isArray(s.tiers), 'summary.tiers must be an array (the list endpoint returns a string under the same key)')
const tiers = Array.isArray(s.tiers) ? s.tiers : []
check(JSON.stringify(tiers.map((t) => t.tier)) === JSON.stringify(['Top 10%', 'Next 40%', 'Bottom 50%']), 'tiers should be Top 10%, Next 40%, Bottom 50% in that order')
let tierCustomers = 0
let tierPctCustomers = 0
let tierPctValue = 0
let tierTotal = 0
let tierNoRepeat = 0
for (const t of tiers) {
  for (const key of ['customers', 'pct_customers', 'total_clv_12m', 'pct_of_total_clv_12m', 'mean_clv_12m', 'median_clv_12m', 'min_clv_12m', 'max_clv_12m', 'customers_without_repeat_purchases']) {
    check(isNum(t[key]), `tier ${t.tier}: ${key} must be a number`)
  }
  check(t.min_clv_12m <= t.median_clv_12m && t.median_clv_12m <= t.max_clv_12m, `tier ${t.tier}: min <= median <= max`)
  check(t.min_clv_12m <= t.mean_clv_12m && t.mean_clv_12m <= t.max_clv_12m, `tier ${t.tier}: min <= mean <= max`)
  tierCustomers += t.customers
  tierPctCustomers += t.pct_customers
  tierPctValue += t.pct_of_total_clv_12m
  tierTotal += t.total_clv_12m
  tierNoRepeat += t.customers_without_repeat_purchases
}
check(tierCustomers === s.customers_scored, `tier customers add up to ${tierCustomers}, customers_scored is ${s.customers_scored}`)
check(near(tierPctCustomers, 100, 0.1), `tier pct_customers add up to ${tierPctCustomers.toFixed(2)}`)
check(near(tierPctValue, 100, 0.1), `tier pct_of_total_clv_12m add up to ${tierPctValue.toFixed(2)}`)
check(near(tierTotal, o.total_clv_12m, 0.1), `tier totals add up to ${tierTotal.toFixed(2)}, overall is ${o.total_clv_12m}`)
check(tierNoRepeat === s.customers_without_repeat_purchases, 'tier customers_without_repeat_purchases should add up to the overall count')

const h = s.holdout_evaluation ?? {}
check(isStr(h.source) && isStr(h.method), 'holdout: source/method')
for (const key of ['horizon_days', 'customers', 'predicted_revenue', 'actual_revenue', 'total_error_pct', 'mae', 'spearman', 'top10_capture_pct']) {
  check(isNum(h[key]), `holdout.${key} must be a number`)
}
check(Array.isArray(h.caveats) && h.caveats.length > 0 && h.caveats.every(isStr), 'holdout.caveats must be a non-empty array of strings')
check(!/outputs\/|models\/|\.csv|\.joblib|\/home\//.test(h.source ?? ''), 'holdout.source must not expose an internal path')

// ---------------- list
const list = await get('/api/clv/?limit=200')
check(list.status === 200, `list: HTTP ${list.status}`)
const l = list.body
check(l.count === s.customers_scored && l.limit === 200 && l.offset === 0, 'list: count/limit/offset')
check(Array.isArray(l.results) && l.results.length === 200, 'list: should return 200 rows')
const m = l.metadata ?? {}
check(isStr(m.tiers), 'list metadata.tiers should be a descriptive string')
for (const key of ['dataset', 'currency', 'measure', 'spend_basis_note', 'identifier_note', 'distribution_note']) {
  check(isStr(m[key]), `list metadata.${key}`)
}
check(isStr(m.horizons?.clv_6m) && isStr(m.horizons?.clv_12m), 'list metadata.horizons')

const names = new Set(tiers.map((t) => t.tier))
for (const r of l.results ?? []) {
  check(Number.isInteger(r.customer_id) && r.customer_id >= 1, `row ${r.customer_id}: customer_id`)
  check(names.has(r.tier), `row ${r.customer_id}: tier "${r.tier}" is not a summary tier`)
  for (const key of ['clv_6m', 'clv_12m', 'expected_order_value', 'p_alive', 'repeat_purchase_days', 'days_since_last_purchase', 'customer_age_days', 'first_order_value', 'historical_revenue']) {
    check(isNum(r[key]), `row ${r.customer_id}: ${key} must be a number`)
  }
  check(r.p_alive >= 0 && r.p_alive <= 1, `row ${r.customer_id}: p_alive must be between 0 and 1`)
  check(r.clv_12m >= r.clv_6m && r.clv_6m >= 0, `row ${r.customer_id}: expected 0 <= clv_6m <= clv_12m`)
  check(['own_repeat_average', 'estimated_from_first_purchase'].includes(r.spend_basis), `row ${r.customer_id}: spend_basis "${r.spend_basis}"`)
  check((r.repeat_purchase_days > 0) === (r.spend_basis === 'own_repeat_average'), `row ${r.customer_id}: spend_basis disagrees with repeat_purchase_days`)
}
const v12 = (l.results ?? []).map((r) => r.clv_12m)
check(v12.every((x, i) => i === 0 || v12[i - 1] >= x), 'list: default ordering must be highest 12-month CLV first')
check(near(v12[0], 245340.38, 0.01) || v12[0] > 0, 'list: top 12-month CLV should be positive')

const ascending = await get('/api/clv/?ordering=clv_12m&limit=5')
const asc = (ascending.body.results ?? []).map((r) => r.clv_12m)
check(ascending.status === 200 && asc.every((x, i) => i === 0 || asc[i - 1] <= x), 'ordering=clv_12m should be ascending')

for (const t of tiers) {
  const filtered = await get(`/api/clv/?tier=${encodeURIComponent(t.tier)}&limit=3`)
  check(filtered.status === 200 && filtered.body.count === t.customers, `tier filter ${t.tier}: count ${filtered.body.count} differs from summary ${t.customers}`)
  check((filtered.body.results ?? []).every((r) => r.tier === t.tier), `tier filter ${t.tier}: rows from another tier`)
}

const one = await get('/api/clv/?customer_id=12347')
check(one.status === 200 && one.body.count === 1 && one.body.results?.[0]?.customer_id === 12347, 'customer_id=12347 should return exactly that customer')
const c = one.body.results?.[0] ?? {}
check(c.tier === 'Top 10%' && c.repeat_purchase_days === 7 && c.spend_basis === 'own_repeat_average', 'customer 12347: tier/repeat days/basis')
check(near(c.clv_12m, 3349.36, 0.01) && near(c.clv_6m, 1732.62, 0.01) && near(c.historical_revenue, 4921.53, 0.01), 'customer 12347: amounts differ from the verified values')
const none = await get('/api/clv/?customer_id=1')
check(none.status === 200 && none.body.count === 0 && none.body.results?.length === 0, 'an unknown customer_id should return 200 with count 0')

// ---------------- errors
for (const [label, path] of [
  ['unknown tier', '/api/clv/?tier=Nonsense'],
  ['unknown ordering', '/api/clv/?ordering=clv'],
  ['non-numeric customer_id', '/api/clv/?customer_id=abc'],
  ['limit 0', '/api/clv/?limit=0'],
  ['limit above 200', '/api/clv/?limit=201'],
]) {
  const response = await get(path)
  check(response.status === 400 && response.body.code === 'validation_error', `${label}: expected 400 validation_error, got ${response.status}`)
}

if (failures.length > 0) {
  console.error(`CONTRACT CHECK FAILED (${failures.length}):`)
  for (const f of failures) console.error(' -', f)
  process.exit(1)
}
console.log(`clv contract OK against ${BASE}: ${s.customers_scored} customers, ${tiers.length} tiers, holdout of ${h.customers} customers`)
