import { useDataSources } from '../../hooks/useReporting'
import { formatInt } from '../../utils/format'
import { intOrNa, textOrNa } from '../../utils/formatNullable'
import Card from '../Card'
import Stat from '../customer/Stat'
import PanelBoundary from '../PanelBoundary'

export default function ModelsCard() {
  const query = useDataSources()
  const panel = query.data?.models
  const unavailable = panel !== undefined && panel.status === 'unavailable'
  const data = panel !== undefined && panel.status === 'available' ? panel.data : null

  return (
    <Card title="Models" subtitle="What the served models were built from. Model performance is on the Repeat purchase page.">
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
        unavailable={unavailable}
      >
        {data ? (
          <div className="space-y-5">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Repeat-purchase models</h3>
              <dl className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Stat label="Reference model" value={data.repeat_purchase.reference_model} />
                <Stat label="Challenger model" value={data.repeat_purchase.challenger_model} hint="Not promoted" />
                <Stat label="Training rows" value={intOrNa(data.repeat_purchase.train_rows)} />
                <Stat label="Training rows that bought again" value={intOrNa(data.repeat_purchase.train_positives)} />
              </dl>
              <p className="mt-3 text-xs text-slate-600">
                Fitted on {data.repeat_purchase.trained_on_snapshots.length} monthly snapshots:{' '}
                {data.repeat_purchase.trained_on_snapshots.join(', ')}. Model files created{' '}
                {data.repeat_purchase.created_at === null ? 'n/a' : data.repeat_purchase.created_at.slice(0, 10)}.
              </p>
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Segmentation</h3>
              <dl className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Stat label="K-Means clusters" value={String(data.kmeans.clusters)} />
                <Stat label="RFM customers fitted" value={formatInt(data.rfm.customers_fitted)} />
              </dl>
              <p className="mt-3 text-xs text-slate-600">
                K-Means inputs: {data.kmeans.features.map((feature) => feature.replace(/_/g, ' ')).join(', ')}.
                {' '}RFM uses fixed score boundaries saved with the model files ({textOrNa('rule-based segments')}).
              </p>
            </div>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
