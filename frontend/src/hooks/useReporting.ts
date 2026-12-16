import { useQuery } from '@tanstack/react-query'
import { getCohorts, getDataSources, getExportIndex, getRetentionSummary } from '../services/reportingService'

// Components that call the same hook share one request (same query key).
export const useRetentionSummary = () =>
  useQuery({ queryKey: ['reporting', 'retention'], queryFn: ({ signal }) => getRetentionSummary(signal) })

export const useDataSources = () =>
  useQuery({ queryKey: ['reporting', 'data-sources'], queryFn: ({ signal }) => getDataSources(signal) })

export const useExportIndex = () =>
  useQuery({ queryKey: ['reporting', 'exports'], queryFn: ({ signal }) => getExportIndex(signal) })

export const useCohorts = () =>
  useQuery({ queryKey: ['reporting', 'cohorts'], queryFn: ({ signal }) => getCohorts(signal) })
