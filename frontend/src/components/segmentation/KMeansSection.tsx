import { useKMeansSummary } from '../../hooks/useSegmentation'
import type { KMeansSummaryCluster } from '../../types/segmentation'
import { formatBrl, formatInt, formatPercent } from '../../utils/format'
import Card from '../Card'
import MetricBars from '../charts/MetricBars'
import PanelBoundary from '../PanelBoundary'
import KMeansCustomerList from './KMeansCustomerList'
import SegmentSummaryTable from './SegmentSummaryTable'
import type { Column } from './SegmentSummaryTable'

const COLUMNS: Column<KMeansSummaryCluster>[] = [
  {
    header: 'Cluster',
    numeric: false,
    render: (c) => (
      <span>
        <span className="font-medium text-slate-900">{c.segment}</span>
        <span className="ml-2 text-xs text-slate-500">#{c.cluster}</span>
      </span>
    ),
  },
  { header: 'Customers', numeric: true, render: (c) => formatInt(c.customers) },
  { header: '% of customers', numeric: true, render: (c) => formatPercent(c.pct_customers, 2) },
  { header: 'Avg days since last order', numeric: true, render: (c) => c.avg_recency_days.toFixed(1) },
  { header: 'Avg spend', numeric: true, render: (c) => formatBrl(c.avg_monetary) },
  { header: 'Avg review score', numeric: true, render: (c) => c.avg_review_score.toFixed(2) },
  { header: 'Avg delivery days', numeric: true, render: (c) => c.avg_delivery_days.toFixed(1) },
  { header: 'Avg freight', numeric: true, render: (c) => formatBrl(c.avg_freight) },
  { header: '% with 2+ purchase days', numeric: true, render: (c) => formatPercent(c.pct_repeat, 2) },
  { header: '% of revenue', numeric: true, render: (c) => formatPercent(c.pct_value, 2) },
]

interface SectionProps {
  segment: string | null
  offset: number
  onSegment: (segment: string | null) => void
  onOffset: (offset: number) => void
}

export default function KMeansSection({ segment, offset, onSegment, onOffset }: SectionProps) {
  const query = useKMeansSummary()
  const summary = query.data
  const selected =
    summary && segment !== null && summary.clusters.some((c) => c.segment === segment) ? segment : null

  return (
    <div className="space-y-6">
      <Card
        title="K-Means clusters"
        subtitle="Descriptive groups found from the inputs below. Names describe each cluster's averages; clusters are not ranked and do not predict behaviour."
      >
        <PanelBoundary
          isPending={query.isPending}
          isError={query.isError}
          error={query.error}
          onRetry={() => void query.refetch()}
        >
          {summary ? (
            <div className="space-y-4">
              <SegmentSummaryTable
                rows={summary.clusters}
                columns={COLUMNS}
                rowKey={(c) => c.segment}
                canSelect={(c) => c.customers > 0}
                selectedKey={selected}
                onSelect={onSegment}
              />
              <p className="text-xs text-slate-500">
                Snapshot {summary.snapshot_date}, {formatInt(summary.customers_scored)} customers. Inputs:{' '}
                {summary.features.map((feature) => feature.replace(/_/g, ' ')).join(', ')}.{' '}
                {formatInt(summary.customers_with_imputed_inputs)} customers had a missing input filled with the
                median. {summary.note}
              </p>
            </div>
          ) : null}
        </PanelBoundary>
      </Card>

      {summary ? (
        <div className="grid gap-6 xl:grid-cols-2">
          <Card title="Average spend per customer" subtitle="BRL, delivered orders">
            <MetricBars
              label="Average spend per customer by K-Means cluster"
              rows={summary.clusters.map((c) => ({ name: c.segment, value: c.avg_monetary }))}
              formatValue={formatBrl}
            />
          </Card>
          <Card title="Average days since last order" subtitle="Measured to the snapshot date; lower means more recent">
            <MetricBars
              label="Average days since last order by K-Means cluster"
              rows={summary.clusters.map((c) => ({ name: c.segment, value: c.avg_recency_days }))}
              formatValue={(value) => String(Math.round(value))}
            />
          </Card>
        </div>
      ) : null}

      {selected ? (
        <KMeansCustomerList segment={selected} offset={offset} onOffset={onOffset} />
      ) : summary ? (
        <p className="text-sm text-slate-500">Choose &ldquo;View customers&rdquo; on a cluster to list its customers.</p>
      ) : null}
    </div>
  )
}
