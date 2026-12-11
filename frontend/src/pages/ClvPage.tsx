import { useSearchParams } from 'react-router-dom'
import ClvCustomerList from '../components/clv/ClvCustomerList'
import ClvKpis from '../components/clv/ClvKpis'
import DatasetNotice from '../components/clv/DatasetNotice'
import HoldoutCard from '../components/clv/HoldoutCard'
import TierSection from '../components/clv/TierSection'
import { useClvSummary } from '../hooks/useClv'
import type { ClvSortField, ClvState } from '../utils/clvQuery'
import { nextClvOrdering, parseClvState, toClvParams } from '../utils/clvQuery'

export default function ClvPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const state = parseClvState(searchParams)
  const summary = useClvSummary()

  // The tier filter, sort order, page and customer all live in the URL.
  const update = (next: Partial<ClvState>) => setSearchParams(toClvParams({ ...state, ...next }))

  // The tier names come from the API. A tier in the URL is only used if the summary really has it.
  const tierNames = summary.data ? summary.data.tiers.map((t) => t.tier) : []
  const tier = state.tier !== null && tierNames.includes(state.tier) ? state.tier : null

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Customer lifetime value</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Expected future revenue per customer, estimated from purchase history. This comes from the Online Retail II
          dataset, which is separate from the Olist customers in the rest of this app, so these customers cannot be
          matched to them.
        </p>
      </div>

      <DatasetNotice />
      <ClvKpis />
      <TierSection tier={tier} onTier={(next) => update({ tier: next, offset: 0 })} />

      {summary.isPending ? (
        <div aria-busy="true" className="h-40 animate-pulse rounded-xl bg-slate-100" />
      ) : (
        <ClvCustomerList
          key={state.customerId ?? ''}
          tier={tier}
          ordering={state.ordering}
          offset={state.offset}
          customerId={state.customerId}
          onSort={(field: ClvSortField) => update({ ordering: nextClvOrdering(state.ordering, field), offset: 0 })}
          onOffset={(offset) => update({ offset })}
          onClearTier={() => update({ tier: null, offset: 0 })}
          onCustomer={(customerId) => update({ customerId, offset: 0 })}
        />
      )}

      <HoldoutCard />
    </div>
  )
}
