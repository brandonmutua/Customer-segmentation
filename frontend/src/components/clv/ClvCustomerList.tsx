import { useState } from 'react'
import type { FormEvent } from 'react'
import { useClvCustomers } from '../../hooks/useClv'
import type { ClvCustomer, SpendBasis } from '../../types/clv'
import type { ClvSortField } from '../../utils/clvQuery'
import { isValidClvCustomerId } from '../../utils/clvQuery'
import { PAGE_SIZE } from '../../utils/customerQuery'
import { formatInt } from '../../utils/format'
import { formatFraction, formatGbp } from '../../utils/formatClv'
import Card from '../Card'
import Pagination from '../customers/Pagination'
import PanelBoundary from '../PanelBoundary'

interface Column {
  label: string
  field?: ClvSortField
  numeric: boolean
}

const COLUMNS: Column[] = [
  { label: 'Customer ID', field: 'customer_id', numeric: false },
  { label: 'Tier', numeric: false },
  { label: '12-month CLV', field: 'clv_12m', numeric: true },
  { label: '6-month CLV', field: 'clv_6m', numeric: true },
  { label: 'Expected order value', numeric: true },
  { label: 'Probability still active', field: 'p_alive', numeric: true },
  { label: 'Repeat purchase days', numeric: true },
  { label: 'Days since last purchase', numeric: true },
  { label: 'Historical revenue', field: 'historical_revenue', numeric: true },
]

const SPEND_BASIS_LABEL: Record<SpendBasis, string> = {
  own_repeat_average: "Customer's own repeat average",
  estimated_from_first_purchase: 'Estimated from first purchase',
}

function ariaSort(ordering: string, field: ClvSortField): 'ascending' | 'descending' | 'none' {
  if (ordering === field) return 'ascending'
  if (ordering === `-${field}`) return 'descending'
  return 'none'
}

function ClvTable({
  rows,
  ordering,
  onSort,
}: {
  rows: ClvCustomer[]
  ordering: string
  onSort: (field: ClvSortField) => void
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[64rem] text-left text-sm">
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
                    onClick={() => onSort(column.field as ClvSortField)}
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
            <tr key={row.customer_id} className="border-t border-slate-100 align-top">
              <td className="py-2 pr-4 font-mono text-xs" title="Online Retail II customer number (not linkable to Olist customers)">
                {row.customer_id}
              </td>
              <td className="py-2 pr-4">{row.tier}</td>
              <td className="py-2 pr-4 text-right">{formatGbp(row.clv_12m)}</td>
              <td className="py-2 pr-4 text-right">{formatGbp(row.clv_6m)}</td>
              <td className="py-2 pr-4 text-right">
                {formatGbp(row.expected_order_value)}
                <span className="block text-xs text-slate-500">{SPEND_BASIS_LABEL[row.spend_basis]}</span>
              </td>
              <td className="py-2 pr-4 text-right">{formatFraction(row.p_alive)}</td>
              <td className="py-2 pr-4 text-right">{formatInt(row.repeat_purchase_days)}</td>
              <td className="py-2 pr-4 text-right">{formatInt(row.days_since_last_purchase)}</td>
              <td className="py-2 pr-4 text-right">{formatGbp(row.historical_revenue)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

interface ClvCustomerListProps {
  tier: string | null
  ordering: string
  offset: number
  customerId: number | null
  onSort: (field: ClvSortField) => void
  onOffset: (offset: number) => void
  onClearTier: () => void
  onCustomer: (id: number | null) => void
}

export default function ClvCustomerList({
  tier,
  ordering,
  offset,
  customerId,
  onSort,
  onOffset,
  onClearTier,
  onCustomer,
}: ClvCustomerListProps) {
  const query = useClvCustomers({
    limit: PAGE_SIZE,
    offset,
    ordering,
    tier: tier ?? undefined,
    customer_id: customerId ?? undefined,
  })
  const data = query.data
  const [text, setText] = useState(customerId === null ? '' : String(customerId))
  const [inputError, setInputError] = useState<string | null>(null)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = text.trim()
    if (value === '') {
      setInputError(null)
      onCustomer(null)
      return
    }
    if (!isValidClvCustomerId(value)) {
      setInputError('A customer number is a whole number of up to 9 digits.')
      return
    }
    setInputError(null)
    onCustomer(Number(value))
  }

  return (
    <Card
      title={tier ? `Customers in the ${tier} tier` : 'Customers'}
      subtitle="Online Retail II customers, not linked to the Olist customers elsewhere in this app. Amounts are expected revenue, not profit."
    >
      <div className="space-y-4">
        <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row sm:items-start">
          <div className="flex-1">
            <label htmlFor="clv-customer" className="block text-xs font-medium text-slate-600">
              One customer (optional)
            </label>
            <input
              id="clv-customer"
              value={text}
              onChange={(event) => setText(event.target.value)}
              inputMode="numeric"
              placeholder="Customer number, for example 12347"
              autoComplete="off"
              aria-invalid={inputError !== null}
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
            {inputError ? (
              <p role="alert" className="mt-1 text-xs text-red-700">
                {inputError}
              </p>
            ) : null}
          </div>
          <button
            type="submit"
            className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:opacity-90 sm:mt-5"
          >
            Show
          </button>
        </form>

        {tier ? (
          <p className="text-sm text-slate-700">
            Filtered to the {tier} tier.{' '}
            <button type="button" onClick={onClearTier} className="text-xs font-medium text-brand underline">
              Show all tiers
            </button>
          </p>
        ) : null}
        {customerId !== null ? (
          <p className="text-sm text-slate-700">
            Showing customer {customerId}.{' '}
            <button type="button" onClick={() => onCustomer(null)} className="text-xs font-medium text-brand underline">
              Show all customers
            </button>
          </p>
        ) : null}

        <PanelBoundary
          isPending={query.isPending}
          isError={query.isError}
          error={query.error}
          onRetry={() => void query.refetch()}
        >
          {data && data.count === 0 ? (
            <div className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
              {customerId !== null
                ? 'No customer with this number in the CLV dataset (or not in the selected tier).'
                : 'No customers match.'}
            </div>
          ) : null}
          {data && data.count > 0 && data.results.length === 0 ? (
            <div className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
              <p>No customers on this page.</p>
              <button type="button" onClick={() => onOffset(0)} className="mt-2 text-xs font-medium text-brand underline">
                Go to the first page
              </button>
            </div>
          ) : null}
          {data && data.results.length > 0 ? (
            <div className="space-y-3">
              <ClvTable rows={data.results} ordering={ordering} onSort={onSort} />
              <Pagination offset={data.offset} limit={data.limit} count={data.count} onChange={onOffset} />
              <div className="space-y-1 text-xs text-slate-500">
                <p>
                  {data.metadata.dataset}. Currency: {data.metadata.currency}.
                </p>
                <p>6-month CLV: {data.metadata.horizons.clv_6m}.</p>
                <p>12-month CLV: {data.metadata.horizons.clv_12m}.</p>
                <p>{data.metadata.spend_basis_note}</p>
                <p>
                  Probability still active is the model&apos;s estimate, between 0 and 1, that the customer has not
                  stopped buying. It is not a guarantee.
                </p>
              </div>
            </div>
          ) : null}
        </PanelBoundary>
      </div>
    </Card>
  )
}
