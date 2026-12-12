import InsightsSection from '../components/insights/InsightsSection'

export default function InsightsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Insights</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Findings generated from the Olist data. Each one states what was measured and what it does not show. They
          describe patterns in past data, not causes.
        </p>
      </div>
      <InsightsSection />
    </div>
  )
}
