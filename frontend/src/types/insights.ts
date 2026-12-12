// Written from the backend insight builders (analytics/services.py) and checked against the live API
// by scripts/check-insights-contract.mjs. Types shared with the Overview page live in analytics.ts.

export interface RfmConcentrationRow {
  segment: string
  customers: number
  /** Already a percentage. */
  pct_customers: number
  pct_value: number
  avg_monetary: number
}

export interface KMeansConcentrationRow extends RfmConcentrationRow {
  cluster: number
}

export interface DeliveryGroup {
  orders: number
  /** Orders that have a review score. The average ignores orders without one. */
  reviewed_orders: number
  avg_review_score: number
}

export interface DeliveryData {
  on_time: DeliveryGroup
  late: DeliveryGroup
  /** Already a percentage. */
  late_share_pct: number
}
