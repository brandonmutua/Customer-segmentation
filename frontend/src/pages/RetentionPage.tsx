import { useSearchParams } from 'react-router-dom'
import AttentionSection from '../components/retention/AttentionSection'
import ScoresBySegment from '../components/retention/ScoresBySegment'
import type { RetentionState } from '../utils/retentionQuery'
import { parseRetentionState, toRetentionParams } from '../utils/retentionQuery'

export default function RetentionPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const state = parseRetentionState(searchParams)

  // The segment, sort order and page all live in the URL.
  const update = (next: Partial<RetentionState>) => setSearchParams(toRetentionParams({ ...state, ...next }))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Retention</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Which Olist customers have gone quiet, and how the repeat-purchase scores line up with the RFM segments.
          Segments describe past behaviour. They do not predict what a customer will do next, and no actions are
          recommended here.
        </p>
      </div>
      <AttentionSection state={state} onChange={update} />
      <ScoresBySegment />
    </div>
  )
}
