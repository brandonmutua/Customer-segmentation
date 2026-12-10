import { useOverview } from '../../hooks/useAnalytics'
import { formatInt } from '../../utils/format'
import Card from '../Card'
import PanelBoundary from '../PanelBoundary'
import SegmentBars from '../charts/SegmentBars'

export default function SegmentationSection() {
  const query = useOverview()
  const panel = query.data?.segmentation
  const unavailable = panel !== undefined && panel.status === 'unavailable'
  const segmentation = panel !== undefined && panel.status === 'available' ? panel.data : null
  const retry = () => void query.refetch()

  const boundary = {
    isPending: query.isPending,
    isError: query.isError,
    error: query.error,
    onRetry: retry,
    unavailable,
  }

  return (
    <div className="space-y-3">
      {segmentation ? <p className="text-xs text-slate-500">{segmentation.scope}</p> : null}
      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="RFM segments" subtitle="Rule-based groups from recency, purchase days and spend">
          <PanelBoundary {...boundary}>
            {segmentation ? (
              <div className="space-y-3">
                <SegmentBars
                  label="RFM segments: share of customers and of delivered revenue"
                  rows={segmentation.rfm.segments.map((s) => ({
                    name: s.segment,
                    customers: s.customers,
                    pctCustomers: s.pct_customers,
                    pctValue: s.pct_value,
                  }))}
                />
                <p className="text-xs text-slate-500">
                  Snapshot {segmentation.rfm.snapshot_date}, {formatInt(segmentation.rfm.customers_scored)} customers.
                  Frequency is measured in {segmentation.rfm.frequency_definition}.
                </p>
              </div>
            ) : null}
          </PanelBoundary>
        </Card>

        <Card title="K-Means clusters" subtitle="Descriptive groups named from each cluster's averages">
          <PanelBoundary {...boundary}>
            {segmentation ? (
              <div className="space-y-3">
                <SegmentBars
                  label="K-Means clusters: share of customers and of delivered revenue"
                  rows={segmentation.kmeans.clusters.map((c) => ({
                    name: c.segment,
                    customers: c.customers,
                    pctCustomers: c.pct_customers,
                    pctValue: c.pct_value,
                  }))}
                />
                <p className="text-xs text-slate-500">
                  Snapshot {segmentation.kmeans.snapshot_date}, {formatInt(segmentation.kmeans.customers_scored)}{' '}
                  customers. {segmentation.kmeans.note}
                </p>
              </div>
            ) : null}
          </PanelBoundary>
        </Card>
      </div>
    </div>
  )
}
