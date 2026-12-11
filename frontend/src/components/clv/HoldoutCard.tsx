import { useClvSummary } from '../../hooks/useClv'
import { formatInt } from '../../utils/format'
import { formatGbpWhole } from '../../utils/formatClv'
import Card from '../Card'
import Stat from '../customer/Stat'
import PanelBoundary from '../PanelBoundary'

export default function HoldoutCard() {
  const query = useClvSummary()
  const holdout = query.data?.holdout_evaluation

  return (
    <Card
      title="Recorded holdout evaluation"
      subtitle="How the selected method did on a 180-day holdout. Figures are shown as recorded and are never recomputed here."
    >
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
      >
        {holdout ? (
          <div className="space-y-5">
            <p className="text-sm text-slate-700">
              {holdout.method}. Source: {holdout.source}.
            </p>
            <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <Stat label="Holdout horizon" value={`${holdout.horizon_days} days`} />
              <Stat label="Customers in the holdout" value={formatInt(holdout.customers)} />
              <Stat
                label="Total error"
                value={`${holdout.total_error_pct.toFixed(1)}%`}
                hint="Negative means the model predicted less revenue than was actually earned"
              />
              <Stat label="Predicted revenue" value={formatGbpWhole(holdout.predicted_revenue)} />
              <Stat label="Actual revenue" value={formatGbpWhole(holdout.actual_revenue)} />
              <Stat label="Mean absolute error" value={holdout.mae.toFixed(2)} hint="As recorded" />
              <Stat
                label="Rank correlation (Spearman)"
                value={holdout.spearman.toFixed(3)}
                hint="1 means customers were ranked exactly in order of what they actually spent"
              />
              <Stat label="Top-10% capture (as recorded)" value={`${holdout.top10_capture_pct.toFixed(1)}%`} />
            </dl>
            <div role="note" className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              <p className="font-medium">Read before using these figures</p>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {holdout.caveats.map((caveat) => (
                  <li key={caveat}>{caveat}</li>
                ))}
              </ul>
            </div>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
