import type { DeliveryData } from '../../types/insights'
import { formatInt, formatPercent } from '../../utils/format'
import ReviewByDeliveryChart from '../charts/ReviewByDeliveryChart'
import Stat from '../customer/Stat'

export default function DeliveryBody({ data }: { data: DeliveryData }) {
  return (
    <div className="space-y-4">
      <ReviewByDeliveryChart
        rows={[
          { name: 'Delivered on time', value: data.on_time.avg_review_score },
          { name: 'Delivered late', value: data.late.avg_review_score },
        ]}
      />
      <dl className="grid gap-4 sm:grid-cols-3">
        <Stat
          label="On-time orders"
          value={formatInt(data.on_time.orders)}
          hint={`${formatInt(data.on_time.reviewed_orders)} have a review score`}
        />
        <Stat
          label="Late orders"
          value={formatInt(data.late.orders)}
          hint={`${formatInt(data.late.reviewed_orders)} have a review score`}
        />
        <Stat label="Late share of delivered orders" value={formatPercent(data.late_share_pct, 2)} />
      </dl>
    </div>
  )
}
