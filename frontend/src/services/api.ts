/** Shape of every error body the API returns under /api/. */
export interface ApiErrorBody {
  detail: string
  code: string
  errors?: Record<string, string[]>
  available_snapshots?: string[]
}

/** An error from the API, or a failure to reach it (status 0). */
export class ApiError extends Error {
  status: number
  code: string
  body: ApiErrorBody | null
  retryAfterSeconds: number | null

  constructor(
    status: number,
    code: string,
    message: string,
    body: ApiErrorBody | null,
    retryAfterSeconds: number | null,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.body = body
    this.retryAfterSeconds = retryAfterSeconds
  }
}

// Empty in development (the Vite proxy forwards /api to Django). Set VITE_API_BASE_URL for a deployed build.
export const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')

type QueryValue = string | number | boolean | undefined

/** Anonymous GET request that returns parsed JSON. No authentication, no tokens. */
export async function apiGet<T>(
  path: string,
  params?: Record<string, QueryValue>,
  signal?: AbortSignal,
): Promise<T> {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined) query.set(key, String(value))
  }
  const qs = query.toString()
  const url = `${BASE_URL}${path}${qs ? `?${qs}` : ''}`

  let response: Response
  try {
    response = await fetch(url, { headers: { Accept: 'application/json' }, signal })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, 'network_error', 'Could not reach the API. Is it running?', null, null)
  }

  if (!response.ok) {
    let body: ApiErrorBody | null = null
    try {
      body = (await response.json()) as ApiErrorBody
    } catch {
      body = null
    }
    const retryHeader = Number(response.headers.get('Retry-After'))
    throw new ApiError(
      response.status,
      body?.code ?? 'error',
      body?.detail ?? `The API returned HTTP ${response.status}.`,
      body,
      Number.isFinite(retryHeader) && retryHeader > 0 ? retryHeader : null,
    )
  }
  return (await response.json()) as T
}

/** A readable message for any error, including how long to wait after a 429. */
export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 429 && error.retryAfterSeconds !== null) {
      return `${error.message} Try again in ${error.retryAfterSeconds} seconds.`
    }
    return error.message
  }
  return 'Something went wrong.'
}

export interface DownloadedFile {
  blob: Blob
  filename: string
  /** From the X-Export-Row-Count header, or null if the header is missing. */
  rowCount: number | null
}

/** Anonymous GET that returns a file (a CSV download). Failures become ApiError, exactly like apiGet. */
export async function apiGetFile(
  path: string,
  params?: Record<string, QueryValue>,
  signal?: AbortSignal,
): Promise<DownloadedFile> {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined) query.set(key, String(value))
  }
  const qs = query.toString()
  const url = `${BASE_URL}${path}${qs ? `?${qs}` : ''}`

  let response: Response
  try {
    response = await fetch(url, { headers: { Accept: 'text/csv, application/json' }, signal })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, 'network_error', 'Could not reach the API. Is it running?', null, null)
  }

  if (!response.ok) {
    let body: ApiErrorBody | null = null
    try {
      body = (await response.json()) as ApiErrorBody
    } catch {
      body = null
    }
    const retryHeader = Number(response.headers.get('Retry-After'))
    throw new ApiError(
      response.status,
      body?.code ?? 'error',
      body?.detail ?? `The API returned HTTP ${response.status}.`,
      body,
      Number.isFinite(retryHeader) && retryHeader > 0 ? retryHeader : null,
    )
  }

  const disposition = response.headers.get('Content-Disposition') ?? ''
  const name = /filename="([^"]+)"/.exec(disposition)
  const count = response.headers.get('X-Export-Row-Count')
  return {
    blob: await response.blob(),
    filename: name ? name[1] : 'export.csv',
    rowCount: count !== null && /^\d+$/.test(count) ? Number(count) : null,
  }
}
