import { formatInt } from '../../utils/format'

interface PaginationProps {
  offset: number
  limit: number
  count: number
  onChange: (offset: number) => void
}

export default function Pagination({ offset, limit, count, onChange }: PaginationProps) {
  const from = count === 0 ? 0 : offset + 1
  const to = Math.min(offset + limit, count)
  const buttonClass =
    'rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40'

  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
      <p className="text-xs text-slate-600">
        Showing {formatInt(from)}-{formatInt(to)} of {formatInt(count)}
      </p>
      <div className="flex gap-2">
        <button type="button" className={buttonClass} disabled={offset === 0} onClick={() => onChange(0)}>
          First
        </button>
        <button
          type="button"
          className={buttonClass}
          disabled={offset === 0}
          onClick={() => onChange(Math.max(0, offset - limit))}
        >
          Previous
        </button>
        <button
          type="button"
          className={buttonClass}
          disabled={offset + limit >= count}
          onClick={() => onChange(offset + limit)}
        >
          Next
        </button>
      </div>
    </div>
  )
}
