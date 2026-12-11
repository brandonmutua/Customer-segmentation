import { useModelPerformance } from '../../hooks/usePredictions'
import { formatInt } from '../../utils/format'
import Card from '../Card'
import PanelBoundary from '../PanelBoundary'

const ROLE_STYLES: Record<string, string> = {
  reference: 'bg-blue-100 text-blue-900',
  challenger: 'bg-purple-100 text-purple-900',
  baseline: 'bg-slate-100 text-slate-700',
}

// Figures are shown as the API returns them, to a fixed number of decimals for readability.
// The full value is in each cell's tooltip. Nothing is recomputed here.
const fixed = (value: number | null, digits: number) => (value === null ? 'n/a' : value.toFixed(digits))
const times = (value: number | null) => (value === null ? 'n/a' : `${value.toFixed(2)}×`)
const full = (value: number | null) => (value === null ? undefined : String(value))

export default function PerformanceCard() {
  const query = useModelPerformance()
  const data = query.data

  return (
    <Card
      title="Recorded model performance"
      subtitle="Figures recorded in the project's evaluation results, shown as the API returns them. They are never recomputed here."
    >
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
      >
        {data ? (
          <div className="space-y-5">
            <p className="text-sm text-slate-700">
              Evaluated on the {data.evaluation.snapshot_date} snapshot: {formatInt(data.evaluation.customers)} customers,
              of whom {formatInt(data.evaluation.repeat_buyers)} bought again. {data.evaluation.design}
            </p>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[56rem] text-left text-sm">
                <thead className="text-xs text-slate-500">
                  <tr>
                    <th scope="col" className="py-2 pr-4 font-medium">Model</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">Base rate</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">PR-AUC</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">PR-AUC lift</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">ROC-AUC</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">Precision, top 10%</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">Recall, top 10%</th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">Lift, top 10%</th>
                    <th scope="col" className="py-2 text-right font-medium">Brier score</th>
                  </tr>
                </thead>
                <tbody>
                  {data.metrics.map((row) => (
                    <tr key={row.model} className="border-t border-slate-100 align-top">
                      <td className="py-2 pr-4">
                        <span className="font-medium text-slate-900">{row.model}</span>
                        <span
                          className={`ml-2 rounded-full px-2 py-0.5 text-xs font-medium ${ROLE_STYLES[row.role] ?? 'bg-slate-100 text-slate-700'}`}
                        >
                          {row.role}
                        </span>
                      </td>
                      <td className="py-2 pr-4 text-right" title={full(row.base_rate_pct)}>
                        {fixed(row.base_rate_pct, 2)}%
                      </td>
                      <td className="py-2 pr-4 text-right" title={full(row.pr_auc)}>
                        {fixed(row.pr_auc, 4)}
                        {row.pr_auc_95ci ? (
                          <span className="block text-xs text-slate-500">95% interval {row.pr_auc_95ci}</span>
                        ) : null}
                      </td>
                      <td className="py-2 pr-4 text-right" title={full(row.pr_auc_lift)}>{times(row.pr_auc_lift)}</td>
                      <td className="py-2 pr-4 text-right" title={full(row.roc_auc)}>{fixed(row.roc_auc, 4)}</td>
                      <td className="py-2 pr-4 text-right" title={full(row.precision_at_10pct)}>
                        {fixed(row.precision_at_10pct, 4)}
                      </td>
                      <td className="py-2 pr-4 text-right" title={full(row.recall_at_10pct)}>
                        {fixed(row.recall_at_10pct, 4)}
                      </td>
                      <td className="py-2 pr-4 text-right" title={full(row.lift_at_10pct)}>{times(row.lift_at_10pct)}</td>
                      <td className="py-2 text-right" title={full(row.brier)}>{fixed(row.brier, 5)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-xs text-slate-500">
              Base rate is the share of customers who bought again (a percentage). Precision and recall for the top 10% of
              scores are fractions between 0 and 1. Lift compares a result with the base rate, where 1.00× means no better
              than the overall rate. n/a means the results file has no value.
            </p>

            <div role="note" className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              <p className="font-medium">Read before using these figures</p>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {data.evaluation.caveats.map((caveat) => (
                  <li key={caveat}>{caveat}</li>
                ))}
              </ul>
            </div>

            <p className="text-sm text-slate-700">{data.promotion_note}</p>

            <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
              <div className="sm:col-span-2 lg:col-span-4">
                <dt className="text-xs text-slate-500">Served models were fitted on these snapshots</dt>
                <dd className="mt-0.5 text-slate-900">{data.served_models.trained_on_snapshots.join(', ')}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Training rows</dt>
                <dd className="mt-0.5 text-slate-900">
                  {data.served_models.train_rows === null ? 'n/a' : formatInt(data.served_models.train_rows)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Training rows that bought again</dt>
                <dd className="mt-0.5 text-slate-900">
                  {data.served_models.train_positives === null ? 'n/a' : formatInt(data.served_models.train_positives)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Model files created</dt>
                <dd className="mt-0.5 text-slate-900">
                  {data.served_models.created_at === null ? 'n/a' : data.served_models.created_at.slice(0, 10)}
                </dd>
              </div>
            </dl>
            {data.served_models.note ? <p className="text-xs text-slate-600">{data.served_models.note}</p> : null}
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
