// Written from the backend (config/system.py) and checked against the live API by scripts/check-system-contract.mjs.

export interface RateLimit {
  /** The limit as configured, for example "120/min". */
  rate: string
  /** Present when the text could be read. */
  requests?: number
  per?: string
}

export interface SystemInfo {
  access: {
    authentication: string
    summary: string
    stores_data: boolean
    writes: { method: string; path: string; description: string }[]
  }
  limits: {
    requests: RateLimit | null
    downloads: RateLimit | null
    scoring: RateLimit | null
    export_max_rows: number
    score_max_rows: number
    score_max_body_bytes: number
  }
  notes: string[]
}
