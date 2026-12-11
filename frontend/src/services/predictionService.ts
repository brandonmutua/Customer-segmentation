import type {
  CompareListResponse,
  PerformanceResponse,
  ScoreListParams,
  SingleListResponse,
  SingleModel,
  SnapshotInfo,
} from '../types/predictions'
import { apiGet } from './api'

const SINGLE_PATHS: Record<SingleModel, string> = {
  logistic: '/api/predictions/repeat-purchase/',
  lightgbm: '/api/predictions/challenger/',
}

const listQuery = (params: ScoreListParams) => ({
  snapshot: params.snapshot,
  limit: params.limit,
  offset: params.offset,
  ordering: params.ordering,
  customer_id: params.customer_id,
})

export const getSingleScores = (model: SingleModel, params: ScoreListParams, signal?: AbortSignal) =>
  apiGet<SingleListResponse>(SINGLE_PATHS[model], listQuery(params), signal)

export const getCompareScores = (params: ScoreListParams, signal?: AbortSignal) =>
  apiGet<CompareListResponse>('/api/predictions/compare/', listQuery(params), signal)

export const getModelPerformance = (signal?: AbortSignal) =>
  apiGet<PerformanceResponse>('/api/predictions/models/', undefined, signal)

/** Available snapshot dates and the default (latest) one, from a one-row request with no snapshot given. */
export async function getSnapshotInfo(signal?: AbortSignal): Promise<SnapshotInfo> {
  const response = await apiGet<SingleListResponse>(SINGLE_PATHS.logistic, { limit: 1 }, signal)
  return { available: response.metadata.available_snapshots, latest: response.metadata.snapshot_date }
}
