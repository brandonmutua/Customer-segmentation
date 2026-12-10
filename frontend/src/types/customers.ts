// Written from the backend serializers (customers/serializers.py, segmentation/serializers.py)
// and checked against the live API by scripts/check-customers-contract.mjs.

export interface CustomerRow {
  customer_unique_id: string
  first_order_date: string | null
  last_order_date: string | null
  /** Counts ORDERS. Several orders on one day count separately (purchase days can be lower). */
  order_count: number | null
  monetary: number | null
  avg_order_value: number | null
  avg_review_score: number | null
  late_delivery_rate: number | null
  recency_days: number | null
}

export interface CustomerListResponse {
  count: number
  limit: number
  offset: number
  results: CustomerRow[]
}

export type CustomerListParams = {
  limit: number
  offset: number
  ordering: string
  min_orders?: number
  max_recency_days?: number
}

export type SectionStatus = 'available' | 'not_in_snapshot' | 'unavailable'

export interface SegmentationInputs {
  snapshot_date: string | null
  recency_days: number | null
  /** Distinct purchase days (RFM and K-Means use this, not the order count). */
  purchase_days: number | null
  n_orders: number | null
  monetary: number | null
  avg_review_score: number | null
  avg_delivery_days: number | null
  avg_freight: number | null
}

export interface RfmSection {
  customer_unique_id: string
  recency_days: number
  purchase_days: number
  monetary: number
  r_score: number
  f_score: number
  m_score: number
  segment: string
}

export interface KMeansSection {
  customer_unique_id: string
  cluster: number
  segment: string
  recency_days: number
  purchase_days: number
  monetary: number
  avg_review_score: number | null
  avg_delivery_days: number | null
  avg_freight: number
  /** True when a missing input was filled with the median before the cluster was assigned. */
  has_imputed_inputs: boolean
}

export interface PredictionSection {
  snapshot_date: string
  logistic_score: number
  logistic_percentile: number
  lightgbm_score: number
  lightgbm_percentile: number
  snapshot_in_training_data: boolean
  note: string
}

export interface RecentOrder {
  order_id: string
  order_status: string | null
  /** "YYYY-MM-DDTHH:MM:SS", stored without a time zone. */
  purchased_at: string | null
  delivered_at: string | null
  items: number | null
  items_total: number | null
  freight_total: number | null
  payment_total: number | null
  review_score: number | null
  delivered_late: boolean | null
}

export interface CustomerDetail {
  customer_unique_id: string
  profile: CustomerRow
  segmentation_inputs: SegmentationInputs | null
  rfm: RfmSection | null
  rfm_status: SectionStatus
  kmeans: KMeansSection | null
  kmeans_status: SectionStatus
  predictions: PredictionSection | null
  predictions_status: SectionStatus
  recent_orders: RecentOrder[]
}
