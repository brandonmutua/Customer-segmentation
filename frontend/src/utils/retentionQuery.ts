export interface OrderingOption {
  value: string
  label: string
}

// These are exactly the orderings the RFM list accepts. A leading minus means descending.
export const ATTENTION_ORDERINGS: OrderingOption[] = [
  { value: '-monetary', label: 'Highest spend first' },
  { value: 'monetary', label: 'Lowest spend first' },
  { value: 'recency_days', label: 'Most recent purchase first' },
  { value: '-recency_days', label: 'Longest since last purchase first' },
  { value: '-purchase_days', label: 'Most purchase days first' },
  { value: 'purchase_days', label: 'Fewest purchase days first' },
  { value: 'customer_unique_id', label: 'Customer ID' },
]

export const DEFAULT_ATTENTION_ORDERING = '-monetary'

export interface RetentionState {
  /** Checked against the attention segments in the summary before it is used. */
  segment: string | null
  ordering: string
  offset: number
}

const toInt = (value: string | null): number | null =>
  value !== null && /^\d+$/.test(value) ? Number(value) : null

/** Read the page state from the URL. Anything invalid falls back to the default. */
export function parseRetentionState(params: URLSearchParams): RetentionState {
  const segment = params.get('segment')
  const ordering = params.get('ordering')
  return {
    segment: segment !== null && segment !== '' ? segment : null,
    ordering: ATTENTION_ORDERINGS.some((option) => option.value === ordering)
      ? (ordering as string)
      : DEFAULT_ATTENTION_ORDERING,
    offset: toInt(params.get('offset')) ?? 0,
  }
}

/** Write the page state to URL parameters, leaving defaults out. */
export function toRetentionParams(state: RetentionState): URLSearchParams {
  const params = new URLSearchParams()
  if (state.segment !== null) params.set('segment', state.segment)
  if (state.ordering !== DEFAULT_ATTENTION_ORDERING) params.set('ordering', state.ordering)
  if (state.offset > 0) params.set('offset', String(state.offset))
  return params
}
