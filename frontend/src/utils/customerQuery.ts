import { loadPageSizePreference } from './preferences'

// Rows per page. Read once when the app loads, from the choice saved on the Settings page (25 by default).
export const PAGE_SIZE = loadPageSizePreference()
export const DEFAULT_ORDERING = 'customer_unique_id'

/** Customer IDs are exactly 32 lowercase hexadecimal characters. */
export const CUSTOMER_ID_PATTERN = /^[0-9a-f]{32}$/
export const isValidCustomerId = (value: string) => CUSTOMER_ID_PATTERN.test(value)

export type SortField = 'customer_unique_id' | 'monetary' | 'order_count' | 'recency_days'
const SORT_FIELDS: readonly string[] = ['customer_unique_id', 'monetary', 'order_count', 'recency_days']

export interface ListState {
  ordering: string
  offset: number
  minOrders: number | null
  maxRecencyDays: number | null
}

const toInt = (value: string | null): number | null =>
  value !== null && /^\d+$/.test(value) ? Number(value) : null

function validOrdering(value: string | null): string {
  if (value === null) return DEFAULT_ORDERING
  const field = value.startsWith('-') ? value.slice(1) : value
  return SORT_FIELDS.includes(field) ? value : DEFAULT_ORDERING
}

/** Read the list state from the URL. Anything invalid falls back to the default. */
export function parseListState(params: URLSearchParams): ListState {
  const minOrders = toInt(params.get('min_orders'))
  return {
    ordering: validOrdering(params.get('ordering')),
    offset: toInt(params.get('offset')) ?? 0,
    minOrders: minOrders !== null && minOrders >= 1 ? minOrders : null,
    maxRecencyDays: toInt(params.get('max_recency_days')),
  }
}

/** Write the list state to URL parameters, leaving defaults out. */
export function toSearchParams(state: ListState): URLSearchParams {
  const params = new URLSearchParams()
  if (state.ordering !== DEFAULT_ORDERING) params.set('ordering', state.ordering)
  if (state.offset > 0) params.set('offset', String(state.offset))
  if (state.minOrders !== null) params.set('min_orders', String(state.minOrders))
  if (state.maxRecencyDays !== null) params.set('max_recency_days', String(state.maxRecencyDays))
  return params
}

/** Clicking a column: ascending, then descending. Money and order counts start descending. */
export function nextOrdering(current: string, field: SortField): string {
  if (current === field) return `-${field}`
  if (current === `-${field}`) return field
  return field === 'monetary' || field === 'order_count' ? `-${field}` : field
}
