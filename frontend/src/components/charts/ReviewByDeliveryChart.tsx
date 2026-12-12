import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export interface ReviewRow {
  name: string
  value: number
}

export default function ReviewByDeliveryChart({ rows }: { rows: ReviewRow[] }) {
  return (
    <div className="h-64 w-full" role="img" aria-label="Average review score for on-time and late deliveries">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 16, right: 16, bottom: 8, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" tick={{ fontSize: 12 }} />
          {/* Review scores run from 1 to 5, so the axis always spans 0 to 5. */}
          <YAxis domain={[0, 5]} ticks={[0, 1, 2, 3, 4, 5]} width={32} tick={{ fontSize: 11 }} />
          <Tooltip formatter={(value) => Number(value).toFixed(2)} />
          <Bar
            dataKey="value"
            name="Average review score (1 to 5)"
            fill="#2563eb"
            label={{ position: 'top', fontSize: 12 }}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
