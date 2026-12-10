import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { MonthRow } from '../../types/analytics'
import { formatBrl, formatCompact, formatInt } from '../../utils/format'

interface ChartRow {
  month: string
  complete: number
  incomplete: number
  revenue: number
  orders: number
  deliveredOrders: number
  isComplete: boolean
}

interface MonthTooltipProps {
  active?: boolean
  payload?: ReadonlyArray<{ payload?: ChartRow }>
  minOrders: number
}

function MonthTooltip({ active, payload, minOrders }: MonthTooltipProps) {
  const row = payload?.[0]?.payload
  if (!active || !row) return null
  return (
    <div className="rounded-md border border-slate-200 bg-white p-3 text-xs shadow">
      <p className="font-semibold text-slate-900">{row.month}</p>
      <p>Delivered revenue: {formatBrl(row.revenue)}</p>
      <p>
        Orders: {formatInt(row.orders)} ({formatInt(row.deliveredOrders)} delivered)
      </p>
      {!row.isComplete ? (
        <p className="mt-1 text-slate-500">Fewer than {formatInt(minOrders)} orders: not comparable</p>
      ) : null}
    </div>
  )
}

interface MonthlyRevenueChartProps {
  months: MonthRow[]
  minOrders: number
}

export default function MonthlyRevenueChart({ months, minOrders }: MonthlyRevenueChartProps) {
  // Two stacked series, so complete and incomplete months get different colours and a legend.
  // The 0 in the other series only keeps the stack aligned; the tooltip shows the real values.
  const rows: ChartRow[] = months.map((m) => ({
    month: m.month,
    complete: m.complete_month ? m.delivered_revenue : 0,
    incomplete: m.complete_month ? 0 : m.delivered_revenue,
    revenue: m.delivered_revenue,
    orders: m.orders,
    deliveredOrders: m.delivered_orders,
    isComplete: m.complete_month,
  }))

  return (
    <div className="h-80 w-full" role="img" aria-label="Bar chart of delivered revenue by month">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 8, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="month" tick={{ fontSize: 11 }} />
          <YAxis width={56} tick={{ fontSize: 11 }} tickFormatter={(value: number) => formatCompact(value)} />
          <Tooltip content={<MonthTooltip minOrders={minOrders} />} />
          <Legend />
          <Bar dataKey="complete" stackId="revenue" name="Complete months" fill="#2563eb" />
          <Bar
            dataKey="incomplete"
            stackId="revenue"
            name={`Incomplete months (fewer than ${formatInt(minOrders)} orders)`}
            fill="#cbd5e1"
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
