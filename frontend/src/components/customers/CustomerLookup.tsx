import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { isValidCustomerId } from '../../utils/customerQuery'
import Card from '../Card'

export default function CustomerLookup() {
  const navigate = useNavigate()
  const [value, setValue] = useState('')
  const [error, setError] = useState<string | null>(null)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    // Customer IDs are lowercase hex, so trimming and lowercasing a pasted value is safe.
    const id = value.trim().toLowerCase()
    if (!isValidCustomerId(id)) {
      setError('A customer ID is exactly 32 characters, using only the digits 0-9 and the letters a-f.')
      return
    }
    setError(null)
    void navigate(`/customers/${id}`)
  }

  return (
    <Card title="Find a customer" subtitle="Exact ID lookup. The API does not support searching by name or partial ID.">
      <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row sm:items-start">
        <div className="flex-1">
          <label htmlFor="customer-id" className="sr-only">
            Customer ID
          </label>
          <input
            id="customer-id"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder="32-character customer ID"
            autoComplete="off"
            spellCheck={false}
            aria-invalid={error !== null}
            aria-describedby={error ? 'customer-id-error' : undefined}
            className="w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-sm"
          />
          {error ? (
            <p id="customer-id-error" role="alert" className="mt-1 text-xs text-red-700">
              {error}
            </p>
          ) : null}
        </div>
        <button type="submit" className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:opacity-90">
          Open customer
        </button>
      </form>
    </Card>
  )
}
