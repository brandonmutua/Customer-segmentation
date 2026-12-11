// Written from the backend (predictions/services.py, views.py, serializers.py) and checked against
// the live API by scripts/check-predictions-contract.mjs.
import type { Paginated } from './api'

export type SingleModel = 'logistic' | 'lightgbm'
export type PredictionView = SingleModel | 'compare'

export interface ModelInfo {
  name: string
  role: string
}

export interface PredictionMetaBase {
  snapshot_date: string
  customers_scored: number
  available_snapshots: string[]
  target: string
  /** True for every current snapshot: the production models were fitted on them. */
  snapshot_in_training_data: boolean
  note: string
  /** Only present when snapshot_in_training_data is true. */
  in_sample_warning?: string
}

export interface SingleMeta extends PredictionMetaBase {
  model: ModelInfo
}

export interface CompareMeta extends PredictionMetaBase {
  models: ModelInfo[]
  rank_correlation_spearman: number
}

export interface ScoreRow {
  customer_unique_id: string
  /** A ranking score, not a probability. */
  score: number
  /** Rank within the snapshot (100 = highest score). */
  percentile: number
}

export interface CompareRow {
  customer_unique_id: string
  logistic_score: number
  logistic_percentile: number
  lightgbm_score: number
  lightgbm_percentile: number
}

export type SingleListResponse = Paginated<ScoreRow, SingleMeta>
export type CompareListResponse = Paginated<CompareRow, CompareMeta>

export interface ScoreListParams {
  snapshot: string
  limit: number
  offset: number
  ordering: string
  customer_id?: string
}

export interface SnapshotInfo {
  available: string[]
  latest: string
}

export interface MetricRow {
  model: string
  /** reference | challenger | baseline | other */
  role: string
  /** Already a percentage. */
  base_rate_pct: number
  pr_auc: number
  pr_auc_lift: number
  roc_auc: number
  /** Fractions between 0 and 1. */
  precision_at_10pct: number
  recall_at_10pct: number
  lift_at_10pct: number
  /** null when the results file has no value (the RFM rule). */
  brier: number | null
  pr_auc_95ci: string | null
}

export interface PerformanceResponse {
  task: string | null
  reference_model: string
  challenger_model: string
  promotion_note: string
  evaluation: {
    snapshot_date: string
    customers: number
    repeat_buyers: number
    design: string
    caveats: string[]
  }
  served_models: {
    trained_on_snapshots: string[]
    train_rows: number | null
    train_positives: number | null
    created_at: string | null
    note: string | null
  }
  metrics: MetricRow[]
}
