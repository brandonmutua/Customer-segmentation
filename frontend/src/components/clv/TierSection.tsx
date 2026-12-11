import { useClvSummary } from '../../hooks/useClv'
import type { ClvTierSummary } from '../../types/clv'
import { formatInt, formatPercent } from '../../utils/format'
import { formatGbp, formatGbpWhole } from '../../utils/formatClv'
import Card from '../Card'
import TierShareChart from '../charts/TierShareChart'
import TierSpreadChart from '../charts/TierSpreadChart'
import PanelBoundary from '../PanelBoundary'
import SegmentSummaryTable from '../segmentation/SegmentSummaryTable'
import type { Column } from '../segmentation/SegmentSummaryTable'

const COLUMNS: Column<ClvTierSummary>[] = [
  { header: 'Tier', numeric: false, render: (t) => <span className="font-medium text-slate-900">{t.tier}</span> },
  { header: 'Customers', numeric: true, render: (t) => formatInt(t.customers) },
  { header: '% of customers', numeric: true, render: (t) => formatPercent(t.pct_customers, 2) },
  { header: 'Total 12-month CLV', numeric: true, render: (t) => formatGbpWhole(t.total_clv_12m) },
  { header: '% of total CLV', numeric: true, render: (t) => formatPercent(t.pct_of_total_clv_12m, 2) },
  { header: 'Median', numeric: true, render: (t) => formatGbp(t.median_clv_12m) },
  { header: 'Mean', numeric: true, render: (t) => formatGbp(t.mean_clv_12m) },
  { header: 'Lowest', numeric: true, render: (t) => formatGbp(t.min_clv_12m) },
  { header: 'Highest', numeric: true, render: (t) => formatGbp(t.max_clv_12m) },
  { header: 'No repeat purchase', numeric: true, render: (t) => formatInt(t.customers_without_repeat_purchases) },
]

interface TierSectionProps {
  /** The validated tier filter, or null. */
  tier: string | null
  onTier: (tier: string | null) => void
}

export default function TierSection({ tier, onTier }: TierSectionProps) {
  const query = useClvSummary()
  const summary = query.data

  return (
    <div className="space-y-6">
      <Card
        title="CLV by tier"
        subtitle="Customers are ranked by 12-month CLV and split into the top 10%, the next 40% and the bottom 50%. 12-month CLV is an extrapolation beyond the validated 180 days."
      >
        <PanelBoundary
          isPending={query.isPending}
          isError={query.isError}
          error={query.error}
          onRetry={() => void query.refetch()}
        >
          {summary ? (
            <SegmentSummaryTable
              rows={summary.tiers}
              columns={COLUMNS}
              rowKey={(t) => t.tier}
              canSelect={(t) => t.customers > 0}
              selectedKey={tier}
              onSelect={onTier}
            />
          ) : null}
        </PanelBoundary>
      </Card>

      {summary ? (
        <div className="grid gap-6 xl:grid-cols-2">
          <Card title="Where the value sits" subtitle="Share of customers versus share of total 12-month CLV">
            <TierShareChart
              rows={summary.tiers.map((t) => ({
                name: t.tier,
                pctCustomers: t.pct_customers,
                pctValue: t.pct_of_total_clv_12m,
              }))}
            />
          </Card>
          <Card title="Median versus mean" subtitle="A mean far above the median shows a few very large customers">
            <TierSpreadChart
              rows={summary.tiers.map((t) => ({
                name: t.tier,
                median: t.median_clv_12m,
                mean: t.mean_clv_12m,
              }))}
            />
          </Card>
        </div>
      ) : null}
    </div>
  )
}
