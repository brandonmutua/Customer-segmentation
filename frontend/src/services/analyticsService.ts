import type { InsightsResponse, OverviewResponse } from '../types/analytics'
import { apiGet } from './api'

export const getOverview = (signal?: AbortSignal) =>
  apiGet<OverviewResponse>('/api/analytics/overview/', undefined, signal)

export const getCustomerInsights = (signal?: AbortSignal) =>
  apiGet<InsightsResponse>('/api/analytics/customer-insights/', undefined, signal)
