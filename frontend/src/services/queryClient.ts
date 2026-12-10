import { QueryClient } from '@tanstack/react-query'
import { ApiError } from './api'

// The API rate-limits each client, so the dashboard must not refetch needlessly.
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      staleTime: 5 * 60 * 1000,
      // Do not retry 4xx answers (bad request, not found, throttled); retry network and 5xx twice.
      retry: (failureCount, error) =>
        !(error instanceof ApiError && error.status >= 400 && error.status < 500) && failureCount < 2,
    },
  },
})
