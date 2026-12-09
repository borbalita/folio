import { env } from '@/lib/env'
import { getAccessToken } from '@/lib/supabase'

const DEFAULT_TIMEOUT_MS = 30_000

export class ApiError extends Error {
  /** HTTP status code; 0 for network/CORS/timeout failures. */
  readonly status: number
  /** True when the request never reached the server (network, CORS, timeout). */
  readonly isNetworkError: boolean
  /** Parsed response body, when the server sent one. */
  readonly body: unknown

  constructor(message: string, status: number, isNetworkError: boolean, body: unknown = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.isNetworkError = isNetworkError
    this.body = body
  }
}

interface RequestOptions {
  body?: unknown
  signal?: AbortSignal
  timeoutMs?: number
}

async function request<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
  const { body, signal, timeoutMs = DEFAULT_TIMEOUT_MS } = options

  const headers: Record<string, string> = {}
  const token = await getAccessToken()
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  // A Blob (e.g. a recorded clip) goes as raw bytes with its own type; anything else as JSON.
  const isBlob = body instanceof Blob
  if (body !== undefined) {
    headers['Content-Type'] = isBlob ? body.type : 'application/json'
  }

  const timeoutSignal = AbortSignal.timeout(timeoutMs)
  const combinedSignal = signal ? AbortSignal.any([signal, timeoutSignal]) : timeoutSignal

  let response: Response
  try {
    response = await fetch(`${env.apiBaseUrl}${path}`, {
      method,
      headers,
      body: isBlob ? body : body !== undefined ? JSON.stringify(body) : undefined,
      signal: combinedSignal,
    })
  } catch {
    const message =
      timeoutSignal.aborted
        ? `Request timed out after ${timeoutMs}ms: ${method} ${path}`
        : `Network error: ${method} ${path}`
    throw new ApiError(message, 0, true, null)
  }

  const responseBody: unknown = await response.json().catch(() => null)

  if (!response.ok) {
    throw new ApiError(
      `API error ${response.status}: ${method} ${path}`,
      response.status,
      false,
      responseBody,
    )
  }

  return responseBody as T
}

function tryParseJson(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

function detailFromBody(body: unknown): string | null {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail: unknown }).detail
    if (typeof detail === 'string' && detail.trim()) {
      return detail
    }
  }
  return null
}

const ASSISTANT_UNAVAILABLE = "The assistant couldn't complete this answer. Try again."
const UNEXPECTED_ERROR = 'Something went wrong. Try again.'

const KNOWN_USER_MESSAGES = new Set([
  ASSISTANT_UNAVAILABLE,
  UNEXPECTED_ERROR,
  "Can't reach the API. Check that the backend is running.",
  'Your session expired. Please sign in again.',
  "You don't have access to this thread.",
  'This thread was not found.',
  'This request is invalid.',
])

const FASTAPI_DETAILS: Record<string, string> = {
  Forbidden: "You don't have access to this thread.",
  'Thread not found': 'This thread was not found.',
  'Not authenticated': 'Your session expired. Please sign in again.',
}

function mappedDetail(detail: string): string | null {
  return FASTAPI_DETAILS[detail] ?? null
}

function fromUnknownMessage(message: string): string {
  if (KNOWN_USER_MESSAGES.has(message)) {
    return message
  }
  for (const known of KNOWN_USER_MESSAGES) {
    if (message.includes(known)) {
      return known
    }
  }
  const detail = detailFromBody(tryParseJson(message))
  if (detail) {
    return mappedDetail(detail) ?? UNEXPECTED_ERROR
  }
  return UNEXPECTED_ERROR
}

/** User-facing message for API and stream failures. */
export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.isNetworkError) {
      return "Can't reach the API. Check that the backend is running."
    }
    if (error.status === 401) {
      return 'Your session expired. Please sign in again.'
    }
    if (error.status === 403) {
      return "You don't have access to this thread."
    }
    if (error.status === 404) {
      return 'This thread was not found.'
    }
    if (error.status === 422) {
      return 'This request is invalid.'
    }
    if (error.status === 502) {
      return ASSISTANT_UNAVAILABLE
    }
    if (error.status === 500) {
      return UNEXPECTED_ERROR
    }
    const detail = detailFromBody(error.body)
    if (detail) {
      return mappedDetail(detail) ?? UNEXPECTED_ERROR
    }
    return UNEXPECTED_ERROR
  }
  if (error instanceof Error) {
    return fromUnknownMessage(error.message)
  }
  return UNEXPECTED_ERROR
}

/** User-facing message for routes whose `detail` is written for the user (Finance bank routes). */
export function describeApiErrorDetail(error: unknown): string {
  if (
    error instanceof ApiError &&
    !error.isNetworkError &&
    (error.status === 400 || error.status === 502 || error.status === 503)
  ) {
    const detail = detailFromBody(error.body)
    if (detail) {
      return detail
    }
  }
  return describeApiError(error)
}

/** Fetches a binary response (e.g. a PDF) with the same auth and error rules as JSON calls. */
async function getBlob(path: string, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<Blob> {
  const headers: Record<string, string> = {}
  const token = await getAccessToken()
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  let response: Response
  try {
    response = await fetch(`${env.apiBaseUrl}${path}`, {
      headers,
      signal: AbortSignal.timeout(timeoutMs),
    })
  } catch {
    throw new ApiError(`Network error: GET ${path}`, 0, true, null)
  }

  if (!response.ok) {
    const responseBody: unknown = await response.json().catch(() => null)
    throw new ApiError(
      `API error ${response.status}: GET ${path}`,
      response.status,
      false,
      responseBody,
    )
  }
  return response.blob()
}

export const http = {
  getBlob,
  get: <T>(path: string, options?: RequestOptions) => request<T>('GET', path, options),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>('POST', path, { ...options, body }),
  put: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>('PUT', path, { ...options, body }),
  patch: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>('PATCH', path, { ...options, body }),
  delete: <T>(path: string, options?: RequestOptions) => request<T>('DELETE', path, options),
}
