// Checks the live customer-insights endpoint against the fields the TypeScript types rely on, and that
// each finding is internally consistent.
// Usage:  node scripts/check-insights-contract.mjs
//         API_BASE=http://localhost:5173 node scripts/check-insights-contract.mjs   (through the Vite proxy)
const BASE = process.env.API_BASE ?? 'http://127.0.0.1:8002'
const failures = []
const check = (condition, message) => {
  if (!condition) failures.push(message)
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isStr = (v) => typeof v === 'string'
const near = (a, b, tolerance) => isNum(a) && Math.abs(a - b) <= tolerance

const response = await fetch(BASE + '/api/analytics/customer-insights/')
check(response.status === 200, `HTTP ${response.status}`)
const body = await response.json()

check(Array.isArray(body.insights), 'insights must be an array')
check(Array.isArray(body.notes) && body.notes.length > 0 && body.notes.every(isStr), 'notes must be a non-empty array of strings')
const insights = Array.isArray(body.insights) ? body.insights : []

const EXPECTED = ['rfm_value_concentration', 'kmeans_value_concentration', 'delivery_and_reviews', 'repeat_buying', 'monthly_trend']
check(
  JSON.stringify(insights.map((i) => i.id)) === JSON.stringify(EXPECTED),
  `insight ids/order are ${JSON.stringify(insights.map((i) => i.id))}`,
)
const byId = Object.fromEntries(insights.map((i) => [i.id, i]))

for (const id of EXPECTED) {
  const i = byId[id]
  check(i && i.status === 'available', `${id}: status should be available`)
  if (i && i.status === 'available') {
    for (const key of ['title', 'statement', 'measure', 'caveat']) {
      check(isStr(i[key]) && i[key].length > 0, `${id}: ${key} must be a non-empty string`)
    }
  }
}

function checkConcentration(id, withCluster, expectedTop) {
  const i = byId[id]
  if (!i || i.status !== 'available') return
  const rows = i.data
  check(Array.isArray(rows) && rows.length > 0, `${id}: data must be a non-empty array`)
  if (!Array.isArray(rows) || rows.length === 0) return
  let pctCustomers = 0
  let pctValue = 0
  for (const r of rows) {
    check(isStr(r.segment) && isNum(r.customers), `${id}: ${r.segment}: segment/customers`)
    for (const key of ['pct_customers', 'pct_value', 'avg_monetary']) check(isNum(r[key]), `${id}: ${r.segment}: ${key}`)
    if (withCluster) check(isNum(r.cluster), `${id}: ${r.segment}: cluster`)
    pctCustomers += r.pct_customers
    pctValue += r.pct_value
  }
  check(rows.every((r, k) => k === 0 || rows[k - 1].pct_value >= r.pct_value), `${id}: rows must be sorted by pct_value, highest first`)
  check(near(pctCustomers, 100, 0.1) && near(pctValue, 100, 0.1), `${id}: shares add up to ${pctCustomers.toFixed(2)} and ${pctValue.toFixed(2)}`)
  check(isStr(i.statement) && i.statement.includes(rows[0].segment), `${id}: statement should name the top segment`)
  check(rows[0].segment === expectedTop, `${id}: top segment is "${rows[0].segment}", verified value was "${expectedTop}"`)
}
checkConcentration('rfm_value_concentration', false, 'Lapsed high-value')
checkConcentration('kmeans_value_concentration', true, 'High-spend, high-freight')

const delivery = byId.delivery_and_reviews
if (delivery && delivery.status === 'available') {
  const d = delivery.data
  for (const group of ['on_time', 'late']) {
    const g = d[group] ?? {}
    check(isNum(g.orders) && isNum(g.reviewed_orders) && isNum(g.avg_review_score), `delivery: ${group} fields`)
    check(g.reviewed_orders <= g.orders, `delivery: ${group} reviewed_orders must not exceed orders`)
    check(g.avg_review_score >= 1 && g.avg_review_score <= 5, `delivery: ${group} avg_review_score must be between 1 and 5`)
  }
  check(isNum(d.late_share_pct), 'delivery: late_share_pct')
  const share = (100 * d.late.orders) / (d.late.orders + d.on_time.orders)
  check(near(d.late_share_pct, share, 0.01), `delivery: late_share_pct ${d.late_share_pct} disagrees with the order counts (${share.toFixed(2)})`)
  // Verified against the warehouse.
  check(d.on_time.orders === 88644 && d.late.orders === 7826, 'delivery: order counts differ from the verified values (88,644 on time, 7,826 late)')
  check(d.on_time.reviewed_orders === 88163 && d.late.reviewed_orders === 7661, 'delivery: reviewed order counts differ from the verified values')
  check(near(d.on_time.avg_review_score, 4.29, 0.005) && near(d.late.avg_review_score, 2.57, 0.005), 'delivery: average review scores differ from the verified values (4.29 and 2.57)')
}

const repeat = byId.repeat_buying
if (repeat && repeat.status === 'available') {
  const d = repeat.data
  for (const key of ['customers', 'with_2plus_orders', 'with_2plus_purchase_days', 'multi_order_same_day_only', 'pct_2plus_orders', 'pct_2plus_purchase_days']) {
    check(isNum(d[key]), `repeat: ${key} must be a number`)
  }
  check(isStr(d.definitions?.orders) && isStr(d.definitions?.purchase_days) && isStr(d.definitions?.scope), 'repeat: definitions')
  check(near(d.pct_2plus_purchase_days, (100 * d.with_2plus_purchase_days) / d.customers, 0.01), 'repeat: pct_2plus_purchase_days disagrees with the counts')
  check(near(d.pct_2plus_orders, (100 * d.with_2plus_orders) / d.customers, 0.01), 'repeat: pct_2plus_orders disagrees with the counts')
  check(d.with_2plus_orders >= d.with_2plus_purchase_days, 'repeat: customers with 2+ purchase days cannot outnumber those with 2+ orders')
  check(d.multi_order_same_day_only === d.with_2plus_orders - d.with_2plus_purchase_days, 'repeat: multi_order_same_day_only should equal the difference between the two counts')
  // Verified against the warehouse.
  check(d.customers === 96096 && d.with_2plus_orders === 2997 && d.with_2plus_purchase_days === 2149 && d.multi_order_same_day_only === 848, 'repeat: counts differ from the verified values (96,096 / 2,997 / 2,149 / 848)')
}

const trend = byId.monthly_trend
if (trend && trend.status === 'available') {
  const months = trend.data?.months
  const min = trend.data?.min_orders_for_complete_month
  check(isNum(min), 'trend: min_orders_for_complete_month')
  check(Array.isArray(months) && months.length > 0, 'trend: months must be a non-empty array')
  const labels = []
  for (const m of months ?? []) {
    check(/^\d{4}-\d{2}$/.test(m.month), `trend: month label ${m.month}`)
    check(isNum(m.orders) && isNum(m.delivered_orders) && isNum(m.delivered_revenue), `trend: ${m.month}: numeric fields`)
    check(m.complete_month === (m.orders >= min), `trend: ${m.month}: complete_month disagrees with the order count`)
    labels.push(m.month)
  }
  check(labels.every((label, k) => k === 0 || labels[k - 1] < label), 'trend: months must be ascending')
  // Verified against the warehouse: 25 months with orders, 20 of them complete.
  check(months?.length === 25 && months.filter((m) => m.complete_month).length === 20, 'trend: expected 25 months, 20 of them complete')
}

if (failures.length > 0) {
  console.error(`CONTRACT CHECK FAILED (${failures.length}):`)
  for (const f of failures) console.error(' -', f)
  process.exit(1)
}
console.log(`insights contract OK against ${BASE}: ${insights.length} insights, ${byId.monthly_trend.data.months.length} months`)
