import { useInsights } from '../../hooks/useAnalytics'
import { missingMonths } from '../../utils/format'
import { findMonthlyTrend } from '../../utils/insights'
import Card from '../Card'
import MonthlyRevenueChart from '../charts/MonthlyRevenueChart'
import PanelBoundary from '../PanelBoundary'

export default function RevenueTrendCard() {
  const query = useInsights()
  const trend = query.data ? findMonthlyTrend(query.data.insights) : undefined
  const unavailable = query.data !== undefined && (trend === undefined || trend.status === 'unavailable')

  return (
    <Card
      title="Monthly revenue"
      subtitle="Delivered orders only, in BRL. Grey bars are months with too few orders to compare."
    >
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
        unavailable={unavailable}
      >
        {trend && trend.status === 'available' ? (
          <div className="space-y-3">
            <MonthlyRevenueChart
              months={trend.data.months}
              minOrders={trend.data.min_orders_for_complete_month}
            />
            <p className="text-sm text-slate-700">{trend.statement}</p>
            {(() => {
              const gaps = missingMonths(trend.data.months.map((m) => m.month))
              return gaps.length > 0 ? (
                <p className="text-xs text-slate-500">No orders are recorded in the data for: {gaps.join(', ')}.</p>
              ) : null
            })()}
            <p className="text-xs text-slate-500">{trend.caveat}</p>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
