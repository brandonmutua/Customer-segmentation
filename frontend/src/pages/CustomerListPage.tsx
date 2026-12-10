import { useSearchParams } from 'react-router-dom'
import Card from '../components/Card'
import CustomerFilters from '../components/customers/CustomerFilters'
import CustomerLookup from '../components/customers/CustomerLookup'
import CustomerTable from '../components/customers/CustomerTable'
import Pagination from '../components/customers/Pagination'
import PanelBoundary from '../components/PanelBoundary'
import { useCustomerList } from '../hooks/useCustomers'
import type { ListState, SortField } from '../utils/customerQuery'
import { PAGE_SIZE, nextOrdering, parseListState, toSearchParams } from '../utils/customerQuery'
import { formatInt } from '../utils/format'

export default function CustomerListPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const state = parseListState(searchParams)

  const query = useCustomerList({
    limit: PAGE_SIZE,
    offset: state.offset,
    ordering: state.ordering,
    min_orders: state.minOrders ?? undefined,
    max_recency_days: state.maxRecencyDays ?? undefined,
  })

  // All list state lives in the URL, so the back button and shared links work.
  const update = (next: Partial<ListState>) => setSearchParams(toSearchParams({ ...state, ...next }))
  const data = query.data

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Customers</h1>
        <p className="mt-1 text-sm text-slate-600">
          Olist marketplace customers. Open one for their segments, scores and recent orders.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <CustomerLookup />
        <CustomerFilters
          key={`${state.minOrders ?? ''}-${state.maxRecencyDays ?? ''}`}
          initialMinOrders={state.minOrders}
          initialMaxRecencyDays={state.maxRecencyDays}
          onApply={(minOrders, maxRecencyDays) => update({ minOrders, maxRecencyDays, offset: 0 })}
          onReset={() => update({ minOrders: null, maxRecencyDays: null, offset: 0 })}
        />
      </div>

      <Card
        title={data ? `${formatInt(data.count)} customers` : 'Customers'}
        subtitle="Total spent is in BRL. Orders counts orders; segmentation pages count distinct purchase days."
      >
        <PanelBoundary
          isPending={query.isPending}
          isError={query.isError}
          error={query.error}
          onRetry={() => void query.refetch()}
        >
          {data && data.results.length === 0 ? (
            <div className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
              <p>No customers on this page for the current filters.</p>
              <button
                type="button"
                onClick={() => update({ offset: 0 })}
                className="mt-2 text-xs font-medium text-brand underline"
              >
                Go to the first page
              </button>
            </div>
          ) : null}
          {data && data.results.length > 0 ? (
            <>
              <CustomerTable
                rows={data.results}
                ordering={state.ordering}
                onSort={(field: SortField) => update({ ordering: nextOrdering(state.ordering, field), offset: 0 })}
                dimmed={query.isPlaceholderData}
              />
              <Pagination
                offset={data.offset}
                limit={data.limit}
                count={data.count}
                onChange={(offset) => update({ offset })}
              />
            </>
          ) : null}
        </PanelBoundary>
      </Card>
    </div>
  )
}
