export type SegmentationModel = 'rfm' | 'kmeans'

export interface SegmentationState {
  model: SegmentationModel
  /** The selected segment name, or null. Checked against the summary before it is used. */
  segment: string | null
  offset: number
}

const toInt = (value: string | null): number | null =>
  value !== null && /^\d+$/.test(value) ? Number(value) : null

/** Read the page state from the URL. Anything invalid falls back to the default. */
export function parseSegmentationState(params: URLSearchParams): SegmentationState {
  const segment = params.get('segment')
  return {
    model: params.get('model') === 'kmeans' ? 'kmeans' : 'rfm',
    segment: segment !== null && segment !== '' ? segment : null,
    offset: toInt(params.get('offset')) ?? 0,
  }
}

/** Write the page state to URL parameters, leaving defaults out. */
export function toSegmentationParams(state: SegmentationState): URLSearchParams {
  const params = new URLSearchParams()
  if (state.model !== 'rfm') params.set('model', state.model)
  if (state.segment !== null) params.set('segment', state.segment)
  if (state.offset > 0) params.set('offset', String(state.offset))
  return params
}
