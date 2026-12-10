import type { CustomerDetail } from '../../types/customers'
import { brlOrNa, decimalOrNa, intOrNa, textOrNa } from '../../utils/formatNullable'
import Card from '../Card'
import SectionNotice from './SectionNotice'
import Stat from './Stat'

const NOT_IN_SNAPSHOT =
  'This customer is not in the segmentation snapshot (customers without a delivered order are not included).'

interface SegmentCardsProps {
  detail: CustomerDetail
  onRetry: () => void
}

export default function SegmentCards({ detail, onRetry }: SegmentCardsProps) {
  const { rfm, kmeans, segmentation_inputs: inputs } = detail

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="RFM segment" subtitle="Rule-based group from recency, purchase days and spend">
          <SectionNotice status={detail.rfm_status} notInSnapshotText={NOT_IN_SNAPSHOT} onRetry={onRetry}>
            {rfm ? (
              <div className="space-y-4">
                <p className="text-lg font-semibold text-slate-900">{rfm.segment}</p>
                <dl className="grid grid-cols-3 gap-4">
                  <Stat label="Recency score" value={`${rfm.r_score} of 5`} />
                  <Stat label="Frequency score" value={`${rfm.f_score} of 5`} />
                  <Stat label="Monetary score" value={`${rfm.m_score} of 5`} />
                </dl>
                <p className="text-xs text-slate-500">5 is best. Frequency is measured in distinct purchase days.</p>
              </div>
            ) : null}
          </SectionNotice>
        </Card>

        <Card title="K-Means segment" subtitle="Descriptive group named from the cluster's averages">
          <SectionNotice status={detail.kmeans_status} notInSnapshotText={NOT_IN_SNAPSHOT} onRetry={onRetry}>
            {kmeans ? (
              <div className="space-y-4">
                <p className="text-lg font-semibold text-slate-900">{kmeans.segment}</p>
                <p className="text-xs text-slate-500">
                  Cluster {kmeans.cluster}. Clusters are descriptive groups, not rankings, and do not predict behaviour.
                </p>
                {kmeans.has_imputed_inputs ? (
                  <p className="rounded-md bg-amber-50 p-3 text-xs text-amber-900">
                    A missing input (review score or delivery time) was filled with the median before this cluster
                    was assigned.
                  </p>
                ) : null}
              </div>
            ) : null}
          </SectionNotice>
        </Card>
      </div>

      {inputs ? (
        <Card
          title="Segmentation snapshot inputs"
          subtitle={`Values used for the segments above, as of ${textOrNa(inputs.snapshot_date)}`}
        >
          <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Purchase days" value={intOrNa(inputs.purchase_days)} hint="Distinct purchase days (the profile counts orders)" />
            <Stat label="Orders" value={intOrNa(inputs.n_orders)} />
            <Stat label="Total spent" value={brlOrNa(inputs.monetary)} />
            <Stat label="Days since last order" value={intOrNa(inputs.recency_days)} hint="Measured to the snapshot date" />
            <Stat label="Average review score" value={decimalOrNa(inputs.avg_review_score)} />
            <Stat label="Average delivery days" value={decimalOrNa(inputs.avg_delivery_days)} />
            <Stat label="Average freight" value={brlOrNa(inputs.avg_freight)} />
          </dl>
        </Card>
      ) : null}
    </div>
  )
}
