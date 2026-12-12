import type { MonthlyTrendData } from '../../types/analytics'
import { missingMonths } from '../../utils/format'
import MonthlyRevenueChart from '../charts/MonthlyRevenueChart'

export default function TrendBody({ data }: { data: MonthlyTrendData }) {
  // The API returns only months that have orders. A gap between the first and last month is a month with none.
  const gaps = missingMonths(data.months.map((month) => month.month))
  return (
    <div className="space-y-3">
      <MonthlyRevenueChart months={data.months} minOrders={data.min_orders_for_complete_month} />
      {gaps.length > 0 ? (
        <p className="text-xs text-slate-500">No orders are recorded in the data for: {gaps.join(', ')}.</p>
      ) : null}
    </div>
  )
}
