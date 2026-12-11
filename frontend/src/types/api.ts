export interface HealthResponse {
  status: string
}

export interface Paginated<TItem, TMetadata> {
  count: number
  limit: number
  offset: number
  metadata: TMetadata
  results: TItem[]
}
