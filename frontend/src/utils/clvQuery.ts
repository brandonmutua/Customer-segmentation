export type ClvSortField = 'customer_id' | 'clv_12m' | 'clv_6m' | 'historical_revenue' | 'p_alive'

const SORT_FIELDS: readonly string[] = ['customer_id', 'clv_12m', 'clv_6m', 'historical_revenue', 'p_alive']

export const DEFAULT_CLV_ORDERING = '-clv_12m'

export interface ClvState {
  /** Checked against the tier names in the summary before it is used. */
  tier: string | null
  ordering: string
  offset: number
  customerId: number | null
}

const toInt = (value: string | null): number | null =>
  value !== null && /^\d+$/.test(value) ? Number(value) : null

/** Up to 9 digits and at least 1. Online Retail II customer numbers have 5 digits. */
export const isValidClvCustomerId = (text: string) => /^\d{1,9}$/.test(text) && Number(text) >= 1

function validOrdering(value: string | null): string {
  if (value === null) return DEFAULT_CLV_ORDERING
  const field = value.startsWith('-') ? value.slice(1) : value
  return SORT_FIELDS.includes(field) ? value : DEFAULT_CLV_ORDERING
}

/** Read the page state from the URL. Anything invalid falls back to the default. */
export function parseClvState(params: URLSearchParams): ClvState {
  const tier = params.get('tier')
  const customer = params.get('customer')
  return {
    tier: tier !== null && tier !== '' ? tier : null,
    ordering: validOrdering(params.get('ordering')),
    offset: toInt(params.get('offset')) ?? 0,
    customerId: customer !== null && isValidClvCustomerId(customer) ? Number(customer) : null,
  }
}

/** Write the page state to URL parameters, leaving defaults out. */
export function toClvParams(state: ClvState): URLSearchParams {
  const params = new URLSearchParams()
  if (state.tier !== null) params.set('tier', state.tier)
  if (state.ordering !== DEFAULT_CLV_ORDERING) params.set('ordering', state.ordering)
  if (state.offset > 0) params.set('offset', String(state.offset))
  if (state.customerId !== null) params.set('customer', String(state.customerId))
  return params
}

/** Clicking a column: its natural direction first (highest first, or ascending ID), then the opposite. */
export function nextClvOrdering(current: string, field: ClvSortField): string {
  const natural = field === 'customer_id' ? field : `-${field}`
  const opposite = field === 'customer_id' ? `-${field}` : field
  return current === natural ? opposite : natural
}
