import type { PredictionView } from '../types/predictions'
import { isValidCustomerId } from './customerQuery'

export interface PredictionState {
  view: PredictionView
  /** The snapshot in the URL, or null for the latest. Checked against the available dates before use. */
  snapshot: string | null
  ordering: string
  offset: number
  customerId: string | null
}

interface OrderingOption {
  value: string
  label: string
}

const SINGLE_OPTIONS: OrderingOption[] = [
  { value: '-score', label: 'Highest score first' },
  { value: 'score', label: 'Lowest score first' },
  { value: 'customer_unique_id', label: 'Customer ID' },
]

// These are exactly the orderings the API accepts for each view.
export const ORDERING_OPTIONS: Record<PredictionView, OrderingOption[]> = {
  logistic: SINGLE_OPTIONS,
  lightgbm: SINGLE_OPTIONS,
  compare: [
    { value: '-logistic_score', label: 'Highest Logistic Regression score first' },
    { value: 'logistic_score', label: 'Lowest Logistic Regression score first' },
    { value: '-lightgbm_score', label: 'Highest LightGBM score first' },
    { value: 'lightgbm_score', label: 'Lowest LightGBM score first' },
    { value: 'customer_unique_id', label: 'Customer ID' },
  ],
}

const DEFAULT_ORDERING: Record<PredictionView, string> = {
  logistic: '-score',
  lightgbm: '-score',
  compare: '-logistic_score',
}

export const defaultOrdering = (view: PredictionView) => DEFAULT_ORDERING[view]

const VIEWS: readonly string[] = ['logistic', 'lightgbm', 'compare']
const isView = (value: string | null): value is PredictionView => value !== null && VIEWS.includes(value)

const toInt = (value: string | null): number | null =>
  value !== null && /^\d+$/.test(value) ? Number(value) : null

/** Read the page state from the URL. Anything invalid falls back to the default. */
export function parsePredictionState(params: URLSearchParams): PredictionState {
  const viewParam = params.get('view')
  const view: PredictionView = isView(viewParam) ? viewParam : 'logistic'
  const snapshot = params.get('snapshot')
  const ordering = params.get('ordering')
  const customer = params.get('customer')
  return {
    view,
    snapshot: snapshot !== null && /^\d{4}-\d{2}-\d{2}$/.test(snapshot) ? snapshot : null,
    ordering: ORDERING_OPTIONS[view].some((option) => option.value === ordering)
      ? (ordering as string)
      : DEFAULT_ORDERING[view],
    offset: toInt(params.get('offset')) ?? 0,
    customerId: customer !== null && isValidCustomerId(customer) ? customer : null,
  }
}

/** Write the page state to URL parameters, leaving defaults out. */
export function toPredictionParams(state: PredictionState): URLSearchParams {
  const params = new URLSearchParams()
  if (state.view !== 'logistic') params.set('view', state.view)
  if (state.snapshot !== null) params.set('snapshot', state.snapshot)
  if (state.ordering !== DEFAULT_ORDERING[state.view]) params.set('ordering', state.ordering)
  if (state.offset > 0) params.set('offset', String(state.offset))
  if (state.customerId !== null) params.set('customer', state.customerId)
  return params
}
