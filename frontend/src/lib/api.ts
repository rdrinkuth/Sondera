/**
 * Every call to the Sondera backend goes through this file.
 *
 * apiFetch() adds the base URL, JSON encoding and (from Task 6) the Supabase access
 * token, and turns any failure into an ApiError so pages handle errors one way.
 */

const API_URL: string = import.meta.env.VITE_API_URL ?? ''
if (!API_URL) {
  // Fail loudly in development instead of sending requests to the wrong place.
  throw new Error('VITE_API_URL is not set. Copy frontend/.env.example to frontend/.env.')
}

/** A failed API call. status 0 means the request never got a response (network down, CORS). */
export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, message: string, detail?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

type Method = 'GET' | 'POST' | 'PATCH' | 'DELETE'

export interface ApiOptions {
  method?: Method
  body?: unknown
  /** Supabase access token for protected routes. */
  token?: string
  signal?: AbortSignal
}

export async function apiFetch<T>(path: string, options: ApiOptions = {}): Promise<T> {
  // Only relative API paths: a full URL (or "//host") here would send the user's
  // token to some other server.
  if (!path.startsWith('/') || path.startsWith('//')) {
    throw new Error(`apiFetch expects a path like "/me", got ${JSON.stringify(path)}`)
  }

  const headers: Record<string, string> = { Accept: 'application/json' }
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (options.token) headers['Authorization'] = `Bearer ${options.token}`

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      credentials: 'omit', // we authenticate with the header above, never cookies
      signal: options.signal,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err
    throw new ApiError(0, 'Could not reach the server')
  }

  const data: unknown = response.status === 204 ? undefined : await response.json().catch(() => undefined)

  if (!response.ok) {
    // FastAPI errors look like {"detail": "..."} (or a list, for validation errors).
    const detail = isRecord(data) ? data['detail'] : undefined
    const message = typeof detail === 'string' ? detail : `Request failed (${response.status})`
    throw new ApiError(response.status, message, detail ?? data)
  }
  return data as T
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

// ---------- Endpoints ----------

export interface Health {
  status: 'ok' | 'error'
  db: 'ok' | 'unreachable'
}

export function getHealth(signal?: AbortSignal): Promise<Health> {
  return apiFetch<Health>('/health', { signal })
}
