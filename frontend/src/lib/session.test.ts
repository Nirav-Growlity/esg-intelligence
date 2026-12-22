import { QueryClient } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { loadFeatures, loadSession } from './session'

const answer = (status: number, body: unknown) =>
  vi.stubGlobal(
    'fetch',
    vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    ),
  )

afterEach(() => vi.unstubAllGlobals())

describe('loadSession', () => {
  it('keeps the last answer when the server is down, so the page stays', async () => {
    const client = new QueryClient()
    answer(200, { user: { name: 'Demo' } })
    await loadSession(client)
    answer(503, {})
    expect(await loadSession(client, { fresh: true })).toEqual({ user: { name: 'Demo' } })
  })

  it('never keeps it once the server says nobody is signed in', async () => {
    const client = new QueryClient()
    answer(200, { user: { name: 'Demo' } })
    await loadSession(client)
    answer(401, {})
    expect(await loadSession(client, { fresh: true })).toBeNull()
  })

  it('never keeps it once the server refuses', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    answer(200, { user: { name: 'Demo' }, states: {} })
    await loadSession(client)
    await loadFeatures(client)
    await client.invalidateQueries()
    answer(403, {})
    await expect(loadSession(client, { fresh: true })).rejects.toThrow()
    await expect(loadFeatures(client)).rejects.toThrow()
  })

  it('still fails with nothing to fall back on', async () => {
    answer(503, {})
    await expect(loadSession(new QueryClient())).rejects.toThrow()
    await expect(
      loadFeatures(new QueryClient({ defaultOptions: { queries: { retry: false } } })),
    ).rejects.toThrow()
  })
})
