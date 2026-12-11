import type { ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import PerformanceCard from '../components/predictions/PerformanceCard'
import PredictionControls from '../components/predictions/Controls'
import { CompareScoresSection, SingleScoresSection } from '../components/predictions/ScoreSections'
import { useSnapshots } from '../hooks/usePredictions'
import { describeError } from '../services/api'
import type { PredictionState } from '../utils/predictionsQuery'
import { parsePredictionState, toPredictionParams } from '../utils/predictionsQuery'

export default function PredictionsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const state = parsePredictionState(searchParams)
  const snapshots = useSnapshots()

  // The view, snapshot, sort order, page and customer filter all live in the URL.
  const update = (next: Partial<PredictionState>) => setSearchParams(toPredictionParams({ ...state, ...next }))

  let scores: ReactNode
  if (snapshots.isPending) {
    scores = <div aria-busy="true" className="h-40 animate-pulse rounded-xl bg-slate-100" />
  } else if (snapshots.isError) {
    scores = <ErrorState message={describeError(snapshots.error)} onRetry={() => void snapshots.refetch()} />
  } else {
    const { available, latest } = snapshots.data
    // Only a snapshot the API really has can be shown, whatever the URL says.
    const snapshot = state.snapshot !== null && available.includes(state.snapshot) ? state.snapshot : latest
    const section = {
      snapshot,
      ordering: state.ordering,
      offset: state.offset,
      customerId: state.customerId,
      onOffset: (offset: number) => update({ offset }),
      onClearCustomer: () => update({ customerId: null, offset: 0 }),
    }
    scores = (
      <div className="space-y-6">
        <PredictionControls
          key={state.customerId ?? ''}
          state={state}
          snapshots={available}
          snapshot={snapshot}
          latest={latest}
          onChange={update}
        />
        {state.view === 'compare' ? (
          <CompareScoresSection {...section} />
        ) : (
          <SingleScoresSection model={state.view} {...section} />
        )}
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Repeat purchase</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Two models rank Olist customers by their estimated likelihood of buying again within 180 days of a snapshot
          date. A score is a ranking value, not a percentage chance, and a higher score means a higher rank. Recorded
          performance is at the bottom of the page.
        </p>
      </div>
      {scores}
      <PerformanceCard />
    </div>
  )
}
