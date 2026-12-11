import { useState } from 'react'
import type { FormEvent } from 'react'
import type { PredictionView } from '../../types/predictions'
import { isValidCustomerId } from '../../utils/customerQuery'
import type { PredictionState } from '../../utils/predictionsQuery'
import { ORDERING_OPTIONS, defaultOrdering } from '../../utils/predictionsQuery'
import Card from '../Card'

const VIEW_OPTIONS: { value: PredictionView; label: string }[] = [
  { value: 'logistic', label: 'Logistic Regression (reference)' },
  { value: 'lightgbm', label: 'LightGBM (challenger)' },
  { value: 'compare', label: 'Compare both' },
]

interface PredictionControlsProps {
  state: PredictionState
  snapshots: string[]
  /** The snapshot actually shown (the one in the URL if valid, otherwise the latest). */
  snapshot: string
  latest: string
  onChange: (next: Partial<PredictionState>) => void
}

export default function PredictionControls({ state, snapshots, snapshot, latest, onChange }: PredictionControlsProps) {
  const [customerText, setCustomerText] = useState(state.customerId ?? '')
  const [customerError, setCustomerError] = useState<string | null>(null)

  function submitCustomer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const text = customerText.trim().toLowerCase()
    if (text === '') {
      setCustomerError(null)
      onChange({ customerId: null, offset: 0 })
      return
    }
    if (!isValidCustomerId(text)) {
      setCustomerError('A customer ID is exactly 32 characters, using only the digits 0-9 and the letters a-f.')
      return
    }
    setCustomerError(null)
    onChange({ customerId: text, offset: 0 })
  }

  const selectClass = 'mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm'

  return (
    <Card
      title="Stored scores"
      subtitle="The API returns scores it has already stored for existing customers. It cannot score new data."
    >
      <div className="space-y-4">
        <div role="group" aria-label="Model view" className="inline-flex flex-wrap gap-1 rounded-lg border border-slate-300 bg-white p-1">
          {VIEW_OPTIONS.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={state.view === option.value}
              onClick={() => onChange({ view: option.value, ordering: defaultOrdering(option.value), offset: 0 })}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                state.view === option.value ? 'bg-brand text-white' : 'text-slate-700 hover:bg-slate-100'
              }`}
            >
              {option.label}
            </button>
          ))}
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div>
            <label htmlFor="snapshot" className="block text-xs font-medium text-slate-600">
              Snapshot date
            </label>
            <select
              id="snapshot"
              value={snapshot}
              onChange={(event) =>
                onChange({ snapshot: event.target.value === latest ? null : event.target.value, offset: 0 })
              }
              className={selectClass}
            >
              {snapshots.map((date) => (
                <option key={date} value={date}>
                  {date}
                  {date === latest ? ' (latest)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="ordering" className="block text-xs font-medium text-slate-600">
              Sort by
            </label>
            <select
              id="ordering"
              value={state.ordering}
              onChange={(event) => onChange({ ordering: event.target.value, offset: 0 })}
              className={selectClass}
            >
              {ORDERING_OPTIONS[state.view].map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <form onSubmit={submitCustomer}>
            <label htmlFor="score-customer" className="block text-xs font-medium text-slate-600">
              One customer (optional)
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="score-customer"
                value={customerText}
                onChange={(event) => setCustomerText(event.target.value)}
                placeholder="32-character customer ID"
                autoComplete="off"
                spellCheck={false}
                aria-invalid={customerError !== null}
                className="min-w-0 flex-1 rounded-md border border-slate-300 px-3 py-2 font-mono text-xs"
              />
              <button type="submit" className="rounded-md bg-brand px-3 py-2 text-sm font-medium text-white hover:opacity-90">
                Show
              </button>
            </div>
            {customerError ? (
              <p role="alert" className="mt-1 text-xs text-red-700">
                {customerError}
              </p>
            ) : null}
          </form>
        </div>
      </div>
    </Card>
  )
}
