// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, apiFetch } from './fetcher'

function jsonResponse(body: unknown, status: number, contentType = 'application/json') {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': contentType } })
}

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  document.cookie = 'csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 GMT'
})

afterEach(() => {
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('apiFetch', () => {
  it('returns the parsed body of a successful response', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ status: 'ok' }, 200))

    await expect(apiFetch('/api/v1/health')).resolves.toEqual({ status: 'ok' })
  })

  it('turns a problem+json response into an ApiError with field errors', async () => {
    document.cookie = 'csrftoken=abc'
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          type: 'about:blank',
          title: 'Unprocessable Content',
          status: 422,
          detail: 'The request has invalid fields.',
          errors: [{ field: 'text', message: 'String should have at least 1 character' }],
        },
        422,
        'application/problem+json',
      ),
    )

    const error = await apiFetch('/api/v1/accounts/change_name', { method: 'POST' }).catch(
      (e: unknown) => e,
    )

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(422)
    expect((error as ApiError).message).toBe('The request has invalid fields.')
    expect((error as ApiError).fieldErrors).toEqual({
      text: 'String should have at least 1 character',
    })
  })

  it('turns a non-problem failure into an ApiError named after the status', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response('<h1>Bad Gateway</h1>', { status: 502, statusText: 'Bad Gateway' }),
    )

    const error = (await apiFetch('/api/v1/health').catch((e: unknown) => e)) as ApiError

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(502)
    expect(error.message).toBe('Bad Gateway')
  })

  it('sends the CSRF cookie as a header on writes', async () => {
    document.cookie = 'csrftoken=abc'
    fetchMock.mockResolvedValueOnce(jsonResponse({}, 200))

    await apiFetch('/api/v1/accounts/change_name', { method: 'POST' })

    const headers = new Headers(fetchMock.mock.calls[0][1]?.headers)
    expect(headers.get('X-CSRFToken')).toBe('abc')
  })

  it('fetches a CSRF cookie first when there is none', async () => {
    fetchMock.mockImplementationOnce(() => {
      document.cookie = 'csrftoken=fresh'
      return Promise.resolve(new Response(null, { status: 204 }))
    })
    fetchMock.mockResolvedValueOnce(jsonResponse({}, 200))

    await apiFetch('/api/v1/accounts/change_name', { method: 'POST' })

    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/csrf')
    expect(new Headers(fetchMock.mock.calls[1][1]?.headers).get('X-CSRFToken')).toBe('fresh')
  })

  it('does not send a CSRF header on reads', async () => {
    document.cookie = 'csrftoken=abc'
    fetchMock.mockResolvedValueOnce(jsonResponse({}, 200))

    await apiFetch('/api/v1/health')

    expect(new Headers(fetchMock.mock.calls[0][1]?.headers).has('X-CSRFToken')).toBe(false)
  })
})
