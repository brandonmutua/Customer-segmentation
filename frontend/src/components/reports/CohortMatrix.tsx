import type { CohortMonth, CohortRow } from '../../types/cohorts'
import { formatInt } from '../../utils/format'

export type CohortMeasure = 'active' | 'returned'

const value = (month: CohortMonth, measure: CohortMeasure) =>
  measure === 'active' ? month.active_pct : month.returned_by_pct

interface CohortMatrixProps {
  cohorts: CohortRow[]
  measure: CohortMeasure
}

export default function CohortMatrix({ cohorts, measure }: CohortMatrixProps) {
  const offsets = Math.max(0, ...cohorts.map((cohort) => cohort.months.length))
  // Colours scale to the largest value among complete cohorts, so small percentages stay visible.
  const peak = Math.max(
    0.0001,
    ...cohorts.filter((cohort) => cohort.complete_cohort).flatMap((cohort) => cohort.months.map((m) => value(m, measure) ?? 0)),
  )

  return (
    <div className="overflow-x-auto">
      <table className="text-left text-xs" style={{ minWidth: `${12 + offsets * 3.2}rem` }}>
        <thead className="text-slate-500">
          <tr>
            <th scope="col" className="py-2 pr-3 font-medium">First order month</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">Customers</th>
            {Array.from({ length: offsets }, (_, index) => (
              <th key={index} scope="col" className="px-1 py-2 text-right font-medium">
                +{index + 1}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {cohorts.map((cohort) => (
            <tr key={cohort.cohort_month} className={`border-t border-slate-100 ${cohort.complete_cohort ? '' : 'text-slate-400'}`}>
              <th scope="row" className="py-1.5 pr-3 font-medium">
                {cohort.cohort_month}
                {cohort.complete_cohort ? null : <span className="ml-1 font-normal">(few orders)</span>}
              </th>
              <td className="py-1.5 pr-3 text-right">{formatInt(cohort.customers)}</td>
              {Array.from({ length: offsets }, (_, index) => {
                const month = cohort.months[index]
                const cell = month ? value(month, measure) : null
                // A month that cannot be observed yet has no cell at all; it is never shown as zero.
                if (!month || cell === null) return <td key={index} className="px-1 py-1.5" />
                const alpha = cohort.complete_cohort ? Math.min(0.6, (cell / peak) * 0.6) : 0
                return (
                  <td
                    key={index}
                    className="px-1 py-1.5 text-right"
                    style={{ backgroundColor: `rgba(37, 99, 235, ${alpha})` }}
                    title={`${cohort.cohort_month}, ${index + 1} months later: ${cell.toFixed(2)}%`}
                  >
                    {cell.toFixed(1)}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
