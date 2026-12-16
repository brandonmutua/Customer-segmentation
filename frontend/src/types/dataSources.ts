// Written from the backend (analytics/data_sources.py) and checked against the live API by
// scripts/check-reporting-contract.mjs.
import type { Panel } from './analytics'

export interface DataTable {
  name: string
  description: string
  rows: number
  snapshot_date?: string | null
  snapshots?: number
  first_snapshot?: string | null
  last_snapshot?: string | null
}

export interface OlistSourceData {
  dataset: string
  currency: string
  period: { first_order: string; last_order: string }
  customers: number
  orders: number
  delivered_orders: number
  tables: DataTable[]
}

export interface ClvSourceData {
  dataset: string
  data_period: { start: string; end: string }
  customers_scored: number
  currency: string
  note: string
}

export interface ModelsData {
  repeat_purchase: {
    reference_model: string
    challenger_model: string
    trained_on_snapshots: string[]
    train_rows: number | null
    train_positives: number | null
    created_at: string | null
  }
  kmeans: { clusters: number; features: string[] }
  rfm: { customers_fitted: number }
}

export type CheckStatus = 'pass' | 'info' | 'fail'

export interface QualityCheck {
  id: string
  title: string
  status: CheckStatus
  detail: string
}

export interface QualityData {
  checks: QualityCheck[]
  summary: Record<CheckStatus, number>
}

export interface RecordedFigures {
  orders: number
  customer_summary_rows: number
  segmentation_rows: number
  feature_rows: number
  delivered_revenue: number
  segmentation_snapshot_date: string | null
  last_feature_snapshot: string | null
}

export interface FreshnessData {
  /** False until the pipeline records a data refresh. */
  recorded: boolean
  recorded_at: string | null
  note: string | null
  recorded_figures: RecordedFigures | null
  /** null when no record exists or the live figures could not be read. */
  matches_current_data: boolean | null
  differences: string[]
  explanation: string
}

export interface DataSourcesResponse {
  olist: Panel<OlistSourceData>
  clv: Panel<ClvSourceData>
  models: Panel<ModelsData>
  quality: Panel<QualityData>
  freshness: Panel<FreshnessData>
  notes: string[]
}
