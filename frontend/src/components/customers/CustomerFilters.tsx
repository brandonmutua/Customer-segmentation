import { useState } from 'react'
import type { FormEvent } from 'react'
import Card from '../Card'

interface CustomerFiltersProps {
  initialMinOrders: number | null
  initialMaxRecencyDays: number | null
  onApply: (minOrders: number | null, maxRecencyDays: number | null) => void
  onReset: () => void
}

/** Empty -> null, digits -> number, anything else -> NaN (invalid). */
function parseWhole(text: string): number | null {
  const trimmed = text.trim()
  if (trimmed === '') return null
  return /^\d+$/.test(trimmed) ? Number(trimmed) : Number.NaN
}

export default function CustomerFilters({
  initialMinOrders,
  initialMaxRecencyDays,
  onApply,
  onReset,
}: CustomerFiltersProps) {
  const [minOrders, setMinOrders] = useState(initialMinOrders === null ? '' : String(initialMinOrders))
  const [maxRecency, setMaxRecency] = useState(initialMaxRecencyDays === null ? '' : String(initialMaxRecencyDays))
  const [error, setError] = useState<string | null>(null)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const min = parseWhole(minOrders)
    const max = parseWhole(maxRecency)
    if (Number.isNaN(min) || (min !== null && min < 1)) {
      setError('Minimum orders must be a whole number of at least 1.')
      return
    }
    if (Number.isNaN(max)) {
      setError('Maximum days since last order must be a whole number (0 or more).')
      return
    }
    setError(null)
    onApply(min, max)
  }

  function reset() {
    setMinOrders('')
    setMaxRecency('')
    setError(null)
    onReset()
  }

  return (
    <Card title="Filters">
      <form onSubmit={submit} className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="min-orders" className="block text-xs font-medium text-slate-600">
              Minimum orders
            </label>
            <input
              id="min-orders"
              value={minOrders}
              onChange={(event) => setMinOrders(event.target.value)}
              inputMode="numeric"
              placeholder="e.g. 2"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="max-recency" className="block text-xs font-medium text-slate-600">
              Maximum days since last order
            </label>
            <input
              id="max-recency"
              value={maxRecency}
              onChange={(event) => setMaxRecency(event.target.value)}
              inputMode="numeric"
              placeholder="e.g. 90"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>
        {error ? (
          <p role="alert" className="text-xs text-red-700">
            {error}
          </p>
        ) : null}
        <div className="flex gap-2">
          <button type="submit" className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:opacity-90">
            Apply filters
          </button>
          <button
            type="button"
            onClick={reset}
            className="rounded-md border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
          >
            Clear
          </button>
        </div>
      </form>
    </Card>
  )
}
