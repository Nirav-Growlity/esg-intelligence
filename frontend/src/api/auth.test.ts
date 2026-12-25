// @vitest-environment jsdom
import {
  checkResetKey,
  confirmCode,
  requestCode,
  requestPasswordReset,
  resetPassword,
  signInWithPassword,
  signOut,
} from './auth'

const BASE = '/api/auth/browser/v1'

function reply(status: number, body: unknown = { status }) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
  document.cookie = 'csrftoken=token-123'
})

afterEach(() => vi.unstubAllGlobals())

function lastCall() {
  const [url, init] = fetchMock.mock.calls.at(-1) ?? []
  const headers = new Headers(init?.headers)
  const body = typeof init?.body === 'string' ? (JSON.parse(init.body) as unknown) : null
  return { url, method: init?.method, headers, body }
}

describe('signInWithPassword', () => {
  it('posts the email, password and keep-signed-in choice with the CSRF token', async () => {
    fetchMock.mockResolvedValue(reply(200, { status: 200, meta: { is_authenticated: true } }))

    const outcome = await signInWithPassword({ email: 'a@b.co', password: 'pw', remember: true })

    expect(outcome).toEqual({ ok: true })
    const call = lastCall()
    expect(call.url).toBe(`${BASE}/auth/login`)
    expect(call.method).toBe('POST')
    expect(call.headers.get('X-CSRFToken')).toBe('token-123')
    expect(call.body).toEqual({ email: 'a@b.co', password: 'pw', remember: true })
  })

  it('returns the server errors when the sign-in is refused', async () => {
    const errors = [{ message: 'Invalid email or password', code: 'email_password_mismatch' }]
    fetchMock.mockResolvedValue(reply(400, { status: 400, errors }))

    const outcome = await signInWithPassword({ email: 'a@b.co', password: 'x', remember: false })

    expect(outcome).toEqual({ ok: false, status: 400, errors })
  })

  it('gives an empty error list when the body has none, as for rate limits', async () => {
    fetchMock.mockResolvedValue(new Response('', { status: 429 }))

    const outcome = await signInWithPassword({ email: 'a@b.co', password: 'x', remember: false })

    expect(outcome).toEqual({ ok: false, status: 429, errors: [] })
  })
})

describe('email code', () => {
  it('treats the pending code step as a sent code', async () => {
    fetchMock.mockResolvedValue(
      reply(401, { status: 401, data: { flows: [{ id: 'login_by_code', is_pending: true }] } }),
    )

    const outcome = await requestCode({ email: 'a@b.co', remember: false })

    expect(outcome).toEqual({ ok: true })
    expect(lastCall().url).toBe(`${BASE}/auth/code/request`)
    expect(lastCall().body).toEqual({ email: 'a@b.co', remember: false })
  })

  it('confirms the code and signs in', async () => {
    fetchMock.mockResolvedValue(reply(200))

    expect(await confirmCode('123456')).toEqual({ ok: true })
    expect(lastCall().url).toBe(`${BASE}/auth/code/confirm`)
    expect(lastCall().body).toEqual({ code: '123456' })
  })

  it('reports a wrong code', async () => {
    const errors = [{ message: 'Incorrect code.', code: 'incorrect_code', param: 'code' }]
    fetchMock.mockResolvedValue(reply(400, { status: 400, errors }))

    expect(await confirmCode('000000')).toEqual({ ok: false, status: 400, errors })
  })
})

describe('password reset', () => {
  it('requests a link for the email', async () => {
    fetchMock.mockResolvedValue(reply(200))

    expect(await requestPasswordReset('a@b.co')).toEqual({ ok: true })
    expect(lastCall().url).toBe(`${BASE}/auth/password/request`)
    expect(lastCall().body).toEqual({ email: 'a@b.co' })
  })

  it('checks a link key in a header, without a body', async () => {
    fetchMock.mockResolvedValue(reply(200))

    expect(await checkResetKey('key-1')).toBe(true)
    expect(lastCall().method).toBe('GET')
    expect(lastCall().headers.get('X-Password-Reset-Key')).toBe('key-1')
  })

  it('reports a used or expired key', async () => {
    fetchMock.mockResolvedValue(reply(400))

    expect(await checkResetKey('old')).toBe(false)
  })

  it('counts the signed-out reply after a reset as done', async () => {
    fetchMock.mockResolvedValue(reply(401))

    expect(await resetPassword({ key: 'k', password: 'N3w-pass!' })).toEqual({ ok: true })
    expect(lastCall().body).toEqual({ key: 'k', password: 'N3w-pass!' })
  })

  it('reports a key that no longer works', async () => {
    const errors = [{ message: 'The password reset token was invalid.', param: 'key' }]
    fetchMock.mockResolvedValue(reply(400, { status: 400, errors }))

    expect(await resetPassword({ key: 'k', password: 'N3w-pass!' })).toEqual({
      ok: false,
      status: 400,
      errors,
    })
  })
})

describe('signOut', () => {
  it('deletes the session; the signed-out reply means done', async () => {
    fetchMock.mockResolvedValue(reply(401))

    expect(await signOut()).toEqual({ ok: true })
    expect(lastCall().url).toBe(`${BASE}/auth/session`)
    expect(lastCall().method).toBe('DELETE')
    expect(lastCall().headers.get('X-CSRFToken')).toBe('token-123')
  })
})
