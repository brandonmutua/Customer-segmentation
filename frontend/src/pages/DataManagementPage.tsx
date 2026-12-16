import FreshnessCard from '../components/data/FreshnessCard'
import ModelsCard from '../components/data/ModelsCard'
import QualityCard from '../components/data/QualityCard'
import { ClvSourceCard, OlistSourceCard } from '../components/data/SourceCards'
import { useDataSources } from '../hooks/useReporting'

export default function DataManagementPage() {
  const query = useDataSources()
  const notes = query.data?.notes ?? []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Data management</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          The data and models this app is built on, and whether basic consistency checks hold. This is a read-only
          view: the app cannot upload, change or refresh data.
        </p>
      </div>
      <FreshnessCard />
      <QualityCard />
      <OlistSourceCard />
      <ClvSourceCard />
      <ModelsCard />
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
