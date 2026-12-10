import type { CustomerRow } from '../../types/customers'
import { brlOrNa, decimalOrNa, intOrNa, textOrNa } from '../../utils/formatNullable'
import Card from '../Card'
import Stat from './Stat'

export default function ProfileCard({ profile }: { profile: CustomerRow }) {
  return (
    <Card title="Profile" subtitle="From the customer table. Amounts are in BRL.">
      <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Orders" value={intOrNa(profile.order_count)} hint="Counts orders; several orders on one day count separately" />
        <Stat label="Total spent" value={brlOrNa(profile.monetary)} />
        <Stat label="Average order value" value={brlOrNa(profile.avg_order_value)} />
        <Stat label="Average review score" value={decimalOrNa(profile.avg_review_score)} />
        <Stat label="First order" value={textOrNa(profile.first_order_date)} />
        <Stat label="Last order" value={textOrNa(profile.last_order_date)} />
        <Stat
          label="Days since last order"
          value={intOrNa(profile.recency_days)}
          hint="Measured to the dataset's reference date"
        />
      </dl>
    </Card>
  )
}
