// Checks the live prediction endpoints against the fields the TypeScript types rely on.
// Usage:  node scripts/check-predictions-contract.mjs
//         API_BASE=http://localhost:5173 node scripts/check-predictions-contract.mjs   (through the Vite proxy)
const BASE = process.env.API_BASE ?? 'http://127.0.0.1:8002'
const failures = []
const check = (condition, message) => {
  if (!condition) failures.push(message)
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isStr = (v) => typeof v === 'string'
const isNumOrNull = (v) => v === null || isNum(v)
const isStrOrNull = (v) => v === null || isStr(v)
const DATE = /^\d{4}-\d{2}-\d{2}$/
const ID = /^[0-9a-f]{32}$/

async function get(path) {
  const response = await fetch(BASE + path)
  return { status: response.status, body: await response.json() }
}

function checkMeta(label, m) {
  check(isStr(m.snapshot_date) && DATE.test(m.snapshot_date), `${label}: snapshot_date`)
  check(isNum(m.customers_scored), `${label}: customers_scored`)
  const a = m.available_snapshots
  check(Array.isArray(a) && a.length > 0 && a.every((s) => DATE.test(s)), `${label}: available_snapshots`)
  if (Array.isArray(a) && a.length > 0) {
    check(a.every((s, i) => i === 0 || a[i - 1] < s), `${label}: available_snapshots must be ascending`)
    check(a.includes(m.snapshot_date), `${label}: snapshot_date is not in available_snapshots`)
  }
  check(isStr(m.target) && isStr(m.note), `${label}: target/note`)
  check(typeof m.snapshot_in_training_data === 'boolean', `${label}: snapshot_in_training_data`)
  if (m.snapshot_in_training_data) check(isStr(m.in_sample_warning), `${label}: in_sample_warning must be present when in-sample`)
}

function checkSingle(label, response, expectedRole) {
  check(response.status === 200, `${label}: HTTP ${response.status}`)
  const b = response.body
  checkMeta(label, b.metadata ?? {})
  check(b.metadata?.model?.role === expectedRole && isStr(b.metadata?.model?.name), `${label}: metadata.model should be a ${expectedRole}`)
  check(Array.isArray(b.results) && b.results.length > 0, `${label}: results`)
  for (const r of b.results ?? []) {
    check(ID.test(r.customer_unique_id), `${label}: customer_unique_id`)
    check(isNum(r.score) && r.score >= 0 && r.score <= 1, `${label}: score must be between 0 and 1`)
    check(isNum(r.percentile) && r.percentile > 0 && r.percentile <= 100, `${label}: percentile must be in (0, 100]`)
  }
  const scores = (b.results ?? []).map((r) => r.score)
  check(scores.every((s, i) => i === 0 || scores[i - 1] >= s), `${label}: default ordering must be highest score first`)
  return b
}

const logistic = checkSingle('reference', await get('/api/predictions/repeat-purchase/?limit=5'), 'reference')
checkSingle('challenger', await get('/api/predictions/challenger/?limit=5'), 'challenger')

// ---- compare
const compare = await get('/api/predictions/compare/?limit=5')
check(compare.status === 200, `compare: HTTP ${compare.status}`)
checkMeta('compare', compare.body.metadata ?? {})
check(Array.isArray(compare.body.metadata?.models) && compare.body.metadata.models.length === 2, 'compare: metadata.models should list two models')
const rho = compare.body.metadata?.rank_correlation_spearman
check(isNum(rho) && rho >= -1 && rho <= 1, 'compare: rank_correlation_spearman must be between -1 and 1')
for (const r of compare.body.results ?? []) {
  check(ID.test(r.customer_unique_id), 'compare: customer_unique_id')
  for (const key of ['logistic_score', 'lightgbm_score']) check(isNum(r[key]) && r[key] >= 0 && r[key] <= 1, `compare: ${key}`)
  for (const key of ['logistic_percentile', 'lightgbm_percentile']) check(isNum(r[key]) && r[key] > 0 && r[key] <= 100, `compare: ${key}`)
}

// ---- snapshot, customer filter and errors
const available = logistic.metadata.available_snapshots
check(logistic.metadata.snapshot_date === available[available.length - 1], 'default snapshot should be the latest available')
const earliest = available[0]
const old = await get(`/api/predictions/repeat-purchase/?snapshot=${earliest}&limit=3`)
check(old.status === 200 && old.body.metadata?.snapshot_date === earliest, `snapshot ${earliest}: should be accepted and echoed`)
check(old.body.count === old.body.metadata?.customers_scored, `snapshot ${earliest}: count should equal customers_scored`)

const someId = logistic.results?.[0]?.customer_unique_id
const one = await get(`/api/predictions/repeat-purchase/?customer_id=${someId}`)
check(one.status === 200 && one.body.count === 1 && one.body.results?.[0]?.customer_unique_id === someId, 'customer_id filter should return exactly that customer')
const none = await get('/api/predictions/repeat-purchase/?customer_id=00000000000000000000000000000000')
check(none.status === 200 && none.body.count === 0 && Array.isArray(none.body.results) && none.body.results.length === 0, 'an unknown customer_id should return 200 with count 0')

const unknown = await get('/api/predictions/repeat-purchase/?snapshot=1999-01-01')
check(unknown.status === 400 && unknown.body.code === 'unknown_snapshot' && Array.isArray(unknown.body.available_snapshots), 'an unknown snapshot should be 400 unknown_snapshot with available_snapshots')
const badOrder = await get('/api/predictions/repeat-purchase/?ordering=logistic_score')
check(badOrder.status === 400 && badOrder.body.code === 'validation_error', 'single endpoints should reject the compare ordering names')
const badCompare = await get('/api/predictions/compare/?ordering=score')
check(badCompare.status === 400 && badCompare.body.code === 'validation_error', 'compare should reject the single ordering names')

// ---- recorded performance
const perf = await get('/api/predictions/models/')
check(perf.status === 200, `models: HTTP ${perf.status}`)
const p = perf.body
check(isStrOrNull(p.task) && isStr(p.reference_model) && isStr(p.challenger_model) && isStr(p.promotion_note), 'models: task/reference_model/challenger_model/promotion_note')
const ev = p.evaluation ?? {}
check(isStr(ev.snapshot_date) && isNum(ev.customers) && isNum(ev.repeat_buyers) && isStr(ev.design), 'models: evaluation fields')
check(Array.isArray(ev.caveats) && ev.caveats.length > 0 && ev.caveats.every(isStr), 'models: evaluation.caveats')
const sm = p.served_models ?? {}
check(Array.isArray(sm.trained_on_snapshots) && sm.trained_on_snapshots.length > 0 && sm.trained_on_snapshots.every(isStr), 'models: served_models.trained_on_snapshots')
check(isNumOrNull(sm.train_rows) && isNumOrNull(sm.train_positives) && isStrOrNull(sm.created_at) && isStrOrNull(sm.note), 'models: served_models fields')
check(Array.isArray(p.metrics) && p.metrics.length > 0, 'models: metrics')
for (const m of p.metrics ?? []) {
  check(isStr(m.model) && isStr(m.role), `models: ${m.model}: model/role`)
  for (const key of ['base_rate_pct', 'pr_auc', 'pr_auc_lift', 'roc_auc', 'precision_at_10pct', 'recall_at_10pct', 'lift_at_10pct']) {
    check(isNum(m[key]), `models: ${m.model}: ${key} must be a number`)
  }
  check(isNumOrNull(m.brier), `models: ${m.model}: brier`)
  check(isStrOrNull(m.pr_auc_95ci), `models: ${m.model}: pr_auc_95ci`)
}
const roles = (p.metrics ?? []).map((m) => m.role)
check(roles.filter((r) => r === 'reference').length === 1 && roles.filter((r) => r === 'challenger').length === 1, 'models: exactly one reference and one challenger row expected')

if (failures.length > 0) {
  console.error(`CONTRACT CHECK FAILED (${failures.length}):`)
  for (const f of failures) console.error(' -', f)
  process.exit(1)
}
console.log(`predictions contract OK against ${BASE}: ${available.length} snapshots, ${p.metrics.length} recorded model rows`)
