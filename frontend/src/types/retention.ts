// Written from the backend (analytics/retention.py) and checked against the live API by
// scripts/check-reporting-contract.mjs.

export interface ScoreStats {
  /** null when the segment has no customers with scores. Never zero for "no data". */
  median_score: number | null
  mean_score: number | null
  mean_percentile: number | null
}

export interface RetentionSegmentRow {
  segment: string
  /** True for the segments a project rule treats as needing attention (not a model output). */
  needs_attention: boolean
  attention_description: string | null
  customers: number
  customers_with_scores: number
  /** Already a percentage. null for a segment with no customers. */
  coverage_pct: number | null
  logistic: ScoreStats
  lightgbm: ScoreStats
}

export interface RetentionSummary {
  rfm: { snapshot_date: string; customers: number; frequency_definition: string }
  scores: {
    snapshot_date: string
    customers_scored: number
    snapshot_in_training_data: boolean
    in_sample_warning: string | null
    models: { logistic: string; lightgbm: string }
    note: string
  }
  coverage: { segmented_customers: number; with_scores: number; scored_not_in_segmentation: number }
  attention_rule: string
  segments: RetentionSegmentRow[]
  /** Reading notes: the two reference dates, coverage, "scores are not probabilities", the rule. */
  notes: string[]
}
