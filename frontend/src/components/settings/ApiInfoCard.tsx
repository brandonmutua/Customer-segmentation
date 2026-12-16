import { useSystemInfo } from '../../hooks/useSystem'
import { BASE_URL } from '../../services/api'
import type { RateLimit } from '../../types/system'
import { formatInt } from '../../utils/format'
import Card from '../Card'
import Stat from '../customer/Stat'
import PanelBoundary from '../PanelBoundary'

function describeRate(limit: RateLimit | null): string {
  if (limit === null) return 'n/a'
  return limit.requests !== undefined && limit.per ? `${formatInt(limit.requests)} per ${limit.per}` : limit.rate
}

function describeBytes(bytes: number): string {
  return bytes >= 1_000_000 ? `${(bytes / 1_000_000).toFixed(1)} MB` : `${formatInt(bytes)} bytes`
}

export default function ApiInfoCard() {
  const query = useSystemInfo()
  const info = query.data

  return (
    <Card title="About this API" subtitle="How the API is opened, limited and what it keeps. This is read from the API and cannot be changed here.">
      <PanelBoundary
        isPending={query.isPending}
        isError={query.isError}
        error={query.error}
        onRetry={() => void query.refetch()}
      >
        {info ? (
          <div className="space-y-5">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Access</h3>
              <p className="mt-1 text-sm text-slate-700">{info.access.summary}</p>
              <dl className="mt-3 grid gap-4 sm:grid-cols-2">
                <Stat
                  label="Sign-in"
                  value={info.access.authentication === 'none' ? 'None: every endpoint is open' : info.access.authentication}
                />
                <Stat label="Data kept by the API" value={info.access.stores_data ? 'Yes' : 'Nothing is stored'} />
              </dl>
              {info.access.writes.length > 0 ? (
                <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-600">
                  {info.access.writes.map((write) => (
                    <li key={write.path}>
                      <span className="font-mono">
                        {write.method} {write.path}
                      </span>
                      : {write.description}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>

            <div>
              <h3 className="text-sm font-semibold text-slate-900">Limits</h3>
              <dl className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <Stat label="Requests" value={describeRate(info.limits.requests)} hint="Per client address" />
                <Stat label="CSV downloads" value={describeRate(info.limits.downloads)} hint="Per client address" />
                <Stat label="Scoring requests" value={describeRate(info.limits.scoring)} hint="Per client address" />
                <Stat label="Largest download" value={`${formatInt(info.limits.export_max_rows)} rows`} />
                <Stat label="Most rows per scoring request" value={formatInt(info.limits.score_max_rows)} />
                <Stat label="Largest scoring request" value={describeBytes(info.limits.score_max_body_bytes)} />
              </dl>
            </div>

            <ul className="list-disc space-y-1 pl-5 text-xs text-slate-600">
              {info.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </PanelBoundary>

      <p className="mt-5 border-t border-slate-100 pt-4 text-xs text-slate-600">
        This app reaches the API at:{' '}
        <span className="font-mono">
          {BASE_URL === '' ? 'this site (requests to /api are passed on to the API)' : BASE_URL}
        </span>
        . The address is fixed when the app is built.
      </p>
    </Card>
  )
}
