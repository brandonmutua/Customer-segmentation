import { useClvSummary } from '../../hooks/useClv'
import { describeError } from '../../services/api'
import { formatInt } from '../../utils/format'
import { formatGbp, formatGbpWhole } from '../../utils/formatClv'
import KpiCard from '../KpiCard'

export default function ClvKpis() {
  const { data, isPending, isError, error, refetch } = useClvSummary()
  const failure = isError ? describeError(error) : null
  const retry = () => void refetch()
  const common = { loading: isPending, error: failure, onRetry: retry }

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <KpiCard
        {...common}
        label="Customers scored"
        hint={
          data
            ? `${formatInt(data.customers_without_repeat_purchases)} have no repeat purchase`
            : 'Online Retail II customers'
        }
        value={data ? formatInt(data.overall.customers) : null}
      />
      <KpiCard
        {...common}
        label="Total 6-month CLV"
        hint={data ? data.horizons.clv_6m : 'Expected revenue, not profit'}
        value={data ? formatGbpWhole(data.overall.total_clv_6m) : null}
      />
      <KpiCard
        {...common}
        label="Total 12-month CLV"
        hint={data ? data.horizons.clv_12m : 'Expected revenue, not profit'}
        value={data ? formatGbpWhole(data.overall.total_clv_12m) : null}
      />
      <KpiCard
        {...common}
        label="Median 12-month CLV"
        hint={
          data
            ? `Mean ${formatGbp(data.overall.mean_clv_12m)}. ${data.distribution_note}`
            : 'Per customer, expected revenue'
        }
        value={data ? formatGbp(data.overall.median_clv_12m) : null}
      />
    </div>
  )
}
