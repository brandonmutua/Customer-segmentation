import { useExportIndex } from '../../hooks/useReporting'
import { formatInt } from '../../utils/format'
import PanelBoundary from '../PanelBoundary'
import ExportCard from './ExportCard'

export default function ExportsSection() {
  const query = useExportIndex()
  const index = query.data

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">CSV downloads</h2>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Each download contains the same data as the matching list, without pagination. The filters are the ones the
          list accepts; a leading minus in a sort order means descending.
        </p>
      </div>
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
      >
        {index ? (
          <div className="space-y-4">
            <p className="text-xs text-slate-600">A download with more than {formatInt(index.max_rows)} rows is refused.</p>
            {index.exports.map((item) => (
              <ExportCard key={item.key} item={item} />
            ))}
            <ul className="list-disc space-y-1 pl-5 text-xs text-slate-500">
              {index.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </PanelBoundary>
    </section>
  )
}
