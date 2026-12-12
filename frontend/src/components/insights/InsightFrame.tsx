import type { ReactNode } from 'react'
import Card from '../Card'
import ErrorState from '../ErrorState'

interface InsightFrameProps {
  title: string
  status: 'available' | 'unavailable'
  statement?: string
  measure?: string
  caveat?: string
  onRetry: () => void
  children?: ReactNode
}

/** The common layout of every finding: statement first, then the evidence, then how it was measured and its caveat. */
export default function InsightFrame({ title, status, statement, measure, caveat, onRetry, children }: InsightFrameProps) {
  return (
    <Card title={title}>
      {status === 'unavailable' ? (
        <ErrorState message="This finding is unavailable on the server right now." onRetry={onRetry} />
      ) : (
        <div className="space-y-4">
          {statement ? <p className="text-base font-medium text-slate-900">{statement}</p> : null}
          {children}
          {measure ? (
            <p className="text-xs text-slate-600">
              <span className="font-medium text-slate-700">How this is measured: </span>
              {measure}
            </p>
          ) : null}
          {caveat ? (
            <p className="rounded-md bg-slate-50 p-3 text-xs text-slate-600">
              <span className="font-medium text-slate-700">Keep in mind: </span>
              {caveat}
            </p>
          ) : null}
        </div>
      )}
    </Card>
  )
}
