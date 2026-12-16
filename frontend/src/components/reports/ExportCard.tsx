import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, describeError } from '../../services/api'
import { downloadExport } from '../../services/reportingService'
import type { ExportFilter, ExportItem } from '../../types/exports'
import { formatInt } from '../../utils/format'
import { saveBlob } from '../../utils/saveFile'
import Card from '../Card'

type Status =
  | { kind: 'idle' }
  | { kind: 'working' }
  | { kind: 'done'; filename: string; rows: number | null }
  | { kind: 'error'; message: string }

function initialValues(filters: ExportFilter[]): Record<string, string> {
  const values: Record<string, string> = {}
  for (const filter of filters) values[filter.name] = filter.default === null ? '' : String(filter.default)
  return values
}

/** A download error as text: the API's message, plus which filter was wrong for a validation error. */
function explain(error: unknown): string {
  if (error instanceof ApiError && error.body?.errors) {
    const parts = Object.entries(error.body.errors).map(([name, messages]) => `${name}: ${messages.join(' ')}`)
    if (parts.length > 0) return `${error.message} ${parts.join(' ')}`
  }
  return describeError(error)
}

export default function ExportCard({ item }: { item: ExportItem }) {
  const [values, setValues] = useState<Record<string, string>>(() => initialValues(item.filters))
  const [status, setStatus] = useState<Status>({ kind: 'idle' })

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setStatus({ kind: 'working' })
    const params: Record<string, string> = {}
    for (const [name, value] of Object.entries(values)) {
      if (value.trim() !== '') params[name] = value.trim()
    }
    try {
      const file = await downloadExport(item.key, params)
      saveBlob(file.blob, file.filename)
      setStatus({ kind: 'done', filename: file.filename, rows: file.rowCount })
    } catch (error) {
      setStatus({ kind: 'error', message: explain(error) })
    }
  }

  return (
    <Card title={item.title} subtitle={item.description}>
      <form onSubmit={(event) => void submit(event)} className="space-y-4">
        {item.filters.length > 0 ? (
          <div className="grid gap-4 md:grid-cols-2">
            {item.filters.map((filter) => {
              const id = `${item.key}-${filter.name}`
              return (
                <div key={filter.name}>
                  <label htmlFor={id} className="block text-xs font-medium text-slate-600">
                    <span className="font-mono">{filter.name}</span>
                    <span className="ml-2 font-normal text-slate-500">{filter.type}</span>
                  </label>
                  {filter.allowed ? (
                    <select
                      id={id}
                      value={values[filter.name] ?? ''}
                      onChange={(event) => setValues({ ...values, [filter.name]: event.target.value })}
                      className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                    >
                      {!filter.required && filter.default === null ? <option value="">Any</option> : null}
                      {filter.allowed.map((value) => (
                        <option key={value} value={value}>
                          {value}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      id={id}
                      value={values[filter.name] ?? ''}
                      onChange={(event) => setValues({ ...values, [filter.name]: event.target.value })}
                      placeholder="Any"
                      autoComplete="off"
                      spellCheck={false}
                      className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                    />
                  )}
                </div>
              )
            })}
          </div>
        ) : null}

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={status.kind === 'working'}
            className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
          >
            {status.kind === 'working' ? 'Preparing the file...' : 'Download CSV'}
          </button>
          {status.kind === 'done' ? (
            <p role="status" className="text-sm text-green-800">
              Downloaded {status.filename}
              {status.rows !== null ? ` (${formatInt(status.rows)} rows)` : ''}.
            </p>
          ) : null}
        </div>
        {status.kind === 'error' ? (
          <p role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {status.message}
          </p>
        ) : null}
      </form>

      <details className="mt-4">
        <summary className="cursor-pointer text-sm font-medium text-slate-700">
          Columns ({item.columns.length}) and notes
        </summary>
        <dl className="mt-3 space-y-2 text-xs">
          {item.columns.map((column) => (
            <div key={column.name}>
              <dt className="inline font-mono text-slate-900">{column.name}</dt>
              <dd className="inline text-slate-600">: {column.description}</dd>
            </div>
          ))}
        </dl>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-600">
          {item.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </details>
    </Card>
  )
}
