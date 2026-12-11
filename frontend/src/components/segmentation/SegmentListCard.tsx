import type { ReactNode } from 'react'
import Card from '../Card'
import Pagination from '../customers/Pagination'
import PanelBoundary from '../PanelBoundary'

export interface SegmentListProps {
  segment: string
  offset: number
  onOffset: (offset: number) => void
}

interface SegmentListCardProps {
  title: string
  subtitle: string
  isPending: boolean
  isError: boolean
  error: unknown
  onRetry: () => void
  /** null until the first response arrives. */
  page: { count: number; limit: number; offset: number; rows: number } | null
  onOffset: (offset: number) => void
  children: ReactNode
}

/** Card chrome shared by the RFM and K-Means customer lists: loading, error, empty page, pagination. */
export default function SegmentListCard({
  title,
  subtitle,
  isPending,
  isError,
  error,
  onRetry,
  page,
  onOffset,
  children,
}: SegmentListCardProps) {
  return (
    <Card title={title} subtitle={subtitle}>
      <PanelBoundary isPending={isPending} isError={isError} error={error} onRetry={onRetry}>
        {page && page.rows === 0 ? (
          <div className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
            <p>No customers on this page.</p>
            {page.offset > 0 ? (
              <button
                type="button"
                onClick={() => onOffset(0)}
                className="mt-2 text-xs font-medium text-brand underline"
              >
                Go to the first page
              </button>
            ) : null}
          </div>
        ) : null}
        {page && page.rows > 0 ? (
          <>
            {children}
            <Pagination offset={page.offset} limit={page.limit} count={page.count} onChange={onOffset} />
          </>
        ) : null}
      </PanelBoundary>
    </Card>
  )
}
