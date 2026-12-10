import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { formatInt, formatPercent } from '../../utils/format'

export interface SegmentRow {
  name: string
  customers: number
  pctCustomers: number | null
  pctValue: number | null
}

interface SegmentBarsProps {
  rows: SegmentRow[]
  label: string
}

export default function SegmentBars({ rows, label }: SegmentBarsProps) {
  // A segment with no customers has null shares; the chart draws it as an empty bar.
  const data = rows.map((r) => ({
    name: r.name,
    pctCustomers: r.pctCustomers ?? 0,
    pctValue: r.pctValue ?? 0,
  }))

  return (
    <div>
      <div style={{ height: rows.length * 52 + 70 }} role="img" aria-label={label}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} />
            <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(value: number) => `${value}%`} />
            <YAxis type="category" dataKey="name" width={170} tick={{ fontSize: 12 }} />
            <Tooltip formatter={(value) => `${Number(value).toFixed(1)}%`} />
            <Legend />
            <Bar dataKey="pctCustomers" name="% of customers" fill="#94a3b8" />
            <Bar dataKey="pctValue" name="% of delivered revenue" fill="#2563eb" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-slate-500">
            <tr>
              <th className="py-1 pr-3 font-medium">Segment</th>
              <th className="py-1 pr-3 text-right font-medium">Customers</th>
              <th className="py-1 pr-3 text-right font-medium">% of customers</th>
              <th className="py-1 text-right font-medium">% of revenue</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.name} className="border-t border-slate-100">
                <td className="py-1 pr-3">{r.name}</td>
                <td className="py-1 pr-3 text-right">{formatInt(r.customers)}</td>
                <td className="py-1 pr-3 text-right">{formatPercent(r.pctCustomers, 2)}</td>
                <td className="py-1 text-right">{formatPercent(r.pctValue, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
