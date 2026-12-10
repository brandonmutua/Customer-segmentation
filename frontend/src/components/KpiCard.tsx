interface KpiCardProps {
  label: string
  hint: string
  /** null while loading or on error. */
  value: string | null
  loading: boolean
  error: string | null
  onRetry: () => void
}

export default function KpiCard({ label, hint, value, loading, error, onRetry }: KpiCardProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      {loading ? (
        <div aria-busy="true" className="mt-3 h-8 w-32 animate-pulse rounded bg-slate-100" />
      ) : error ? (
        <div role="alert" className="mt-3 text-sm text-red-700">
          <p>{error}</p>
          <button type="button" onClick={onRetry} className="mt-1 text-xs font-medium underline">
            Retry
          </button>
        </div>
      ) : (
        <p className="mt-2 text-2xl font-semibold text-slate-900">{value ?? 'n/a'}</p>
      )}
      <p className="mt-2 text-xs text-slate-500">{hint}</p>
    </div>
  )
}
