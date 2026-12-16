/**
 * Sign-in through django-allauth headless (ADR 0010), the only endpoints outside /api/v1.
 * Who is signed in comes from GET /api/v1/accounts/session, not from here.
 */
import { csrfToken } from './fetcher'

const BASE = '/api/auth/browser/v1'

export interface AuthErrorItem {
  message: string
  code?: string
  param?: string
}

export type AuthOutcome = { ok: true } | { ok: false; status: number; errors: AuthErrorItem[] }

async function call(
  method: 'GET' | 'POST' | 'DELETE',
  path: string,
  { body, headers }: { body?: unknown; headers?: Record<string, string> } = {},
): Promise<{ status: number; errors: AuthErrorItem[] }> {
  const sent = new Headers(headers)
  if (method !== 'GET') sent.set('X-CSRFToken', await csrfToken())
  if (body !== undefined) sent.set('Content-Type', 'application/json')
  const response = await fetch(`${BASE}${path}`, {
    method,
    headers: sent,
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'same-origin',
  })
  const payload = (await response.json().catch(() => null)) as { errors?: AuthErrorItem[] } | null
  return { status: response.status, errors: payload?.errors ?? [] }
}

/** `done` lists the statuses that mean success for that endpoint; allauth answers 401 when
 * the step worked but nobody is signed in afterwards (a code was sent, a reset, a sign-out). */
async function outcome(
  reply: Promise<{ status: number; errors: AuthErrorItem[] }>,
  done: number[],
): Promise<AuthOutcome> {
  const { status, errors } = await reply
  return done.includes(status) ? { ok: true } : { ok: false, status, errors }
}

export function signInWithPassword(input: {
  email: string
  password: string
  remember: boolean
}): Promise<AuthOutcome> {
  return outcome(call('POST', '/auth/login', { body: input }), [200])
}

export function requestCode(input: { email: string; remember: boolean }): Promise<AuthOutcome> {
  return outcome(call('POST', '/auth/code/request', { body: input }), [200, 401])
}

export function confirmCode(code: string): Promise<AuthOutcome> {
  return outcome(call('POST', '/auth/code/confirm', { body: { code } }), [200])
}

export function requestPasswordReset(email: string): Promise<AuthOutcome> {
  return outcome(call('POST', '/auth/password/request', { body: { email } }), [200])
}

export async function checkResetKey(key: string): Promise<boolean> {
  const { status } = await call('GET', '/auth/password/reset', {
    headers: { 'X-Password-Reset-Key': key },
  })
  return status === 200
}

export function resetPassword(input: { key: string; password: string }): Promise<AuthOutcome> {
  return outcome(call('POST', '/auth/password/reset', { body: input }), [200, 401])
}

export function signOut(): Promise<AuthOutcome> {
  return outcome(call('DELETE', '/auth/session'), [200, 401])
}
