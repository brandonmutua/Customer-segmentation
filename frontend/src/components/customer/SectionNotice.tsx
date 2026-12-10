import type { ReactNode } from 'react'
import ErrorState from '../ErrorState'

interface SectionNoticeProps {
  /** available | not_in_snapshot | unavailable, as returned by the API. */
  status: string
  notInSnapshotText: string
  onRetry: () => void
  children: ReactNode
}

/** not_in_snapshot is a normal gap; unavailable is a failure. They are shown differently on purpose. */
export default function SectionNotice({ status, notInSnapshotText, onRetry, children }: SectionNoticeProps) {
  if (status === 'available') return <>{children}</>
  if (status === 'not_in_snapshot') {
    return <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">{notInSnapshotText}</p>
  }
  return <ErrorState message="This section is unavailable on the server right now." onRetry={onRetry} />
}
