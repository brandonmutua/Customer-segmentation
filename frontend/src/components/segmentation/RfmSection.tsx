import { useRfmSummary } from '../../hooks/useSegmentation'
import type { RfmSummarySegment } from '../../types/segmentation'
import { formatBrl, formatInt, formatPercent } from '../../utils/format'
import { brlOrNa, decimalOrNa } from '../../utils/formatNullable'
import Card from '../Card'
import MetricBars from '../charts/MetricBars'
import PanelBoundary from '../PanelBoundary'
import RfmCustomerList from './RfmCustomerList'
import SegmentSummaryTable from './SegmentSummaryTable'
import type { Column } from './SegmentSummaryTable'

const COLUMNS: Column<RfmSummarySegment>[] = [
  { header: 'Segment', numeric: false, render: (s) => <span className="font-medium text-slate-900">{s.segment}</span> },
  { header: 'Customers', numeric: true, render: (s) => formatInt(s.customers) },
  { header: '% of customers', numeric: true, render: (s) => formatPercent(s.pct_customers, 2) },
  { header: 'Avg days since last order', numeric: true, render: (s) => decimalOrNa(s.avg_recency_days, 1) },
  { header: 'Avg purchase days', numeric: true, render: (s) => decimalOrNa(s.avg_purchase_days) },
  { header: 'Avg spend', numeric: true, render: (s) => brlOrNa(s.avg_monetary) },
  { header: 'Total spend', numeric: true, render: (s) => brlOrNa(s.total_value) },
  { header: '% of revenue', numeric: true, render: (s) => formatPercent(s.pct_value, 2) },
]

interface SectionProps {
  segment: string | null
  offset: number
  onSegment: (segment: string | null) => void
  onOffset: (offset: number) => void
}

export default function RfmSection({ segment, offset, onSegment, onOffset }: SectionProps) {
  const query = useRfmSummary()
  const summary = query.data
  // Only a segment that really exists in the summary can be selected, whatever the URL says.
  const selected =
    summary && segment !== null && summary.segments.some((s) => s.segment === segment) ? segment : null

  return (
    <div className="space-y-6">
      <Card
        title="RFM segments"
        subtitle="Rule-based groups from how recently, how often (in purchase days) and how much a customer bought. Spend is the payment total of delivered orders, in BRL."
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
                rows={summary.segments}
                columns={COLUMNS}
                rowKey={(s) => s.segment}
                canSelect={(s) => s.customers > 0}
                selectedKey={selected}
                onSelect={onSegment}
              />
              <p className="text-xs text-slate-500">
                Snapshot {summary.snapshot_date}, {formatInt(summary.customers_scored)} customers. Frequency is
                measured in {summary.frequency_definition}. Recency is measured as {summary.recency_definition}.{' '}
                {summary.note}
              </p>
            </div>
          ) : null}
        </PanelBoundary>
      </Card>

      {summary ? (
        <div className="grid gap-6 xl:grid-cols-2">
          <Card title="Average spend per customer" subtitle="BRL, delivered orders">
            <MetricBars
              label="Average spend per customer by RFM segment"
              rows={summary.segments.map((s) => ({ name: s.segment, value: s.avg_monetary }))}
              formatValue={formatBrl}
            />
          </Card>
          <Card title="Average days since last order" subtitle="Measured to the snapshot date; lower means more recent">
            <MetricBars
              label="Average days since last order by RFM segment"
              rows={summary.segments.map((s) => ({ name: s.segment, value: s.avg_recency_days }))}
              formatValue={(value) => String(Math.round(value))}
            />
          </Card>
        </div>
      ) : null}

      {selected ? (
        <RfmCustomerList segment={selected} offset={offset} onOffset={onOffset} />
      ) : summary ? (
        <p className="text-sm text-slate-500">Choose &ldquo;View customers&rdquo; on a segment to list its customers.</p>
      ) : null}
    </div>
  )
}
