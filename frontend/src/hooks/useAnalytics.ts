import { useQuery } from '@tanstack/react-query'
import { getCustomerInsights, getOverview } from '../services/analyticsService'

// Every component that calls useOverview() shares one request (same query key).
export function useOverview() {
  return useQuery({
    queryKey: ['analytics', 'overview'],
    queryFn: ({ signal }) => getOverview(signal),
  })
}

export function useInsights() {
  return useQuery({
    queryKey: ['analytics', 'customer-insights'],
    queryFn: ({ signal }) => getCustomerInsights(signal),
  })
}
