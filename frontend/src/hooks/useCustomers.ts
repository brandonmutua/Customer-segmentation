import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getCustomerDetail, getCustomerList } from '../services/customerService'
import type { CustomerListParams } from '../types/customers'

export function useCustomerList(params: CustomerListParams) {
  return useQuery({
    queryKey: ['customers', 'list', params],
    queryFn: ({ signal }) => getCustomerList(params, signal),
    // Keep showing the previous page while the next one loads, so the table does not flicker.
    placeholderData: keepPreviousData,
  })
}

export function useCustomerDetail(customerId: string, enabled: boolean) {
  return useQuery({
    queryKey: ['customers', 'detail', customerId],
    queryFn: ({ signal }) => getCustomerDetail(customerId, signal),
    enabled,
  })
}
