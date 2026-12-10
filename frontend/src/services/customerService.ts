import type { CustomerDetail, CustomerListParams, CustomerListResponse } from '../types/customers'
import { apiGet } from './api'

export const getCustomerList = (params: CustomerListParams, signal?: AbortSignal) =>
  apiGet<CustomerListResponse>(
    '/api/customers/',
    {
      limit: params.limit,
      offset: params.offset,
      ordering: params.ordering,
      min_orders: params.min_orders,
      max_recency_days: params.max_recency_days,
    },
    signal,
  )

export const getCustomerDetail = (customerId: string, signal?: AbortSignal) =>
  apiGet<CustomerDetail>(`/api/customers/${customerId}/`, undefined, signal)
