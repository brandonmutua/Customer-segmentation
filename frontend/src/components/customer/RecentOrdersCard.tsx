import type { RecentOrder } from '../../types/customers'
import { brlOrNa, decimalOrNa, intOrNa, textOrNa, timestampOrNa, yesNoOrNa } from '../../utils/formatNullable'
import Card from '../Card'

export default function RecentOrdersCard({ orders }: { orders: RecentOrder[] }) {
  // The API returns at most 10 orders, newest first. Fewer than 10 means that is all of them.
  const subtitle =
    orders.length >= 10 ? `The ${orders.length} most recent orders (not the full history)` : `${orders.length} orders on record`

  return (
    <Card title="Recent orders" subtitle={subtitle}>
      {orders.length === 0 ? (
        <p className="text-sm text-slate-600">No orders returned for this customer.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[52rem] text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr>
                <th scope="col" className="py-2 pr-4 font-medium">Purchased</th>
                <th scope="col" className="py-2 pr-4 font-medium">Order</th>
                <th scope="col" className="py-2 pr-4 font-medium">Status</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Items</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Items total</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Freight</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Payment total</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Review</th>
                <th scope="col" className="py-2 font-medium">Late</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((order) => (
                <tr key={order.order_id} className="border-t border-slate-100">
                  <td className="py-2 pr-4 whitespace-nowrap">{timestampOrNa(order.purchased_at)}</td>
                  <td className="py-2 pr-4 font-mono text-xs" title={order.order_id}>
                    {order.order_id.slice(0, 8)}
                  </td>
                  <td className="py-2 pr-4">{textOrNa(order.order_status)}</td>
                  <td className="py-2 pr-4 text-right">{intOrNa(order.items)}</td>
                  <td className="py-2 pr-4 text-right">{brlOrNa(order.items_total)}</td>
                  <td className="py-2 pr-4 text-right">{brlOrNa(order.freight_total)}</td>
                  <td className="py-2 pr-4 text-right">{brlOrNa(order.payment_total)}</td>
                  <td className="py-2 pr-4 text-right">{decimalOrNa(order.review_score, 0)}</td>
                  <td className="py-2">{yesNoOrNa(order.delivered_late)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}
