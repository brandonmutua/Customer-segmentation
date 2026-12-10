// Types written from the verified API contract (docs/API_REFERENCE.md and the backend serializers).

export interface HealthResponse {
  status: string
}

export interface Paginated<TItem, TMetadata> {
  count: number
  limit: number
  offset: number
  metadata: TMetadata
  results: TItem[]
}

export interface ClvMetadata {
  dataset: string
  data_period: { start: string; end: string }
  customers_scored: number
  customers_without_repeat_purchases: number
  currency: string
  measure: string
  horizons: { clv_6m: string; clv_12m: string }
  discount_annual_rate: number
  tiers: string
  spend_basis_note: string
  distribution_note: string
  identifier_note: string
}

export interface ClvCustomer {
  customer_id: number
  tier: string
  clv_6m: number
  clv_12m: number
  expected_order_value: number
  spend_basis: 'own_repeat_average' | 'estimated_from_first_purchase'
  p_alive: number
  repeat_purchase_days: number
  days_since_last_purchase: number
  customer_age_days: number
  first_order_value: number
  historical_revenue: number
}

export type ClvListResponse = Paginated<ClvCustomer, ClvMetadata>
