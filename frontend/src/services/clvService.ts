import type { ClvListParams, ClvListResponse, ClvSummaryResponse } from '../types/clv'
import { apiGet } from './api'

export const getClvSummary = (signal?: AbortSignal) =>
  apiGet<ClvSummaryResponse>('/api/clv/summary/', undefined, signal)

export const getClvCustomers = (params: ClvListParams, signal?: AbortSignal) =>
  apiGet<ClvListResponse>(
    '/api/clv/',
    {
      limit: params.limit,
      offset: params.offset,
      ordering: params.ordering,
      tier: params.tier,
      customer_id: params.customer_id,
    },
    signal,
  )
