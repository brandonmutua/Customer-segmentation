import type { ReactNode } from 'react'

export interface Column<T> {
  header: string
  numeric: boolean
  render: (row: T) => ReactNode
}

interface SegmentSummaryTableProps<T> {
  rows: T[]
  columns: Column<T>[]
  rowKey: (row: T) => string
  /** False for a segment with no customers: there is nothing to list. */
  canSelect: (row: T) => boolean
  selectedKey: string | null
  onSelect: (key: string | null) => void
}

export default function SegmentSummaryTable<T>({
  rows,
  columns,
  rowKey,
  canSelect,
  selectedKey,
  onSelect,
}: SegmentSummaryTableProps<T>) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[48rem] text-left text-sm">
        <thead className="text-xs text-slate-500">
          <tr>
            {columns.map((column) => (
              <th
                key={column.header}
                scope="col"
                className={`py-2 pr-4 font-medium ${column.numeric ? 'text-right' : ''}`}
              >
                {column.header}
              </th>
            ))}
            <th scope="col" className="py-2 font-medium">
              <span className="sr-only">Customer list</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const key = rowKey(row)
            const selected = key === selectedKey
            return (
              <tr key={key} className={`border-t border-slate-100 ${selected ? 'bg-blue-50' : ''}`}>
                {columns.map((column) => (
                  <td key={column.header} className={`py-2 pr-4 ${column.numeric ? 'text-right' : ''}`}>
                    {column.render(row)}
                  </td>
                ))}
                <td className="py-2 text-right whitespace-nowrap">
                  {canSelect(row) ? (
                    <button
                      type="button"
                      aria-pressed={selected}
                      onClick={() => onSelect(selected ? null : key)}
                      className="rounded-md border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-white"
                    >
                      {selected ? 'Hide customers' : 'View customers'}
                    </button>
                  ) : (
                    <span className="text-xs text-slate-400">No customers</span>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
