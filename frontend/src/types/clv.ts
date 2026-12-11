// Written from the backend (clv/services.py, serializers.py, views.py) and checked against the live API
// by scripts/check-clv-contract.mjs.
import type { Paginated } from './api'

export type SpendBasis = 'own_repeat_average' | 'estimated_from_first_purchase'

export interface ClvListMetadata {
  dataset: string
  data_period: { start: string; end: string }
  customers_scored: number
  customers_without_repeat_purchases: number
  /** Text such as "GBP (sterling, per the dataset documentation; ...)". */
  currency: string
  /** States that CLV is expected revenue, not profit. */
  measure: string
  horizons: { clv_6m: string; clv_12m: string }
  discount_annual_rate: number
  /** A description of how tiers are defined. The summary endpoint returns a LIST of tier rows under this key. */
  tiers: string
  spend_basis_note: string
  distribution_note: string
  identifier_note: string
}

export type ClvBaseMetadata = Omit<ClvListMetadata, 'tiers'>

export interface ClvCustomer {
  /** An Online Retail II customer number. It cannot be linked to the Olist customers. */
  customer_id: number
  tier: string
  clv_6m: number
  clv_12m: number
  expected_order_value: number
  spend_basis: SpendBasis
  /** BG/NBD model estimate between 0 and 1 that the customer is still active. */
  p_alive: number
  repeat_purchase_days: number
  days_since_last_purchase: number
  customer_age_days: number
  first_order_value: number
  historical_revenue: number
}

export type ClvListResponse = Paginated<ClvCustomer, ClvListMetadata>

export interface ClvListParams {
  limit: number
  offset: number
  ordering: string
  tier?: string
  customer_id?: number
}

export interface ClvTierSummary {
  tier: string
  customers: number
  /** Already a percentage. */
  pct_customers: number
  total_clv_12m: number
  /** Already a percentage. */
  pct_of_total_clv_12m: number
  mean_clv_12m: number
  median_clv_12m: number
  min_clv_12m: number
  max_clv_12m: number
  customers_without_repeat_purchases: number
}

export interface HoldoutEvaluation {
  source: string
  method: string
  horizon_days: number
  customers: number
  predicted_revenue: number
  actual_revenue: number
  /** A percentage. Negative means the model predicted less revenue than was actually earned. */
  total_error_pct: number
  mae: number
  spearman: number
  /** A percentage, as named in the recorded evaluation summary. */
  top10_capture_pct: number
  caveats: string[]
}

export interface ClvOverall {
  customers: number
  total_clv_6m: number
  total_clv_12m: number
  mean_clv_12m: number
  median_clv_12m: number
  total_historical_revenue: number
}

export interface ClvSummaryResponse extends ClvBaseMetadata {
  overall: ClvOverall
  tiers: ClvTierSummary[]
  holdout_evaluation: HoldoutEvaluation
}
