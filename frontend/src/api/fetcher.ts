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

async function send(url: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers)
  if (!SAFE_METHODS.has((init.method ?? 'GET').toUpperCase())) {
    headers.set('X-CSRFToken', await csrfToken())
  }
  const response = await fetch(url, { ...init, headers, credentials: 'same-origin' })
  if (!response.ok) throw await toApiError(response)
  return response
}

export async function apiFetch<T>(url: string, init: RequestInit = {}): Promise<T> {
  const response = await send(url, init)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** The name in `Content-Disposition`, the UTF-8 form first. */
export function attachmentName(header: string | null): string | null {
  if (!header) return null
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(header)
  if (encoded) {
    try {
      return decodeURIComponent(encoded[1])
    } catch {
      // Fall back to the plain name below.
    }
  }
  return /filename="?([^";]+)"?/i.exec(header)?.[1] ?? null
}

/** For endpoints that answer with a file rather than JSON (the GHG workbook). */
export async function apiFile(
  url: string,
  init: RequestInit = {},
): Promise<{ blob: Blob; fileName: string | null }> {
  const response = await send(url, init)
  return {
    blob: await response.blob(),
    fileName: attachmentName(response.headers.get('Content-Disposition')),
  }
}

/** For the endpoint that answers as it writes (the assistant). */
export async function apiStream(
  url: string,
  init: RequestInit = {},
): Promise<ReadableStream<Uint8Array>> {
  const { body } = await send(url, init)
  return body ?? new ReadableStream({ start: (controller) => controller.close() })
}

/** Orval types every generated hook's error as ErrorType<Problem>; ours always throws ApiError. */
// eslint-disable-next-line @typescript-eslint/no-unused-vars
export type ErrorType<_Problem> = ApiError
