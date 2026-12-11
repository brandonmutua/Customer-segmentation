import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export interface TierShareRow {
  name: string
  pctCustomers: number
  pctValue: number
}

export default function TierShareChart({ rows }: { rows: TierShareRow[] }) {
  return (
    <div
      style={{ height: rows.length * 70 + 80 }}
      role="img"
      aria-label="Share of customers and share of total 12-month CLV by tier"
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" horizontal={false} />
          <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(value: number) => `${value}%`} />
          <YAxis type="category" dataKey="name" width={100} tick={{ fontSize: 12 }} />
          <Tooltip formatter={(value) => `${Number(value).toFixed(1)}%`} />
          <Legend />
          <Bar dataKey="pctCustomers" name="% of customers" fill="#94a3b8" />
          <Bar dataKey="pctValue" name="% of total 12-month CLV" fill="#2563eb" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
