import { Link } from 'react-router-dom'
import Card from './Card'

export interface MissingItem {
  title: string
  detail: string
}

export interface AvailableLink {
  label: string
  to: string
  detail: string
}

interface NotAvailableProps {
  title: string
  summary: string
  /** Backend features this page would need. */
  missing: MissingItem[]
  /** What the app can already do that is related. */
  available?: AvailableLink[]
  note?: string
}

/** A page for a feature the backend does not support. It makes no API calls and shows no mock data. */
export default function NotAvailable({ title, summary, missing, available = [], note }: NotAvailableProps) {
  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold">{title}</h1>
          <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-medium text-slate-700">
            Not available yet
          </span>
        </div>
        <p className="mt-2 max-w-3xl text-sm text-slate-600">{summary}</p>
      </div>

      <Card
        title="What the backend does not provide"
        subtitle="These need new API endpoints before this page can show real data."
      >
        <ul className="space-y-3">
          {missing.map((item) => (
            <li key={item.title} className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <p className="text-sm font-medium text-slate-700">{item.title}</p>
              <p className="mt-1 text-xs text-slate-600">{item.detail}</p>
              <p className="mt-2 text-xs font-medium text-slate-500">Needs backend support, not available yet</p>
            </li>
          ))}
        </ul>
      </Card>

      {available.length > 0 ? (
        <Card title="What you can do today">
          <ul className="space-y-3">
            {available.map((link) => (
              <li key={link.to}>
                <Link to={link.to} className="text-sm font-medium text-brand underline-offset-2 hover:underline">
                  {link.label}
                </Link>
                <p className="text-xs text-slate-600">{link.detail}</p>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {note ? <p className="max-w-3xl text-xs text-slate-600">{note}</p> : null}
    </div>
  )
}
