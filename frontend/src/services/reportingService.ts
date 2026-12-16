import type { CohortResponse } from '../types/cohorts'
import type { DataSourcesResponse } from '../types/dataSources'
import type { ExportIndex } from '../types/exports'
import type { RetentionSummary } from '../types/retention'
import { apiGet, apiGetFile } from './api'

export const getRetentionSummary = (signal?: AbortSignal) =>
  apiGet<RetentionSummary>('/api/analytics/retention-summary/', undefined, signal)

export const getDataSources = (signal?: AbortSignal) =>
  apiGet<DataSourcesResponse>('/api/analytics/data-sources/', undefined, signal)

export const getExportIndex = (signal?: AbortSignal) =>
  apiGet<ExportIndex>('/api/analytics/exports/', undefined, signal)

export const getCohorts = (signal?: AbortSignal) =>
  apiGet<CohortResponse>('/api/analytics/cohorts/', undefined, signal)

/** One CSV download. The filters are whatever the export index says that export accepts. */
export const downloadExport = (key: string, params: Record<string, string>, signal?: AbortSignal) =>
  apiGetFile(`/api/analytics/exports/${encodeURIComponent(key)}.csv`, params, signal)
