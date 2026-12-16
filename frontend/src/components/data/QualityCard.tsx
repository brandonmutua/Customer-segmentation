import { useDataSources } from '../../hooks/useReporting'
import type { CheckStatus } from '../../types/dataSources'
import Card from '../Card'
import PanelBoundary from '../PanelBoundary'

const BADGES: Record<CheckStatus, { label: string; style: string }> = {
  pass: { label: 'Pass', style: 'bg-green-100 text-green-900' },
  info: { label: 'Note', style: 'bg-blue-100 text-blue-900' },
  fail: { label: 'Fail', style: 'bg-red-100 text-red-900' },
}

export default function QualityCard() {
  const query = useDataSources()
  const panel = query.data?.quality
  const unavailable = panel !== undefined && panel.status === 'unavailable'
  const data = panel !== undefined && panel.status === 'available' ? panel.data : null

  return (
    <Card
      title="Data quality checks"
      subtitle="Consistency checks computed from the live data. A note is not a failure: it points out a gap worth knowing about."
    >
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
        unavailable={unavailable}
      >
        {data ? (
          <div className="space-y-4">
            <p className="text-sm text-slate-700">
              {data.summary.pass} passed, {data.summary.info} noted, {data.summary.fail} failed.
            </p>
            <ul className="space-y-3">
              {data.checks.map((check) => (
                <li key={check.id} className="rounded-lg border border-slate-200 p-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${BADGES[check.status].style}`}>
                      {BADGES[check.status].label}
                    </span>
                    <span className="text-sm font-medium text-slate-900">{check.title}</span>
                  </div>
                  <p className="mt-2 text-xs text-slate-600">{check.detail}</p>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
