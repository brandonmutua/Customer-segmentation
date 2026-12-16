import CohortSection from '../components/reports/CohortSection'
import ExportsSection from '../components/reports/ExportsSection'

export default function ReportsPage() {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Reports</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Download the lists as CSV files, and see how customers who first bought in the same month came back over time.
          Files are built when you ask for them and nothing is stored.
        </p>
      </div>
      <ExportsSection />
      <CohortSection />
    </div>
  )
}
