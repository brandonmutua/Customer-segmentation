import { useDataSources } from '../../hooks/useReporting'
import { formatBrl, formatInt } from '../../utils/format'
import { textOrNa } from '../../utils/formatNullable'
import { formatUtc } from '../../utils/formatTime'
import Card from '../Card'
import Stat from '../customer/Stat'
import PanelBoundary from '../PanelBoundary'

function badge(recorded: boolean, matches: boolean | null): { label: string; style: string } {
  if (!recorded) return { label: 'No refresh recorded', style: 'bg-slate-200 text-slate-700' }
  if (matches === true) return { label: 'Matches the current data', style: 'bg-green-100 text-green-900' }
  if (matches === false) return { label: 'Differs from the current data', style: 'bg-amber-100 text-amber-900' }
  return { label: 'Not compared with the current data', style: 'bg-slate-200 text-slate-700' }
}

export default function FreshnessCard() {
  const query = useDataSources()
  const panel = query.data?.freshness
  const unavailable = panel !== undefined && panel.status === 'unavailable'
  const data = panel !== undefined && panel.status === 'available' ? panel.data : null
  const state = data ? badge(data.recorded, data.matches_current_data) : null

  return (
    <Card
      title="Data freshness"
      subtitle="When the pipeline last recorded a data refresh, and whether the current data still matches that record."
    >
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
        unavailable={unavailable}
      >
        {data && state ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${state.style}`}>{state.label}</span>
              {data.recorded ? <span className="text-sm text-slate-700">Recorded {formatUtc(data.recorded_at)}</span> : null}
            </div>
            {data.note ? <p className="text-sm text-slate-700">Note: {data.note}</p> : null}
            {data.differences.length > 0 ? (
              <p className="text-sm text-amber-900">Figures that differ from the record: {data.differences.join(', ')}.</p>
            ) : null}
            {data.recorded_figures ? (
              <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Stat label="Orders when recorded" value={formatInt(data.recorded_figures.orders)} />
                <Stat label="Customer summary rows" value={formatInt(data.recorded_figures.customer_summary_rows)} />
                <Stat label="Segmentation rows" value={formatInt(data.recorded_figures.segmentation_rows)} />
                <Stat label="Repeat-purchase feature rows" value={formatInt(data.recorded_figures.feature_rows)} />
                <Stat label="Delivered revenue" value={formatBrl(data.recorded_figures.delivered_revenue)} />
                <Stat label="Segmentation snapshot" value={textOrNa(data.recorded_figures.segmentation_snapshot_date)} />
                <Stat label="Latest score snapshot" value={textOrNa(data.recorded_figures.last_feature_snapshot)} />
              </dl>
            ) : null}
            <p className="text-xs text-slate-600">{data.explanation}</p>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
