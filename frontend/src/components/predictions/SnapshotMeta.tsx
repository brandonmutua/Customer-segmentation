import type { PredictionMetaBase } from '../../types/predictions'
import { formatInt } from '../../utils/format'
import Stat from '../customer/Stat'

interface SnapshotMetaProps {
  meta: PredictionMetaBase
  /** Only for the comparison view. */
  correlation?: number
}

export default function SnapshotMeta({ meta, correlation }: SnapshotMetaProps) {
  return (
    <div className="space-y-3">
      {meta.snapshot_in_training_data ? (
        <div role="note" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          <p className="font-medium">In-sample scores</p>
          {meta.in_sample_warning ? <p className="mt-1">{meta.in_sample_warning}</p> : null}
        </div>
      ) : null}
      <dl className="grid gap-4 sm:grid-cols-3">
        <Stat label="Snapshot date" value={meta.snapshot_date} />
        <Stat label="Customers scored" value={formatInt(meta.customers_scored)} />
        {correlation !== undefined ? (
          <Stat
            label="Rank agreement between the models"
            value={correlation.toFixed(3)}
            hint="Spearman correlation: 1 means both models order customers identically"
          />
        ) : null}
      </dl>
      <p className="text-xs text-slate-600">What is scored: {meta.target}.</p>
      <p className="text-xs text-slate-600">{meta.note}</p>
    </div>
  )
}
