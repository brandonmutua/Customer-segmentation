import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { formatGbp, formatGbpCompact } from '../../utils/formatClv'

export interface TierSpreadRow {
  name: string
  median: number
  mean: number
}

export default function TierSpreadChart({ rows }: { rows: TierSpreadRow[] }) {
  return (
    <div className="h-72 w-full" role="img" aria-label="Median and mean 12-month CLV by tier">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 8, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" tick={{ fontSize: 12 }} />
          <YAxis width={64} tick={{ fontSize: 11 }} tickFormatter={(value: number) => formatGbpCompact(value)} />
          <Tooltip formatter={(value) => formatGbp(Number(value))} />
          <Legend />
          <Bar dataKey="median" name="Median 12-month CLV" fill="#2563eb" />
          <Bar dataKey="mean" name="Mean 12-month CLV" fill="#94a3b8" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
