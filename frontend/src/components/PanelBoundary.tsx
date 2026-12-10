import type { ReactNode } from 'react'
import { describeError } from '../services/api'
import ErrorState from './ErrorState'

interface PanelBoundaryProps {
  isPending: boolean
  isError: boolean
  error: unknown
  onRetry: () => void
  /** True when the request worked but the API reported this part as unavailable. */
  unavailable?: boolean
  children: ReactNode
}

/** Shows a loading, error or "unavailable" state for one panel; otherwise its content. */
export default function PanelBoundary({
  isPending,
  isError,
  error,
  onRetry,
  unavailable = false,
  children,
}: PanelBoundaryProps) {
  if (isPending) {
    return <div aria-busy="true" className="h-40 animate-pulse rounded-lg bg-slate-100" />
  }
  if (isError) return <ErrorState message={describeError(error)} onRetry={onRetry} />
  if (unavailable) {
    return <ErrorState message="This section is unavailable on the server right now." onRetry={onRetry} />
  }
  return <>{children}</>
}
