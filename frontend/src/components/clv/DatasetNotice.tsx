import { useClvSummary } from '../../hooks/useClv'
import PanelBoundary from '../PanelBoundary'

/** The facts about this dataset that must stay visible next to every CLV figure, taken from the API. */
export default function DatasetNotice() {
  const query = useClvSummary()
  const summary = query.data

  return (
    <PanelBoundary
      isPending={query.isPending}
      isError={query.isError}
      error={query.error}
      onRetry={() => void query.refetch()}
    >
      {summary ? (
        <div role="note" className="space-y-2 rounded-xl border border-blue-200 bg-blue-50 p-5 text-sm text-blue-950">
          <p className="font-semibold">A separate dataset: {summary.dataset}</p>
          <p>
            Orders from {summary.data_period.start} to {summary.data_period.end}. Currency: {summary.currency}.
          </p>
          <p>{summary.measure}</p>
          <p>{summary.identifier_note}</p>
        </div>
      ) : null}
    </PanelBoundary>
  )
}
