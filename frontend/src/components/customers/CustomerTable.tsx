import { Link } from 'react-router-dom'
import type { CustomerRow } from '../../types/customers'
import type { SortField } from '../../utils/customerQuery'
import { brlOrNa, decimalOrNa, intOrNa, textOrNa } from '../../utils/formatNullable'

interface Column {
  label: string
  field?: SortField
  numeric: boolean
}

const COLUMNS: Column[] = [
  { label: 'Customer ID', field: 'customer_unique_id', numeric: false },
  { label: 'Orders', field: 'order_count', numeric: true },
  { label: 'Total spent', field: 'monetary', numeric: true },
  { label: 'Avg order value', numeric: true },
  { label: 'Avg review score', numeric: true },
  { label: 'First order', numeric: false },
  { label: 'Last order', numeric: false },
  { label: 'Days since last order', field: 'recency_days', numeric: true },
]

function ariaSort(ordering: string, field: SortField): 'ascending' | 'descending' | 'none' {
  if (ordering === field) return 'ascending'
  if (ordering === `-${field}`) return 'descending'
  return 'none'
}

interface CustomerTableProps {
  rows: CustomerRow[]
  ordering: string
  onSort: (field: SortField) => void
  /** True while the next page loads and the previous rows are still shown. */
  dimmed: boolean
}

export default function CustomerTable({ rows, ordering, onSort, dimmed }: CustomerTableProps) {
  return (
    <div className={`overflow-x-auto ${dimmed ? 'opacity-60 transition-opacity' : ''}`}>
      <table className="w-full min-w-[56rem] text-left text-sm">
        <thead className="text-xs text-slate-500">
          <tr>
            {COLUMNS.map((column) => (
              <th
                key={column.label}
                scope="col"
                aria-sort={column.field ? ariaSort(ordering, column.field) : undefined}
                className={`py-2 pr-4 font-medium ${column.numeric ? 'text-right' : ''}`}
              >
                {column.field ? (
                  <button
                    type="button"
                    onClick={() => onSort(column.field as SortField)}
                    className="font-medium hover:text-slate-900"
                  >
                    {column.label}
                    {ordering === column.field ? ' ↑' : ordering === `-${column.field}` ? ' ↓' : ''}
                  </button>
                ) : (
                  column.label
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.customer_unique_id} className="border-t border-slate-100">
              <td className="py-2 pr-4">
                <Link
                  to={`/customers/${row.customer_unique_id}`}
                  className="font-mono text-xs text-brand underline-offset-2 hover:underline"
                >
                  {row.customer_unique_id}
                </Link>
              </td>
              <td className="py-2 pr-4 text-right">{intOrNa(row.order_count)}</td>
              <td className="py-2 pr-4 text-right">{brlOrNa(row.monetary)}</td>
              <td className="py-2 pr-4 text-right">{brlOrNa(row.avg_order_value)}</td>
              <td className="py-2 pr-4 text-right">{decimalOrNa(row.avg_review_score)}</td>
              <td className="py-2 pr-4">{textOrNa(row.first_order_date)}</td>
              <td className="py-2 pr-4">{textOrNa(row.last_order_date)}</td>
              <td className="py-2 pr-4 text-right">{intOrNa(row.recency_days)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
