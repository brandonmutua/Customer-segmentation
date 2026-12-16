// Written from the backend (analytics/export_views.py) and checked against the live API by
// scripts/check-reporting-contract.mjs.

export interface ExportFilter {
  name: string
  type: string
  /** The accepted values for a choice filter, otherwise null. */
  allowed: string[] | null
  required: boolean
  default: string | number | boolean | null
}

export interface ExportColumn {
  name: string
  description: string
}

export interface ExportItem {
  key: string
  title: string
  description: string
  path: string
  filters: ExportFilter[]
  columns: ExportColumn[]
  notes: string[]
}

export interface ExportIndex {
  /** A download with more rows than this is refused. */
  max_rows: number
  exports: ExportItem[]
  notes: string[]
}
