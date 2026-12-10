// Written from the backend code that builds these responses (analytics/services.py) and checked
// against the live API by scripts/check-contract.mjs.

export type Panel<TData> =
  | { status: 'available'; data: TData }
  | { status: 'unavailable'; data: null }

export interface OlistPanelData {
  dataset: string
  currency: string
  period: { first_order: string; last_order: string }
  period_note: string
  customers: number
  orders: number
  delivered_orders: number
  delivered_share_pct: number
  delivered_revenue: number
  revenue_definition: string
  avg_delivered_order_value: number
  avg_review_score_delivered: number | null
  late_delivery_rate_pct: number | null
}

export interface RepeatPanelData {
  customers: number
  with_2plus_orders: number
  with_2plus_purchase_days: number
  multi_order_same_day_only: number
  pct_2plus_orders: number
  /** Already a percentage (2.24 means 2.24%). */
  pct_2plus_purchase_days: number
  definitions: { orders: string; purchase_days: string; scope: string }
}

export interface RfmSegmentRow {
  segment: string
  customers: number
  /** null for a segment with no customers. */
  pct_customers: number | null
  pct_value: number | null
  total_value: number | null
}

export interface KMeansClusterRow {
  cluster: number
  segment: string
  customers: number
  pct_customers: number
  pct_value: number
  total_value: number
}

export interface SegmentationPanelData {
  scope: string
  rfm: {
    snapshot_date: string
    customers_scored: number
    frequency_definition: string
    segments: RfmSegmentRow[]
  }
  kmeans: {
    snapshot_date: string
    customers_scored: number
    note: string
    clusters: KMeansClusterRow[]
  }
}

export interface OverviewResponse {
  olist: Panel<OlistPanelData>
  repeat_behaviour: Panel<RepeatPanelData>
  segmentation: Panel<SegmentationPanelData>
  // Present in the response but not shown on this page (CLV lives on its own page).
  predictions: Panel<unknown>
  clv: Panel<unknown>
  notes: string[]
}

export interface InsightAvailable<TData> {
  id: string
  title: string
  statement: string
  data: TData
  measure: string
  caveat: string
  status: 'available'
}

export interface InsightUnavailable {
  id: string
  status: 'unavailable'
}

export type Insight = InsightAvailable<unknown> | InsightUnavailable

export interface InsightsResponse {
  insights: Insight[]
  notes: string[]
}

export interface MonthRow {
  /** "YYYY-MM" */
  month: string
  orders: number
  delivered_orders: number
  delivered_revenue: number
  complete_month: boolean
}

export interface MonthlyTrendData {
  months: MonthRow[]
  min_orders_for_complete_month: number
}
