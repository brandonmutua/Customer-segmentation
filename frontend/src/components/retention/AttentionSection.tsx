import { useRetentionSummary } from '../../hooks/useReporting'
import { formatInt } from '../../utils/format'
import type { RetentionState } from '../../utils/retentionQuery'
import { ATTENTION_ORDERINGS } from '../../utils/retentionQuery'
import Card from '../Card'
import PanelBoundary from '../PanelBoundary'
import AttentionList from './AttentionList'

interface AttentionSectionProps {
  state: RetentionState
  onChange: (next: Partial<RetentionState>) => void
}

export default function AttentionSection({ state, onChange }: AttentionSectionProps) {
  const query = useRetentionSummary()
  const summary = query.data
  const attention = summary ? summary.segments.filter((s) => s.needs_attention && s.customers > 0) : []
  // Only a segment the API flags as needing attention can be shown, whatever the URL says.
  const selected = attention.find((s) => s.segment === state.segment) ?? attention[0] ?? null

  return (
    <div className="space-y-6">
      <Card
        title="Customers needing attention"
        subtitle="Two RFM segments are treated as needing attention, by a rule set for this project. The API returns no recommended actions, and none are made up here."
      >
        <PanelBoundary
          isPending={query.isPending}
          isError={query.isError}
          error={query.error}
          onRetry={() => void query.refetch()}
        >
          {summary ? (
            <div className="space-y-4">
              <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-700">{summary.attention_rule}</p>
              {attention.length === 0 ? (
                <p className="text-sm text-slate-600">No customers currently fall into a segment that needs attention.</p>
              ) : (
                <>
                  <div role="group" aria-label="Segment needing attention" className="flex flex-wrap gap-3">
                    {attention.map((s) => (
                      <button
                        key={s.segment}
                        type="button"
                        aria-pressed={selected?.segment === s.segment}
                        onClick={() => onChange({ segment: s.segment, offset: 0 })}
                        className={`rounded-lg border px-4 py-2 text-left text-sm ${
                          selected?.segment === s.segment
                            ? 'border-brand bg-blue-50'
                            : 'border-slate-300 bg-white hover:bg-slate-50'
                        }`}
                      >
                        <span className="block font-medium text-slate-900">{s.segment}</span>
                        <span className="block text-xs text-slate-600">{formatInt(s.customers)} customers</span>
                      </button>
                    ))}
                  </div>
                  {selected?.attention_description ? (
                    <p className="text-sm text-slate-700">{selected.attention_description}</p>
                  ) : null}
                  <div className="max-w-sm">
                    <label htmlFor="attention-ordering" className="block text-xs font-medium text-slate-600">
                      Sort the list by
                    </label>
                    <select
                      id="attention-ordering"
                      value={state.ordering}
                      onChange={(event) => onChange({ ordering: event.target.value, offset: 0 })}
                      className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                    >
                      {ATTENTION_ORDERINGS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </>
              )}
            </div>
          ) : null}
        </PanelBoundary>
      </Card>

      {selected ? (
        <AttentionList
          segment={selected.segment}
          ordering={state.ordering}
          offset={state.offset}
          onOffset={(offset) => onChange({ offset })}
        />
      ) : null}
    </div>
  )
}
