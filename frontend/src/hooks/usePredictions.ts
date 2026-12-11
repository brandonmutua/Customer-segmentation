import { useQuery } from '@tanstack/react-query'
import {
  getCompareScores,
  getModelPerformance,
  getSingleScores,
  getSnapshotInfo,
} from '../services/predictionService'
import type { ScoreListParams, SingleModel } from '../types/predictions'

export const useSnapshots = () =>
  useQuery({ queryKey: ['predictions', 'snapshots'], queryFn: ({ signal }) => getSnapshotInfo(signal) })

export const useSingleScores = (model: SingleModel, params: ScoreListParams) =>
  useQuery({
    queryKey: ['predictions', 'scores', model, params],
    queryFn: ({ signal }) => getSingleScores(model, params, signal),
  })

export const useCompareScores = (params: ScoreListParams) =>
  useQuery({
    queryKey: ['predictions', 'compare', params],
    queryFn: ({ signal }) => getCompareScores(params, signal),
  })

export const useModelPerformance = () =>
  useQuery({ queryKey: ['predictions', 'models'], queryFn: ({ signal }) => getModelPerformance(signal) })
