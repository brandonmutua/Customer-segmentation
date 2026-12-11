import { useQuery } from '@tanstack/react-query'
import { getClvCustomers, getClvSummary } from '../services/clvService'
import type { ClvListParams } from '../types/clv'

// Several components call useClvSummary(); they share one request (same query key).
export const useClvSummary = () =>
  useQuery({ queryKey: ['clv', 'summary'], queryFn: ({ signal }) => getClvSummary(signal) })

// No keepPreviousData: when the tier or customer changes, the old rows must not stay under the new title.
export const useClvCustomers = (params: ClvListParams) =>
  useQuery({ queryKey: ['clv', 'customers', params], queryFn: ({ signal }) => getClvCustomers(params, signal) })
