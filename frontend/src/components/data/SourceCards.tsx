import { useDataSources } from '../../hooks/useReporting'
import type { DataTable } from '../../types/dataSources'
import { formatInt } from '../../utils/format'
import { textOrNa } from '../../utils/formatNullable'
import Card from '../Card'
import Stat from '../customer/Stat'
import PanelBoundary from '../PanelBoundary'

function tableDetail(table: DataTable): string | null {
  if (table.snapshots !== undefined) {
    return `${table.snapshots} monthly snapshots, ${textOrNa(table.first_snapshot ?? null)} to ${textOrNa(table.last_snapshot ?? null)}`
  }
  if (table.snapshot_date) return `Snapshot dated ${table.snapshot_date}`
  return null
}

export function OlistSourceCard() {
  const query = useDataSources()
  const panel = query.data?.olist
  const unavailable = panel !== undefined && panel.status === 'unavailable'
  const data = panel !== undefined && panel.status === 'available' ? panel.data : null

  return (
    <Card title="Olist marketplace data" subtitle="The main dataset behind customers, segments, scores and analytics.">
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
        unavailable={unavailable}
      >
        {data ? (
          <div className="space-y-5">
            <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="Dataset" value={data.dataset} />
              <Stat label="Orders from" value={data.period.first_order} hint={`to ${data.period.last_order}`} />
              <Stat label="Customers" value={formatInt(data.customers)} hint="With at least one order" />
              <Stat
                label="Orders"
                value={formatInt(data.orders)}
                hint={`${formatInt(data.delivered_orders)} delivered`}
              />
            </dl>
            <p className="text-xs text-slate-600">Currency: {data.currency}.</p>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[40rem] text-left text-sm">
                <thead className="text-xs text-slate-500">
                  <tr>
                    <th scope="col" className="py-2 pr-4 font-medium">Table</th>
                    <th scope="col" className="py-2 pr-4 font-medium">What it holds</th>
                    <th scope="col" className="py-2 text-right font-medium">Rows</th>
                  </tr>
                </thead>
                <tbody>
                  {data.tables.map((table) => (
                    <tr key={table.name} className="border-t border-slate-100 align-top">
                      <td className="py-2 pr-4 font-medium text-slate-900">{table.name}</td>
                      <td className="py-2 pr-4 text-slate-700">
                        {table.description}
                        {tableDetail(table) ? (
                          <span className="block text-xs text-slate-500">{tableDetail(table)}</span>
                        ) : null}
                      </td>
                      <td className="py-2 text-right">{formatInt(table.rows)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}

export function ClvSourceCard() {
  const query = useDataSources()
  const panel = query.data?.clv
  const unavailable = panel !== undefined && panel.status === 'unavailable'
  const data = panel !== undefined && panel.status === 'available' ? panel.data : null

  return (
    <Card title="Customer lifetime value data" subtitle="A separate dataset from the Olist data above.">
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
        unavailable={unavailable}
      >
        {data ? (
          <div className="space-y-3">
            <dl className="grid gap-4 sm:grid-cols-3">
              <Stat label="Dataset" value={data.dataset} />
              <Stat label="Period" value={data.data_period.start} hint={`to ${data.data_period.end}`} />
              <Stat label="Customers scored" value={formatInt(data.customers_scored)} />
            </dl>
            <p className="text-xs text-slate-600">Currency: {data.currency}.</p>
            <p className="text-xs text-slate-600">{data.note}</p>
          </div>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
