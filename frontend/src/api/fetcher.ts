/** The one HTTP client: every generated hook calls it (orval.config.ts sets it as the mutator). */

interface Problem {
  type: string
  title: string
  status: number
  detail?: string | null
  errors?: { field: string; message: string }[] | null
}

export class ApiError extends Error {
  readonly status: number
  readonly problem: Problem

  constructor(problem: Problem) {
    super(problem.detail ?? problem.title)
    this.name = 'ApiError'
    this.status = problem.status
    this.problem = problem
  }

  get fieldErrors(): Record<string, string> {
    return Object.fromEntries((this.problem.errors ?? []).map((e) => [e.field, e.message]))
  }
}

const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS'])

function readCsrfCookie(): string | undefined {
  return document.cookie
    .split('; ')
    .find((part) => part.startsWith('csrftoken='))
    ?.slice('csrftoken='.length)
}

export async function csrfToken(): Promise<string> {
  const existing = readCsrfCookie()
  if (existing) return existing
  await fetch('/api/v1/csrf', { credentials: 'same-origin' })
  return readCsrfCookie() ?? ''
}

async function toApiError(response: Response): Promise<ApiError> {
  if (response.headers.get('Content-Type')?.startsWith('application/problem+json')) {
    return new ApiError((await response.json()) as Problem)
  }
  return new ApiError({
    type: 'about:blank',
    title: response.statusText || `HTTP ${response.status}`,
    status: response.status,
  })
}

export async function apiFetch<T>(url: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (!SAFE_METHODS.has((init.method ?? 'GET').toUpperCase())) {
    headers.set('X-CSRFToken', await csrfToken())
  }
  const response = await fetch(url, { ...init, headers, credentials: 'same-origin' })
  if (!response.ok) throw await toApiError(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** Orval types every generated hook's error as ErrorType<Problem>; ours always throws ApiError. */
// eslint-disable-next-line @typescript-eslint/no-unused-vars
export type ErrorType<_Problem> = ApiError
