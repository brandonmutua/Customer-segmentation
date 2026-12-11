import { Link } from 'react-router-dom'
import { useKMeansCustomers } from '../../hooks/useSegmentation'
import { PAGE_SIZE } from '../../utils/customerQuery'
import { formatBrl, formatInt } from '../../utils/format'
import { decimalOrNa } from '../../utils/formatNullable'
import SegmentListCard from './SegmentListCard'
import type { SegmentListProps } from './SegmentListCard'

export default function KMeansCustomerList({ segment, offset, onOffset }: SegmentListProps) {
  const query = useKMeansCustomers({ segment, limit: PAGE_SIZE, offset })
  const data = query.data

  return (
    <SegmentListCard
      title={`Customers in ${segment}`}
      subtitle="Ordered by customer ID: the API offers no other sort order for this list."
      isPending={query.isPending}
      isError={query.isError}
      error={query.error}
      onRetry={() => void query.refetch()}
      page={data ? { count: data.count, limit: data.limit, offset: data.offset, rows: data.results.length } : null}
      onOffset={onOffset}
    >
      {data ? (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[48rem] text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr>
                <th scope="col" className="py-2 pr-4 font-medium">Customer ID</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Days since last order</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Purchase days</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Total spend</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Avg review score</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Avg delivery days</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Avg freight</th>
                <th scope="col" className="py-2 font-medium">Input filled in</th>
              </tr>
            </thead>
            <tbody>
              {data.results.map((row) => (
                <tr key={row.customer_unique_id} className="border-t border-slate-100">
                  <td className="py-2 pr-4">
                    <Link
                      to={`/customers/${row.customer_unique_id}`}
                      className="font-mono text-xs text-brand underline-offset-2 hover:underline"
                    >
                      {row.customer_unique_id}
                    </Link>
                  </td>
                  <td className="py-2 pr-4 text-right">{formatInt(row.recency_days)}</td>
                  <td className="py-2 pr-4 text-right">{formatInt(row.purchase_days)}</td>
                  <td className="py-2 pr-4 text-right">{formatBrl(row.monetary)}</td>
                  <td className="py-2 pr-4 text-right">{decimalOrNa(row.avg_review_score)}</td>
                  <td className="py-2 pr-4 text-right">{decimalOrNa(row.avg_delivery_days)}</td>
                  <td className="py-2 pr-4 text-right">{formatBrl(row.avg_freight)}</td>
                  <td
                    className="py-2"
                    title="A missing review score or delivery time was filled with the median before the cluster was assigned"
                  >
                    {row.has_imputed_inputs ? 'Yes' : 'No'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </SegmentListCard>
  )
}
