// Checks the system endpoint against the fields the TypeScript types rely on.
// Usage:  node scripts/check-system-contract.mjs
//         API_BASE=http://localhost:5173 node scripts/check-system-contract.mjs   (through the Vite proxy)
const BASE = process.env.API_BASE ?? 'http://127.0.0.1:8002'
const failures = []
const check = (condition, message) => {
  if (!condition) failures.push(message)
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isStr = (v) => typeof v === 'string'

const response = await fetch(BASE + '/api/system/')
check(response.status === 200, `HTTP ${response.status}`)
const d = await response.json()

check(isStr(d.access?.authentication) && isStr(d.access?.summary) && typeof d.access?.stores_data === 'boolean', 'access fields')
check(Array.isArray(d.access?.writes) && d.access.writes.every((w) => isStr(w.method) && isStr(w.path) && isStr(w.description)), 'access.writes')
for (const key of ['requests', 'downloads', 'scoring']) {
  const limit = d.limits?.[key]
  check(limit === null || (isStr(limit.rate) && (limit.requests === undefined || isNum(limit.requests)) && (limit.per === undefined || isStr(limit.per))), `limits.${key}`)
}
for (const key of ['export_max_rows', 'score_max_rows', 'score_max_body_bytes']) check(isNum(d.limits?.[key]) && d.limits[key] > 0, `limits.${key}`)
check(Array.isArray(d.notes) && d.notes.length > 0 && d.notes.every(isStr), 'notes')
check(!/secret|password|localhost|127\.0\.0\.1|\/home\/|\.env|marts|staging/i.test(JSON.stringify(d)), 'the response contains something that should not be published')

const post = await fetch(BASE + '/api/system/', { method: 'POST' })
check(post.status === 405, `POST should be 405, got ${post.status}`)

if (failures.length > 0) {
  console.error(`CONTRACT CHECK FAILED (${failures.length}):`)
  for (const failure of failures) console.error(' -', failure)
  process.exit(1)
}
console.log(`system contract OK against ${BASE}: ${d.access.authentication} access, scoring cap ${d.limits.score_max_rows} rows`)
