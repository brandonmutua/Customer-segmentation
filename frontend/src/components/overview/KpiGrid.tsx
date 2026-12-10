import { useOverview } from '../../hooks/useAnalytics'
import { describeError } from '../../services/api'
import type { Panel } from '../../types/analytics'
import { formatBrl, formatInt, formatPercent } from '../../utils/format'
import KpiCard from '../KpiCard'

interface PanelView<T> {
  data: T | null
  error: string | null
}

/** Combine "the request failed" and "the API says this panel is unavailable" into one view. */
function panelView<T>(panel: Panel<T> | undefined, requestError: string | null): PanelView<T> {
  if (requestError) return { data: null, error: requestError }
  if (!panel) return { data: null, error: null }
  if (panel.status === 'unavailable') {
    return { data: null, error: 'This figure is unavailable on the server.' }
  }
  return { data: panel.data, error: null }
}

export default function KpiGrid() {
  const { data, isPending, isError, error, refetch } = useOverview()
  const requestError = isError ? describeError(error) : null
  const olist = panelView(data?.olist, requestError)
  const repeat = panelView(data?.repeat_behaviour, requestError)
  const retry = () => void refetch()

  return (
    <div className="space-y-3">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Total customers"
          hint="Unique customers with at least one order"
          loading={isPending}
          error={olist.error}
          onRetry={retry}
          value={olist.data ? formatInt(olist.data.customers) : null}
        />
        <KpiCard
          label="Total revenue"
          hint="Delivered orders only, in BRL"
          loading={isPending}
          error={olist.error}
          onRetry={retry}
          value={olist.data ? formatBrl(olist.data.delivered_revenue) : null}
        />
        <KpiCard
          label="Average order value"
          hint="Average payment per delivered order, in BRL"
          loading={isPending}
          error={olist.error}
          onRetry={retry}
          value={olist.data ? formatBrl(olist.data.avg_delivered_order_value) : null}
        />
        <KpiCard
          label="Customers who bought on 2+ different days"
          hint={
            repeat.data
              ? `${formatInt(repeat.data.with_2plus_purchase_days)} of ${formatInt(repeat.data.customers)} customers`
              : 'Share of all customers with any order'
          }
          loading={isPending}
          error={repeat.error}
          onRetry={retry}
          value={repeat.data ? formatPercent(repeat.data.pct_2plus_purchase_days, 2) : null}
        />
      </div>
      {olist.data ? (
        <p className="text-xs text-slate-500">
          {olist.data.dataset}. Orders from {olist.data.period.first_order} to {olist.data.period.last_order}.
          Currency: {olist.data.currency}.
        </p>
      ) : null}
    </div>
  )
}
