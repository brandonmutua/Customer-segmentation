// Checks the retention, data-sources, exports and cohorts endpoints against the fields the TypeScript types rely on,
// plus a few consistency rules and one small real download.
// Usage:  node scripts/check-reporting-contract.mjs
//         API_BASE=http://localhost:5173 node scripts/check-reporting-contract.mjs   (through the Vite proxy)
const BASE = process.env.API_BASE ?? 'http://127.0.0.1:8002'
const failures = []
const check = (condition, message) => {
  if (!condition) failures.push(message)
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isStr = (v) => typeof v === 'string'
const isNumOrNull = (v) => v === null || isNum(v)
const isStrOrNull = (v) => v === null || isStr(v)
const near = (a, b, tolerance) => isNum(a) && Math.abs(a - b) <= tolerance

async function getJson(path) {
  const response = await fetch(BASE + path)
  return { status: response.status, body: await response.json() }
}

// ---------------------------------------------------------------- retention
const retention = await getJson('/api/analytics/retention-summary/')
check(retention.status === 200, `retention-summary: HTTP ${retention.status}`)
const r = retention.body
check(isStr(r.rfm?.snapshot_date) && isNum(r.rfm?.customers) && isStr(r.rfm?.frequency_definition), 'retention: rfm block')
const sc = r.scores ?? {}
check(isStr(sc.snapshot_date) && isNum(sc.customers_scored) && typeof sc.snapshot_in_training_data === 'boolean', 'retention: scores header')
check(isStrOrNull(sc.in_sample_warning) && isStr(sc.note) && isStr(sc.models?.logistic) && isStr(sc.models?.lightgbm), 'retention: scores text fields')
for (const key of ['segmented_customers', 'with_scores', 'scored_not_in_segmentation']) check(isNum(r.coverage?.[key]), `retention: coverage.${key}`)
check(isStr(r.attention_rule) && r.attention_rule.length > 0, 'retention: attention_rule')
check(Array.isArray(r.notes) && r.notes.length > 0 && r.notes.every(isStr), 'retention: notes')

const NAMES = ['Champions', 'Loyal customers', 'At-risk customers', 'Potential loyalists', 'New customers', 'Lapsed high-value', 'Low-value or inactive']
const segments = Array.isArray(r.segments) ? r.segments : []
check(JSON.stringify(segments.map((s) => s.segment)) === JSON.stringify(NAMES), 'retention: segments should be the seven RFM segments in project order')
let total = 0
let scored = 0
for (const s of segments) {
  check(typeof s.needs_attention === 'boolean' && isStrOrNull(s.attention_description), `retention ${s.segment}: needs_attention/attention_description`)
  check(isNum(s.customers) && isNum(s.customers_with_scores) && s.customers_with_scores <= s.customers, `retention ${s.segment}: counts`)
  check(s.customers > 0 ? isNum(s.coverage_pct) && s.coverage_pct >= 0 && s.coverage_pct <= 100 : s.coverage_pct === null, `retention ${s.segment}: coverage_pct`)
  for (const model of ['logistic', 'lightgbm']) {
    for (const key of ['median_score', 'mean_score', 'mean_percentile']) {
      check(isNumOrNull(s[model]?.[key]), `retention ${s.segment}: ${model}.${key}`)
      if (s.customers_with_scores === 0) check(s[model]?.[key] === null, `retention ${s.segment}: ${model}.${key} must be null without scores`)
    }
  }
  total += s.customers
  scored += s.customers_with_scores
}
check(total === r.rfm?.customers && total === r.coverage?.segmented_customers, `retention: segment customers add up to ${total}`)
check(scored === r.coverage?.with_scores, 'retention: scored customers do not add up to coverage.with_scores')
check(JSON.stringify(segments.filter((s) => s.needs_attention).map((s) => s.segment)) === JSON.stringify(['At-risk customers', 'Lapsed high-value']), 'retention: the attention segments should be At-risk customers and Lapsed high-value')
check((r.notes ?? []).some((n) => n.includes(r.rfm?.snapshot_date) && n.includes(sc.snapshot_date)), 'retention: a note should state both reference dates')

for (const [name, ordering, direction] of [['Lapsed high-value', '-monetary', 'desc'], ['At-risk customers', 'recency_days', 'asc']]) {
  const list = await getJson(`/api/segmentation/rfm/?segment=${encodeURIComponent(name)}&ordering=${ordering}&limit=20`)
  const expected = segments.find((s) => s.segment === name)?.customers
  check(list.status === 200 && list.body.count === expected, `rfm list ${name}: count ${list.body.count} differs from the summary (${expected})`)
  const key = ordering.replace('-', '')
  const values = (list.body.results ?? []).map((row) => row[key])
  const sorted = direction === 'desc' ? values.every((v, i) => i === 0 || values[i - 1] >= v) : values.every((v, i) => i === 0 || values[i - 1] <= v)
  check(values.length > 0 && sorted, `rfm list ${name}: not sorted by ${ordering}`)
}

// ---------------------------------------------------------------- data sources
const sources = await getJson('/api/analytics/data-sources/')
check(sources.status === 200, `data-sources: HTTP ${sources.status}`)
const d = sources.body
for (const name of ['olist', 'clv', 'models', 'quality', 'freshness']) {
  check(d[name]?.status === 'available', `data-sources: ${name} panel is ${d[name]?.status}`)
}
const o = d.olist?.data ?? {}
check(isStr(o.dataset) && isStr(o.currency) && isStr(o.period?.first_order) && isStr(o.period?.last_order), 'data-sources: olist text fields')
for (const key of ['customers', 'orders', 'delivered_orders']) check(isNum(o[key]), `data-sources: olist.${key}`)
check(Array.isArray(o.tables) && o.tables.length === 4, 'data-sources: olist.tables should list four tables')
for (const t of o.tables ?? []) {
  check(isStr(t.name) && isStr(t.description) && isNum(t.rows), `data-sources: table ${t.name}`)
  check(t.snapshots === undefined || (isNum(t.snapshots) && isStrOrNull(t.first_snapshot) && isStrOrNull(t.last_snapshot)), `data-sources: table ${t.name} snapshot fields`)
}
const c = d.clv?.data ?? {}
check(isStr(c.dataset) && isStr(c.currency) && isStr(c.note) && isStr(c.data_period?.start) && isStr(c.data_period?.end) && isNum(c.customers_scored), 'data-sources: clv fields')
const m = d.models?.data ?? {}
const rp = m.repeat_purchase ?? {}
check(isStr(rp.reference_model) && isStr(rp.challenger_model) && Array.isArray(rp.trained_on_snapshots) && rp.trained_on_snapshots.every(isStr), 'data-sources: repeat_purchase')
check(isNumOrNull(rp.train_rows) && isNumOrNull(rp.train_positives) && isStrOrNull(rp.created_at), 'data-sources: repeat_purchase counts')
check(isNum(m.kmeans?.clusters) && Array.isArray(m.kmeans?.features) && isNum(m.rfm?.customers_fitted), 'data-sources: kmeans/rfm')
const q = d.quality?.data ?? {}
check(Array.isArray(q.checks) && q.checks.length > 0, 'data-sources: quality.checks')
for (const k of q.checks ?? []) check(isStr(k.id) && isStr(k.title) && isStr(k.detail) && ['pass', 'info', 'fail'].includes(k.status), `data-sources: check ${k.id}`)
for (const status of ['pass', 'info', 'fail']) {
  check(q.summary?.[status] === (q.checks ?? []).filter((k) => k.status === status).length, `data-sources: quality.summary.${status} does not match the checks`)
}
const f = d.freshness?.data ?? {}
check(typeof f.recorded === 'boolean' && isStr(f.explanation) && Array.isArray(f.differences), 'data-sources: freshness basics')
check(f.matches_current_data === null || typeof f.matches_current_data === 'boolean', 'data-sources: freshness.matches_current_data')
if (f.recorded) {
  check(isStr(f.recorded_at) && !Number.isNaN(new Date(f.recorded_at).getTime()) && isStr(f.note), 'data-sources: a recorded refresh needs recorded_at and note')
  for (const key of ['orders', 'customer_summary_rows', 'segmentation_rows', 'feature_rows', 'delivered_revenue']) check(isNum(f.recorded_figures?.[key]), `data-sources: recorded_figures.${key}`)
} else {
  console.log('note: no data refresh has been recorded yet, so the freshness card will say so (run scripts/record_data_refresh.sh).')
}
check(Array.isArray(d.notes) && d.notes.every(isStr), 'data-sources: notes')
check(!/marts|staging|pit_features|orders_enriched|\.joblib|\.pkl|\/home\//.test(JSON.stringify(d)), 'data-sources: an internal name appears in the response')

// ---------------------------------------------------------------- exports
const index = await getJson('/api/analytics/exports/')
check(index.status === 200 && isNum(index.body.max_rows) && index.body.max_rows > 0, 'exports: index/max_rows')
check(Array.isArray(index.body.notes) && index.body.notes.every(isStr), 'exports: index notes')
const items = Array.isArray(index.body.exports) ? index.body.exports : []
check(items.length === 7, `exports: expected 7 exports, got ${items.length}`)
for (const e of items) {
  check(isStr(e.key) && /^[a-z0-9-]+$/.test(e.key) && isStr(e.title) && isStr(e.description), `exports ${e.key}: key/title/description`)
  check(isStr(e.path) && e.path === `/api/analytics/exports/${e.key}.csv`, `exports ${e.key}: path`)
  check(Array.isArray(e.columns) && e.columns.length > 0 && e.columns.every((col) => isStr(col.name) && isStr(col.description)), `exports ${e.key}: columns`)
  check(Array.isArray(e.notes) && e.notes.length > 0 && e.notes.every(isStr), `exports ${e.key}: notes`)
  check(Array.isArray(e.filters), `exports ${e.key}: filters`)
  for (const flt of e.filters ?? []) {
    check(isStr(flt.name) && isStr(flt.type) && typeof flt.required === 'boolean', `exports ${e.key}: filter ${flt.name}`)
    check(flt.allowed === null || (Array.isArray(flt.allowed) && flt.allowed.every(isStr)), `exports ${e.key}: filter ${flt.name}.allowed`)
    check(flt.default === null || ['string', 'number', 'boolean'].includes(typeof flt.default), `exports ${e.key}: filter ${flt.name}.default`)
  }
}

const file = await fetch(BASE + '/api/analytics/exports/clv.csv?customer_id=12347')
const text = await file.text()
const lines = text.trim().split(/\r?\n/)
check(file.status === 200, `download: HTTP ${file.status}`)
check(/^text\/csv/.test(file.headers.get('content-type') ?? ''), 'download: content-type should be text/csv')
check(/^attachment; filename="[A-Za-z0-9._-]+\.csv"$/.test(file.headers.get('content-disposition') ?? ''), 'download: content-disposition')
check(file.headers.get('x-export-row-count') === '1', 'download: x-export-row-count should be 1')
check(lines.length === 2 && lines[0].startsWith('customer_id,tier,clv_6m_gbp,clv_12m_gbp') && lines[1].startsWith('12347,'), 'download: expected a header and the row for customer 12347')
const bad = await getJson('/api/analytics/exports/clv.csv?tier=Nonsense')
check(bad.status === 400 && bad.body.code === 'validation_error', 'download: a bad filter should be a 400 validation_error')

// ---------------------------------------------------------------- cohorts
const cohorts = await getJson('/api/analytics/cohorts/')
check(cohorts.status === 200, `cohorts: HTTP ${cohorts.status}`)
const k = cohorts.body
check(/^\d{4}-\d{2}$/.test(k.last_complete_month ?? '') && isNum(k.min_orders_for_complete_month), 'cohorts: last_complete_month/min_orders')
for (const key of ['cohort', 'active', 'returned_by', 'scope']) check(isStr(k.definitions?.[key]), `cohorts: definitions.${key}`)
for (const key of ['customers', 'returned_in_a_later_month', 'customers_in_later_cohorts']) check(isNum(k.totals?.[key]), `cohorts: totals.${key}`)
check(isNumOrNull(k.totals?.returned_pct), 'cohorts: totals.returned_pct')
check(Array.isArray(k.notes) && k.notes.every(isStr), 'cohorts: notes')
const rows = Array.isArray(k.cohorts) ? k.cohorts : []
check(rows.length > 0, 'cohorts: no cohorts')
check(rows.every((row, i) => i === 0 || rows[i - 1].cohort_month < row.cohort_month), 'cohorts: must be in ascending order')
let included = 0
for (const row of rows) {
  check(/^\d{4}-\d{2}$/.test(row.cohort_month) && typeof row.complete_cohort === 'boolean' && isNum(row.customers) && row.customers > 0, `cohort ${row.cohort_month}: header`)
  check(row.cohort_month <= k.last_complete_month, `cohort ${row.cohort_month}: starts after the last complete month`)
  included += row.customers
  const months = row.months ?? []
  check(months.every((mo, i) => mo.offset === i + 1), `cohort ${row.cohort_month}: offsets must run 1, 2, 3 ...`)
  for (const mo of months) {
    check(isNum(mo.active_customers) && isNum(mo.returned_by_customers), `cohort ${row.cohort_month} +${mo.offset}: counts`)
    check(isNum(mo.active_pct) && mo.active_pct >= 0 && mo.active_pct <= 100 && isNum(mo.returned_by_pct) && mo.returned_by_pct <= 100, `cohort ${row.cohort_month} +${mo.offset}: percentages`)
    check(mo.returned_by_customers <= row.customers, `cohort ${row.cohort_month} +${mo.offset}: returned_by exceeds the cohort`)
  }
  check(months.every((mo, i) => i === 0 || months[i - 1].returned_by_customers <= mo.returned_by_customers), `cohort ${row.cohort_month}: returned_by must not decrease`)
}
check(included === k.totals?.customers, `cohorts: cohort sizes add up to ${included}, totals.customers is ${k.totals?.customers}`)
check(k.totals?.returned_in_a_later_month <= k.totals?.customers, 'cohorts: more customers returned than exist')
const overall = Array.isArray(k.overall) ? k.overall : []
check(overall.length > 0 && overall.every((x, i) => x.offset === i + 1 && isNum(x.cohorts) && isNum(x.customers) && isNumOrNull(x.active_pct) && isNumOrNull(x.returned_by_pct)), 'cohorts: overall rows')
check(!/marts|staging|orders_enriched|\.joblib|\/home\//.test(JSON.stringify(k)), 'cohorts: an internal name appears in the response')

if (failures.length > 0) {
  console.error(`CONTRACT CHECK FAILED (${failures.length}):`)
  for (const failure of failures) console.error(' -', failure)
  process.exit(1)
}
console.log(`reporting contract OK against ${BASE}: ${segments.length} segments, ${items.length} exports, ${rows.length} cohorts, freshness recorded: ${f.recorded}`)
