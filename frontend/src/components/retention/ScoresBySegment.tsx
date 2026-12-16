import { useRetentionSummary } from '../../hooks/useReporting'
import { formatInt, formatPercent } from '../../utils/format'
import Card from '../Card'
import Stat from '../customer/Stat'
import PanelBoundary from '../PanelBoundary'

const score = (value: number | null) => (value === null ? 'n/a' : value.toFixed(4))
const percentile = (value: number | null) => (value === null ? 'n/a' : value.toFixed(1))

export default function ScoresBySegment() {
  const query = useRetentionSummary()
  const summary = query.data

  return (
    <Card
      title="Repeat-purchase scores across RFM segments"
      subtitle="How the stored repeat-purchase scores line up with the RFM segments. Scores rank customers and are not probabilities."
    >
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
      >
        {summary ? (
          <div className="space-y-5">
            <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="RFM segments as of" value={summary.rfm.snapshot_date} />
              <Stat label="Scores as of" value={summary.scores.snapshot_date} />
              <Stat
                label="Segmented customers with scores"
                value={`${formatInt(summary.coverage.with_scores)} of ${formatInt(summary.coverage.segmented_customers)}`}
              />
              <Stat
                label="Scored but not segmented"
                value={formatInt(summary.coverage.scored_not_in_segmentation)}
                hint="Customers with scores who have no delivered order"
              />
            </dl>
            {summary.scores.snapshot_in_training_data ? (
              <span className="inline-block rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-900">
                In-sample scores
              </span>
            ) : null}

            <div role="note" className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              <p className="font-medium">Read before using this table</p>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {summary.notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[56rem] text-left text-sm">
                <thead className="text-xs text-slate-500">
                  <tr>
                    <th scope="col" className="py-2 pr-4 font-medium">Segment</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">Customers</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">With scores</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">Coverage</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">Logistic Regression: median score</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">Logistic Regression: mean percentile</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">LightGBM: median score</th>
                    <th scope="col" className="py-2 text-right font-medium">LightGBM: mean percentile</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.segments.map((row) => (
                    <tr key={row.segment} className={`border-t border-slate-100 ${row.needs_attention ? 'bg-blue-50' : ''}`}>
                      <td className="py-2 pr-4">
                        <span className="font-medium text-slate-900">{row.segment}</span>
                        {row.needs_attention ? (
                          <span
                            className="ml-2 rounded-full bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-900"
                            title={row.attention_description ?? undefined}
                          >
                            Needs attention
                          </span>
                        ) : null}
                      </td>
                      <td className="py-2 pr-4 text-right">{formatInt(row.customers)}</td>
                      <td className="py-2 pr-4 text-right">{formatInt(row.customers_with_scores)}</td>
                      <td className="py-2 pr-4 text-right">{formatPercent(row.coverage_pct, 1)}</td>
                      <td className="py-2 pr-4 text-right">{score(row.logistic.median_score)}</td>
                      <td className="py-2 pr-4 text-right">{percentile(row.logistic.mean_percentile)}</td>
                      <td className="py-2 pr-4 text-right">{score(row.lightgbm.median_score)}</td>
                      <td className="py-2 text-right">{percentile(row.lightgbm.mean_percentile)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-xs text-slate-500">
              Percentile ranks a customer among the customers in the score snapshot (100 = highest score). n/a means no
              customer in that segment has a score.
            </p>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
