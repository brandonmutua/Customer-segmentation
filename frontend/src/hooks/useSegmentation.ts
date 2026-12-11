import { useQuery } from '@tanstack/react-query'
import {
  getKMeansCustomers,
  getKMeansSummary,
  getRfmCustomers,
  getRfmSummary,
} from '../services/segmentationService'
import type { SegmentListParams } from '../types/segmentation'

export const useRfmSummary = () =>
  useQuery({ queryKey: ['segmentation', 'rfm', 'summary'], queryFn: ({ signal }) => getRfmSummary(signal) })

export const useKMeansSummary = () =>
  useQuery({ queryKey: ['segmentation', 'kmeans', 'summary'], queryFn: ({ signal }) => getKMeansSummary(signal) })

// No keepPreviousData here: when the segment changes, the old segment's customers must not stay on screen.
export const useRfmCustomers = (params: SegmentListParams) =>
  useQuery({
    queryKey: ['segmentation', 'rfm', 'customers', params],
    queryFn: ({ signal }) => getRfmCustomers(params, signal),
  })

export const useKMeansCustomers = (params: SegmentListParams) =>
  useQuery({
    queryKey: ['segmentation', 'kmeans', 'customers', params],
    queryFn: ({ signal }) => getKMeansCustomers(params, signal),
  })
