// Written from the backend (analytics/cohorts.py) and checked against the live API by
// scripts/check-reporting-contract.mjs.

export interface CohortMonth {
  /** Months after the cohort's first month. Offset 0 is the cohort itself and is not listed. */
  offset: number
  active_customers: number
  /** Already a percentage. */
  active_pct: number | null
  returned_by_customers: number
  returned_by_pct: number | null
}

export interface CohortRow {
  /** "YYYY-MM": the month of the customers' first delivered order. */
  cohort_month: string
  /** False for months with too few orders to compare. */
  complete_cohort: boolean
  customers: number
  months: CohortMonth[]
}

export interface OverallOffset {
  offset: number
  cohorts: number
  customers: number
  active_pct: number | null
  returned_by_pct: number | null
}

export interface CohortResponse {
  last_complete_month: string
  min_orders_for_complete_month: number
  definitions: { cohort: string; active: string; returned_by: string; scope: string }
  cohorts: CohortRow[]
  overall: OverallOffset[]
  totals: {
    customers: number
    returned_in_a_later_month: number
    returned_pct: number | null
    customers_in_later_cohorts: number
  }
  notes: string[]
}
