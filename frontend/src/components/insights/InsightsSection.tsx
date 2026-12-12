import { useInsights } from '../../hooks/useAnalytics'
import { describeError } from '../../services/api'
import type { InsightAvailable, MonthlyTrendData, RepeatPanelData } from '../../types/analytics'
import type { DeliveryData, KMeansConcentrationRow, RfmConcentrationRow } from '../../types/insights'
import SegmentBars from '../charts/SegmentBars'
import ErrorState from '../ErrorState'
import DeliveryBody from './DeliveryBody'
import InsightFrame from './InsightFrame'
import RepeatBody from './RepeatBody'
import TrendBody from './TrendBody'

// The findings this page knows how to draw, in display order. The title is only a fallback for the case
// where the API reports a finding as unavailable (an unavailable finding carries no title of its own).
const KNOWN = [
  { id: 'rfm_value_concentration', title: 'Value across RFM segments' },
  { id: 'kmeans_value_concentration', title: 'Value across K-Means clusters' },
  { id: 'delivery_and_reviews', title: 'Late deliveries and review scores' },
  { id: 'repeat_buying', title: 'How many customers buy again' },
  { id: 'monthly_trend', title: 'Orders and revenue by month' },
]

function InsightBody({ insight }: { insight: InsightAvailable<unknown> }) {
  switch (insight.id) {
    case 'rfm_value_concentration': {
      const rows = insight.data as RfmConcentrationRow[]
      return (
        <SegmentBars
          label="Share of customers and of delivered revenue by RFM segment"
          rows={rows.map((r) => ({
            name: r.segment,
            customers: r.customers,
            pctCustomers: r.pct_customers,
            pctValue: r.pct_value,
          }))}
        />
      )
    }
    case 'kmeans_value_concentration': {
      const rows = insight.data as KMeansConcentrationRow[]
      return (
        <SegmentBars
          label="Share of customers and of delivered revenue by K-Means cluster"
          rows={rows.map((r) => ({
            name: r.segment,
            customers: r.customers,
            pctCustomers: r.pct_customers,
            pctValue: r.pct_value,
          }))}
        />
      )
    }
    case 'delivery_and_reviews':
      return <DeliveryBody data={insight.data as DeliveryData} />
    case 'repeat_buying':
      return <RepeatBody data={insight.data as RepeatPanelData} />
    case 'monthly_trend':
      return <TrendBody data={insight.data as MonthlyTrendData} />
    default:
      return null
  }
}

export default function InsightsSection() {
  const query = useInsights()
  const retry = () => void query.refetch()

  if (query.isPending) {
    return <div aria-busy="true" className="h-40 animate-pulse rounded-xl bg-slate-100" />
  }
  if (query.isError) {
    return <ErrorState message={describeError(query.error)} onRetry={retry} />
  }

  const { insights, notes } = query.data
  const knownIds = new Set(KNOWN.map((known) => known.id))
  // A finding the API adds later is still shown (statement, measure, caveat) even though this page has no chart for it.
  const extras = insights.filter((insight) => !knownIds.has(insight.id))

  return (
    <div className="space-y-6">
      {KNOWN.map(({ id, title }) => {
        const insight = insights.find((candidate) => candidate.id === id)
        if (!insight || insight.status === 'unavailable') {
          return <InsightFrame key={id} title={title} status="unavailable" onRetry={retry} />
        }
        return (
          <InsightFrame
            key={id}
            title={insight.title}
            status="available"
            statement={insight.statement}
            measure={insight.measure}
            caveat={insight.caveat}
            onRetry={retry}
          >
            <InsightBody insight={insight} />
          </InsightFrame>
        )
      })}

      {extras.map((insight) =>
        insight.status === 'available' ? (
          <InsightFrame
            key={insight.id}
            title={insight.title}
            status="available"
            statement={insight.statement}
            measure={insight.measure}
            caveat={insight.caveat}
            onRetry={retry}
          />
        ) : (
          <InsightFrame key={insight.id} title={insight.id.replace(/_/g, ' ')} status="unavailable" onRetry={retry} />
        ),
      )}

      {notes.length > 0 ? (
        <ul className="list-disc space-y-1 pl-5 text-xs text-slate-500">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      ) : null}
    </div>
  )
}
