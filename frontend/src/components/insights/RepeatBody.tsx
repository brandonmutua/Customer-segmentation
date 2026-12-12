import type { RepeatPanelData } from '../../types/analytics'
import { formatInt, formatPercent } from '../../utils/format'
import Stat from '../customer/Stat'

export default function RepeatBody({ data }: { data: RepeatPanelData }) {
  return (
    <div className="space-y-4">
      <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Customers with any order" value={formatInt(data.customers)} />
        <Stat
          label="Bought on 2+ different days"
          value={formatInt(data.with_2plus_purchase_days)}
          hint={`${formatPercent(data.pct_2plus_purchase_days, 2)} of customers`}
        />
        <Stat
          label="Placed 2+ orders"
          value={formatInt(data.with_2plus_orders)}
          hint={`${formatPercent(data.pct_2plus_orders, 2)} of customers`}
        />
        <Stat
          label="Several orders on one day only"
          value={formatInt(data.multi_order_same_day_only)}
          hint="Counted once as purchase days"
        />
      </dl>
      <dl className="space-y-1 text-xs text-slate-600">
        <div>
          <dt className="inline font-medium text-slate-700">Orders: </dt>
          <dd className="inline">{data.definitions.orders}</dd>
        </div>
        <div>
          <dt className="inline font-medium text-slate-700">Purchase days: </dt>
          <dd className="inline">{data.definitions.purchase_days}</dd>
        </div>
        <div>
          <dt className="inline font-medium text-slate-700">Scope: </dt>
          <dd className="inline">{data.definitions.scope}</dd>
        </div>
      </dl>
    </div>
  )
}
