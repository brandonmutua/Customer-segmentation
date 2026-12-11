import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export interface MetricRow {
  name: string
  /** null for a segment with no customers: the bar is left empty, never drawn as zero. */
  value: number | null
}

interface MetricBarsProps {
  rows: MetricRow[]
  label: string
  formatValue: (value: number) => string
}

export default function MetricBars({ rows, label, formatValue }: MetricBarsProps) {
  return (
    <div style={{ height: rows.length * 44 + 60 }} role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" horizontal={false} />
          <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(value: number) => formatValue(value)} />
          <YAxis type="category" dataKey="name" width={170} tick={{ fontSize: 12 }} />
          <Tooltip formatter={(value) => (typeof value === 'number' ? formatValue(value) : 'n/a')} />
          <Bar dataKey="value" name={label} fill="#2563eb" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
