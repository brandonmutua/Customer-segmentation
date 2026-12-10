import KpiGrid from '../components/overview/KpiGrid'
import RevenueTrendCard from '../components/overview/RevenueTrendCard'
import SegmentationSection from '../components/overview/SegmentationSection'

export default function OverviewPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Overview</h1>
        <p className="mt-1 text-sm text-slate-600">
          Olist marketplace customers, revenue and segments. Every figure comes from the API.
        </p>
      </div>
      <KpiGrid />
      <RevenueTrendCard />
      <SegmentationSection />
    </div>
  )
}
