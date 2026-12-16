import { Link } from 'react-router-dom'
import { useRfmCustomers } from '../../hooks/useSegmentation'
import { PAGE_SIZE } from '../../utils/customerQuery'
import { formatBrl, formatInt } from '../../utils/format'
import SegmentListCard from '../segmentation/SegmentListCard'

interface AttentionListProps {
  segment: string
  ordering: string
  offset: number
  onOffset: (offset: number) => void
}

export default function AttentionList({ segment, ordering, offset, onOffset }: AttentionListProps) {
  const query = useRfmCustomers({ segment, limit: PAGE_SIZE, offset, ordering })
  const data = query.data

  return (
    <SegmentListCard
      title={`Customers in ${segment}`}
      subtitle="Sorted as chosen above. Spend is the payment total of delivered orders, in BRL. Scores run from 1 to 5, where 5 is best."
      isPending={query.isPending}
      isError={query.isError}
      error={query.error}
      onRetry={() => void query.refetch()}
      page={data ? { count: data.count, limit: data.limit, offset: data.offset, rows: data.results.length } : null}
      onOffset={onOffset}
    >
      {data ? (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr>
                <th scope="col" className="py-2 pr-4 font-medium">Customer ID</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Total spend</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Days since last order</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Purchase days</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Recency score</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Frequency score</th>
                <th scope="col" className="py-2 text-right font-medium">Monetary score</th>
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
                  <td className="py-2 pr-4 text-right">{formatBrl(row.monetary)}</td>
                  <td className="py-2 pr-4 text-right">{formatInt(row.recency_days)}</td>
                  <td className="py-2 pr-4 text-right">{formatInt(row.purchase_days)}</td>
                  <td className="py-2 pr-4 text-right">{row.r_score}</td>
                  <td className="py-2 pr-4 text-right">{row.f_score}</td>
                  <td className="py-2 text-right">{row.m_score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </SegmentListCard>
  )
}
