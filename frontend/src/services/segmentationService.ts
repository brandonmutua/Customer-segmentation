import type {
  KMeansListResponse,
  KMeansSummaryResponse,
  RfmListResponse,
  RfmSummaryResponse,
  SegmentListParams,
} from '../types/segmentation'
import { apiGet } from './api'

export const getRfmSummary = (signal?: AbortSignal) =>
  apiGet<RfmSummaryResponse>('/api/segmentation/rfm/summary/', undefined, signal)

export const getKMeansSummary = (signal?: AbortSignal) =>
  apiGet<KMeansSummaryResponse>('/api/segmentation/kmeans/summary/', undefined, signal)

export const getRfmCustomers = (params: SegmentListParams, signal?: AbortSignal) =>
  apiGet<RfmListResponse>(
    '/api/segmentation/rfm/',
    { segment: params.segment, limit: params.limit, offset: params.offset, ordering: params.ordering },
    signal,
  )

export const getKMeansCustomers = (params: SegmentListParams, signal?: AbortSignal) =>
  apiGet<KMeansListResponse>(
    '/api/segmentation/kmeans/',
    { segment: params.segment, limit: params.limit, offset: params.offset },
    signal,
  )
