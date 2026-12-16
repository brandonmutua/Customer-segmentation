import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { OverallOffset } from '../../types/cohorts'

export default function OverallRetentionChart({ rows }: { rows: OverallOffset[] }) {
  return (
    <div
      className="h-72 w-full"
      role="img"
      aria-label="Share of customers who bought in each later month and who had bought again by then, pooled over complete cohorts"
    >
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 24, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis
            dataKey="offset"
            tick={{ fontSize: 11 }}
            label={{ value: 'Months after the first order', position: 'insideBottom', offset: -12, fontSize: 12 }}
          />
          <YAxis width={48} tick={{ fontSize: 11 }} tickFormatter={(value: number) => `${value}%`} />
          <Tooltip
            formatter={(value) => (typeof value === 'number' ? `${value.toFixed(2)}%` : 'n/a')}
            labelFormatter={(label) => `${label} months after the first order`}
          />
          <Legend verticalAlign="top" />
          <Line type="monotone" dataKey="active_pct" name="Bought in that month" stroke="#94a3b8" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="returned_by_pct" name="Had bought again by then" stroke="#2563eb" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
