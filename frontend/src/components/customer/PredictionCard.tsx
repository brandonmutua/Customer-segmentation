import type { CustomerDetail } from '../../types/customers'
import Card from '../Card'
import SectionNotice from './SectionNotice'
import Stat from './Stat'

interface ModelScoreProps {
  name: string
  role: string
  score: number
  percentile: number
}

function ModelScore({ name, role, score, percentile }: ModelScoreProps) {
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <p className="text-sm font-semibold text-slate-900">{name}</p>
      <p className="text-xs text-slate-500">{role}</p>
      <dl className="mt-3 grid grid-cols-2 gap-3">
        <Stat label="Score" value={score.toFixed(4)} />
        <Stat label="Percentile" value={percentile.toFixed(1)} />
      </dl>
    </div>
  )
}

interface PredictionCardProps {
  detail: CustomerDetail
  onRetry: () => void
}

export default function PredictionCard({ detail, onRetry }: PredictionCardProps) {
  const predictions = detail.predictions
  return (
    <Card
      title="Repeat-purchase scores"
      subtitle="Ranking scores for buying again within 180 days of the snapshot date. They are not probabilities."
    >
      <SectionNotice
        status={detail.predictions_status}
        notInSnapshotText="This customer has no scores in the latest snapshot (they had not ordered before it)."
        onRetry={onRetry}
      >
        {predictions ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-slate-600">As of {predictions.snapshot_date}</span>
              {predictions.snapshot_in_training_data ? (
                <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900">
                  In-sample
                </span>
              ) : null}
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <ModelScore
                name="Logistic Regression"
                role="Reference model"
                score={predictions.logistic_score}
                percentile={predictions.logistic_percentile}
              />
              <ModelScore
                name="LightGBM"
                role="Challenger model (not promoted)"
                score={predictions.lightgbm_score}
                percentile={predictions.lightgbm_percentile}
              />
            </div>
            <p className="text-xs text-slate-500">
              Percentile ranks this customer among the customers in the snapshot (100 = highest score).
            </p>
            <p className="text-xs text-slate-600">{predictions.note}</p>
          </div>
        ) : null}
      </SectionNotice>
    </Card>
  )
}
