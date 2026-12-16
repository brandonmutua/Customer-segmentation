// Written from the backend (segmentation/services.py, kmeans_service.py, serializers.py) and checked
// against the live API by scripts/check-segmentation-contract.mjs.
import type { Paginated } from './api'

export interface RfmSummaryMeta {
  snapshot_date: string
  customers_scored: number
  frequency_definition: string
  recency_definition: string
  note: string
}

export interface RfmSummarySegment {
  segment: string
  customers: number
  // null for a segment with no customers
  pct_customers: number | null
  avg_recency_days: number | null
  avg_purchase_days: number | null
  avg_monetary: number | null
  total_value: number | null
  pct_value: number | null
}

export interface RfmSummaryResponse extends RfmSummaryMeta {
  segments: RfmSummarySegment[]
}

export interface RfmCustomerRow {
  customer_unique_id: string
  recency_days: number
  /** Distinct purchase days. */
  purchase_days: number
  monetary: number
  r_score: number
  f_score: number
  m_score: number
  segment: string
}

export type RfmListResponse = Paginated<RfmCustomerRow, RfmSummaryMeta>

export interface KMeansSummaryMeta {
  snapshot_date: string
  customers_scored: number
  features: string[]
  customers_with_imputed_inputs: number
  note: string
}

export interface KMeansSummaryCluster {
  cluster: number
  segment: string
  customers: number
  pct_customers: number
  avg_recency_days: number
  avg_monetary: number
  avg_review_score: number
  avg_delivery_days: number
  avg_freight: number
  /** Share of customers with 2+ purchase days (already a percentage). */
  pct_repeat: number
  total_value: number
  pct_value: number
}

export interface KMeansSummaryResponse extends KMeansSummaryMeta {
  clusters: KMeansSummaryCluster[]
}

export interface KMeansCustomerRow {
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

export type KMeansListResponse = Paginated<KMeansCustomerRow, KMeansSummaryMeta>

export interface SegmentListParams {
  segment: string
  limit: number
  offset: number
  /** One of the RFM list orderings. Only the RFM list uses it. */
  ordering?: string
}
