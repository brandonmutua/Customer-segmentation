import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useCompareScores, useSingleScores } from '../../hooks/usePredictions'
import type {
  CompareRow,
  PredictionMetaBase,
  ScoreListParams,
  ScoreRow,
  SingleModel,
} from '../../types/predictions'
import { PAGE_SIZE } from '../../utils/customerQuery'
import Card from '../Card'
import Pagination from '../customers/Pagination'
import PanelBoundary from '../PanelBoundary'
import SnapshotMeta from './SnapshotMeta'

export interface ScoreSectionProps {
  snapshot: string
  ordering: string
  offset: number
  customerId: string | null
  onOffset: (offset: number) => void
  onClearCustomer: () => void
}

const toParams = (props: ScoreSectionProps): ScoreListParams => ({
  snapshot: props.snapshot,
  limit: PAGE_SIZE,
  offset: props.offset,
  ordering: props.ordering,
  customer_id: props.customerId ?? undefined,
})

interface ShellData {
  count: number
  limit: number
  offset: number
  rows: number
  meta: PredictionMetaBase
  correlation?: number
}

interface ShellProps extends ScoreSectionProps {
  title: string
  isPending: boolean
  isError: boolean
  error: unknown
  onRetry: () => void
  data: ShellData | null
  children: ReactNode
}

/** Card, loading and error states, snapshot details, empty states and pagination shared by every view. */
function ScoreShell({ title, isPending, isError, error, onRetry, data, children, ...props }: ShellProps) {
  const { customerId, snapshot, onOffset, onClearCustomer } = props
  return (
    <Card
      title={title}
      subtitle="Score and percentile for each customer. Percentile ranks a customer within the snapshot (100 = highest score)."
    >
      <PanelBoundary isPending={isPending} isError={isError} error={error} onRetry={onRetry}>
        {data ? (
          <div className="space-y-4">
            <SnapshotMeta meta={data.meta} correlation={data.correlation} />
            {customerId ? (
              <p className="flex flex-wrap items-center gap-2 text-sm text-slate-700">
                Showing scores for one customer:
                <span className="font-mono text-xs">{customerId}</span>
                <button type="button" onClick={onClearCustomer} className="text-xs font-medium text-brand underline">
                  Show all customers
                </button>
              </p>
            ) : null}
            {data.count === 0 ? (
              <div className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
                {customerId
                  ? `This customer has no scores in the ${snapshot} snapshot. A snapshot only covers customers who had ordered before its date.`
                  : 'No customers in this snapshot.'}
              </div>
            ) : data.rows === 0 ? (
              <div className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
                <p>No customers on this page.</p>
                <button type="button" onClick={() => onOffset(0)} className="mt-2 text-xs font-medium text-brand underline">
                  Go to the first page
                </button>
              </div>
            ) : (
              <>
                {children}
                <Pagination offset={data.offset} limit={data.limit} count={data.count} onChange={onOffset} />
              </>
            )}
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}

const idLink = (id: string) => (
  <Link to={`/customers/${id}`} className="font-mono text-xs text-brand underline-offset-2 hover:underline">
    {id}
  </Link>
)

function ScoreTable({ rows }: { rows: ScoreRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[32rem] text-left text-sm">
        <thead className="text-xs text-slate-500">
          <tr>
            <th scope="col" className="py-2 pr-4 font-medium">Customer ID</th>
            <th scope="col" className="py-2 pr-4 text-right font-medium">Score</th>
            <th scope="col" className="py-2 text-right font-medium">Percentile</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.customer_unique_id} className="border-t border-slate-100">
              <td className="py-2 pr-4">{idLink(row.customer_unique_id)}</td>
              <td className="py-2 pr-4 text-right">{row.score.toFixed(4)}</td>
              <td className="py-2 text-right">{row.percentile.toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function CompareTable({ rows }: { rows: CompareRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[44rem] text-left text-sm">
        <thead className="text-xs text-slate-500">
          <tr>
            <th scope="col" className="py-2 pr-4 font-medium">Customer ID</th>
            <th scope="col" className="py-2 pr-4 text-right font-medium">Logistic Regression score</th>
            <th scope="col" className="py-2 pr-4 text-right font-medium">Logistic Regression percentile</th>
            <th scope="col" className="py-2 pr-4 text-right font-medium">LightGBM score</th>
            <th scope="col" className="py-2 text-right font-medium">LightGBM percentile</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.customer_unique_id} className="border-t border-slate-100">
              <td className="py-2 pr-4">{idLink(row.customer_unique_id)}</td>
              <td className="py-2 pr-4 text-right">{row.logistic_score.toFixed(4)}</td>
              <td className="py-2 pr-4 text-right">{row.logistic_percentile.toFixed(1)}</td>
              <td className="py-2 pr-4 text-right">{row.lightgbm_score.toFixed(4)}</td>
              <td className="py-2 text-right">{row.lightgbm_percentile.toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function SingleScoresSection({ model, ...props }: ScoreSectionProps & { model: SingleModel }) {
  const query = useSingleScores(model, toParams(props))
  const data = query.data
  const fallbackTitle = model === 'logistic' ? 'Logistic Regression scores' : 'LightGBM scores'

  return (
    <ScoreShell
      {...props}
      title={data ? `${data.metadata.model.name}: ${data.metadata.model.role} model` : fallbackTitle}
      isPending={query.isPending}
      isError={query.isError}
      error={query.error}
      onRetry={() => void query.refetch()}
      data={
        data
          ? { count: data.count, limit: data.limit, offset: data.offset, rows: data.results.length, meta: data.metadata }
          : null
      }
    >
      {data ? <ScoreTable rows={data.results} /> : null}
    </ScoreShell>
  )
}

export function CompareScoresSection(props: ScoreSectionProps) {
  const query = useCompareScores(toParams(props))
  const data = query.data

  return (
    <ScoreShell
      {...props}
      title="Both models side by side"
      isPending={query.isPending}
      isError={query.isError}
      error={query.error}
      onRetry={() => void query.refetch()}
      data={
        data
          ? {
              count: data.count,
              limit: data.limit,
              offset: data.offset,
              rows: data.results.length,
              meta: data.metadata,
              correlation: data.metadata.rank_correlation_spearman,
            }
          : null
      }
    >
      {data ? <CompareTable rows={data.results} /> : null}
    </ScoreShell>
  )
}
