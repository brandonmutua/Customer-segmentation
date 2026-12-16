import { useState } from 'react'
import { useCohorts } from '../../hooks/useReporting'
import { formatInt, formatPercent } from '../../utils/format'
import Card from '../Card'
import OverallRetentionChart from '../charts/OverallRetentionChart'
import Stat from '../customer/Stat'
import PanelBoundary from '../PanelBoundary'
import CohortMatrix from './CohortMatrix'
import type { CohortMeasure } from './CohortMatrix'

const MEASURES: { value: CohortMeasure; label: string }[] = [
  { value: 'active', label: 'Bought in that month' },
  { value: 'returned', label: 'Had bought again by then' },
]

export default function CohortSection() {
  const query = useCohorts()
  const [measure, setMeasure] = useState<CohortMeasure>('active')
  const data = query.data

  return (
    <Card
      title="Cohort retention"
      subtitle="Customers grouped by the month of their first delivered order, and followed month by month."
    >
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
      >
        {data ? (
          <div className="space-y-6">
            <dl className="space-y-1 text-xs text-slate-600">
              <div>
                <dt className="inline font-medium text-slate-700">Cohort: </dt>
                <dd className="inline">{data.definitions.cohort}</dd>
              </div>
              <div>
                <dt className="inline font-medium text-slate-700">Bought in that month: </dt>
                <dd className="inline">{data.definitions.active}</dd>
              </div>
              <div>
                <dt className="inline font-medium text-slate-700">Had bought again by then: </dt>
                <dd className="inline">{data.definitions.returned_by}</dd>
              </div>
              <div>
                <dt className="inline font-medium text-slate-700">Scope: </dt>
                <dd className="inline">{data.definitions.scope}</dd>
              </div>
            </dl>

            <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="Customers in these cohorts" value={formatInt(data.totals.customers)} />
              <Stat
                label="Bought in a later month"
                value={formatInt(data.totals.returned_in_a_later_month)}
                hint={`${formatPercent(data.totals.returned_pct, 2)} of those customers`}
              />
              <Stat label="Last complete month" value={data.last_complete_month} />
              <Stat
                label="Customers in later cohorts"
                value={formatInt(data.totals.customers_in_later_cohorts)}
                hint="Too recent to follow, so left out"
              />
            </dl>

            <div>
              <h3 className="text-sm font-semibold text-slate-900">All complete cohorts together</h3>
              <OverallRetentionChart rows={data.overall} />
            </div>

            <div className="space-y-3">
              <h3 className="text-sm font-semibold text-slate-900">Each cohort</h3>
              <div role="group" aria-label="Measure shown in the table" className="inline-flex rounded-lg border border-slate-300 bg-white p-1">
                {MEASURES.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    aria-pressed={measure === option.value}
                    onClick={() => setMeasure(option.value)}
                    className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                      measure === option.value ? 'bg-brand text-white' : 'text-slate-700 hover:bg-slate-100'
                    }`}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              <CohortMatrix cohorts={data.cohorts} measure={measure} />
              <p className="text-xs text-slate-500">
                Cells are percentages of the cohort. +1 is the month after the first order. An empty cell means the month
                has not been observed yet, not zero. Greyed rows come from months with fewer than{' '}
                {formatInt(data.min_orders_for_complete_month)} orders and should not be compared.
              </p>
            </div>

            <ul className="list-disc space-y-1 pl-5 text-xs text-slate-600">
              {data.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
