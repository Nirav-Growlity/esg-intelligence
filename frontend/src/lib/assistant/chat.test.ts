// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/fetcher'
import type { ConversationOut, MessageRow } from '@/api/generated/model'

import { resetAddData, useAddData } from './add-data'
import { ask, openConversation, resetChat, retry, startNew, stop, useChat } from './chat'

const api = vi.hoisted(() => ({ ask: vi.fn(), conversation: vi.fn(), stream: vi.fn() }))

vi.mock('@/api/generated/assistant/assistant', () => ({
  assistantAsk: api.ask,
  assistantConversation: api.conversation,
}))
vi.mock('@/api/fetcher', async (original) => ({
  ...(await original<typeof import('@/api/fetcher')>()),
  apiStream: api.stream,
}))

const PLACE = { page: 'sites' }

/** A stream the test writes to, closed by an abort as the browser does it. */
function openStream(signal?: AbortSignal) {
  let controller!: ReadableStreamDefaultController<Uint8Array>
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) })
  signal?.addEventListener('abort', () =>
    controller.error(new DOMException('Aborted', 'AbortError')),
  )
  return {
    body,
    send: (event: object) =>
      controller.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`)),
    close: () => controller.close(),
  }
}

let live: ReturnType<typeof openStream>
let asked = 0

beforeEach(() => {
  asked = 0
  api.ask.mockImplementation(() => {
    asked += 1
    return Promise.resolve({
      result: { conversationId: 'c1', questionId: `q${asked}`, answerId: `a${asked}` },
    })
  })
  api.stream.mockImplementation((_url: string, init: RequestInit) => {
    live = openStream(init.signal ?? undefined)
    return Promise.resolve(live.body)
  })
})

afterEach(() => {
  resetChat()
  resetAddData()
  vi.resetAllMocks()
  vi.useRealTimers()
})

const messages = () => useChat.getState().messages
const answer = () => messages().at(-1)
const until = (check: () => void) => vi.waitFor(check, { interval: 1 })

const END = { type: 'end', status: 'done', error: '', unverified: [] }

/** Asks and waits for the answer's stream to open. */
async function asking(text: string) {
  const before = api.stream.mock.calls.length
  const done = ask(text, PLACE)
  await until(() => expect(api.stream.mock.calls.length).toBe(before + 1))
  return done
}

async function answered(text: string, reply: string) {
  const before = api.stream.mock.calls.length
  const done = ask(text, PLACE)
  await until(() => expect(api.stream.mock.calls.length).toBe(before + 1))
  live.send({ type: 'text', text: reply })
  live.send(END)
  live.close()
  await done
}

const row = (over: Partial<MessageRow>): MessageRow => ({
  id: 'x',
  role: 'user',
  parts: [],
  status: 'done',
  error: '',
  steps: [],
  unverified: [],
  createdAt: '2026-12-24T00:00:00Z',
  ...over,
})

describe('asking', () => {
  it('shows the question at once, then the answer as it arrives', async () => {
    const done = ask('  What is Scope 2?  ', PLACE)
    expect(messages().map((m) => m.role)).toEqual(['user', 'assistant'])
    expect(messages()[0].parts).toEqual([{ type: 'text', text: 'What is Scope 2?' }])
    expect(answer()?.status).toBe('waiting')
    await until(() => expect(api.stream).toHaveBeenCalled())
    expect(api.stream.mock.calls[0][0]).toBe('/api/v1/assistant/answers/a1/stream')
    live.send({ type: 'text', text: 'Bought energy' })
    await until(() => expect(answer()?.parts).toEqual([{ type: 'text', text: 'Bought energy' }]))
    expect(useChat.getState().busy).toBe(true)
    live.send(END)
    live.close()
    await done
    expect(answer()?.status).toBe('done')
    expect(useChat.getState()).toMatchObject({ busy: false, conversationId: 'c1' })
  })

  it('goes on in the same conversation', async () => {
    await answered('One', '1')
    await answered('Two', '2')
    expect(api.ask.mock.calls[0][0]).toMatchObject({ text: 'One', conversationId: null })
    expect(api.ask.mock.calls[1][0]).toMatchObject({ text: 'Two', conversationId: 'c1' })
    expect(messages()).toHaveLength(4)
  })

  it('gives the words back when the question is refused', async () => {
    api.ask.mockRejectedValue(
      new ApiError({ type: 'too_many', title: 'Too many', status: 429, detail: 'Wait a little.' }),
    )
    await ask('Again?', PLACE)
    expect(useChat.getState()).toMatchObject({ messages: [], draft: 'Again?', busy: false })
    expect(useChat.getState().refusal).toBeInstanceOf(ApiError)
  })

  it('keeps what a broken connection had written and says it broke', async () => {
    const done = ask('Long one', PLACE)
    await until(() => expect(api.stream).toHaveBeenCalled())
    live.send({ type: 'text', text: 'Half' })
    live.close()
    await done
    expect(answer()).toMatchObject({
      status: 'failed',
      error: 'unavailable',
      parts: [{ type: 'text', text: 'Half' }],
    })
  })

  it('takes one question at a time', async () => {
    void asking('First')
    await until(() => expect(api.stream).toHaveBeenCalled())
    await ask('Second', PLACE)
    expect(api.ask).toHaveBeenCalledTimes(1)
  })
})

describe('the window that adds data', () => {
  const OFFER = { type: 'link' as const, page: 'add-data' }
  const adding = () => useAddData.getState().open

  /** Asks and lets the answer bring one link. */
  async function offered(part: object) {
    const done = ask('Here is my bill', PLACE)
    await until(() => expect(api.stream).toHaveBeenCalled())
    live.send({ type: 'part', part })
    await until(() => expect(answer()?.parts).toHaveLength(1))
    const opened = adding()
    live.send(END)
    live.close()
    await done
    return opened
  }

  it('opens as soon as an answer offers it', async () => {
    useChat.setState({ open: true })
    expect(await offered(OFFER)).toBe(true)
  })

  it('stays shut for a link to a page', async () => {
    useChat.setState({ open: true })
    expect(await offered({ type: 'link', page: 'sites' })).toBe(false)
  })

  it('does not open over the page of a person who closed the panel', async () => {
    expect(await offered(OFFER)).toBe(false)
  })

  it('stays shut when a saved conversation holds the offer', async () => {
    useChat.setState({ open: true })
    api.conversation.mockResolvedValue({
      id: 'c9',
      title: '',
      messages: [row({ id: 'q' }), row({ id: 'a', role: 'assistant', parts: [OFFER] })],
    })
    await openConversation('c9')
    expect(answer()?.parts).toEqual([OFFER])
    expect(adding()).toBe(false)
  })
})

describe('stopping', () => {
  it('closes the stream and keeps the words', async () => {
    const done = ask('Long one', PLACE)
    await until(() => expect(api.stream).toHaveBeenCalled())
    live.send({ type: 'text', text: 'So far' })
    await until(() => expect(answer()?.parts).toHaveLength(1))
    stop()
    await done
    expect(answer()).toMatchObject({ status: 'stopped', parts: [{ type: 'text', text: 'So far' }] })
    expect(useChat.getState().busy).toBe(false)
  })

  it('never opens the stream of a question stopped while it was sent', async () => {
    let answerAsk!: (value: unknown) => void
    api.ask.mockReturnValue(new Promise((resolve) => (answerAsk = resolve)))
    const done = ask('Never mind', PLACE)
    stop()
    answerAsk({ result: { conversationId: 'c1', questionId: 'q1', answerId: 'a1' } })
    await done
    expect(api.stream).not.toHaveBeenCalled()
    expect(answer()?.status).toBe('stopped')
    // Its real id, so it can be asked again in its own place.
    expect(messages()[0].id).toBe('q1')
  })
})

describe('asking again', () => {
  it('puts the same question in its own place', async () => {
    await answered('One', '1')
    await answered('Two', '2')
    const done = retry(PLACE)
    await until(() => expect(api.stream).toHaveBeenCalledTimes(3))
    expect(api.ask.mock.calls[2][0]).toMatchObject({ text: 'Two', replaces: 'q2' })
    expect(messages()).toHaveLength(4)
    live.send(END)
    live.close()
    await done
  })

  it('brings the old answer back when the change is refused', async () => {
    await answered('One', '1')
    api.ask.mockRejectedValue(new TypeError('offline'))
    await ask('One, but different', PLACE, 'q1')
    expect(messages()).toHaveLength(2)
    expect(answer()?.parts).toEqual([{ type: 'text', text: '1' }])
    expect(useChat.getState().draft).toBe('One, but different')
  })
})

describe('other conversations', () => {
  const saved = (over: Partial<ConversationOut> = {}): ConversationOut => ({
    id: 'c9',
    title: 'Old one',
    messages: [
      row({ id: 'q', parts: [{ type: 'text', text: 'Old' }] }),
      row({ id: 'a', role: 'assistant', steps: [{ tool: 'get_emissions', ok: false }] }),
    ],
    ...over,
  })

  it('opens a saved one', async () => {
    api.conversation.mockResolvedValue(saved())
    await openConversation('c9')
    expect(useChat.getState()).toMatchObject({ conversationId: 'c9', loading: false })
    expect(answer()?.steps).toEqual([{ tool: 'get_emissions', state: 'refused' }])
  })

  it('looks again while its last answer is still being written elsewhere', async () => {
    vi.useFakeTimers()
    api.conversation.mockResolvedValueOnce(
      saved({
        messages: [row({ id: 'q' }), row({ id: 'a', role: 'assistant', status: 'running' })],
      }),
    )
    api.conversation.mockResolvedValueOnce(saved())
    await openConversation('c9')
    expect(answer()?.status).toBe('running')
    await vi.advanceTimersByTimeAsync(2500)
    expect(answer()?.status).toBe('done')
  })

  it('takes no question while one is on its way', async () => {
    let late!: (value: ConversationOut) => void
    api.conversation.mockReturnValueOnce(new Promise((resolve) => (late = resolve)))
    const opening = openConversation('c9')
    await ask('Too early', PLACE)
    expect(api.ask).not.toHaveBeenCalled()
    late(saved())
    await opening
    expect(useChat.getState()).toMatchObject({ loading: false, busy: false })
    expect(messages()).toHaveLength(2)
  })

  it('ends an unfinished answer when something else is asked', async () => {
    api.conversation.mockResolvedValue(
      saved({
        messages: [row({ id: 'q' }), row({ id: 'a', role: 'assistant', status: 'waiting' })],
      }),
    )
    await openConversation('c9')
    await answered('Another', 'Yes')
    expect(messages().map((m) => m.status)).toEqual(['done', 'stopped', 'done', 'done'])
  })

  it('ignores one that arrives after another was opened', async () => {
    let late!: (value: ConversationOut) => void
    api.conversation.mockReturnValueOnce(new Promise((resolve) => (late = resolve)))
    const first = openConversation('c8')
    startNew()
    late(saved({ id: 'c8' }))
    await first
    expect(useChat.getState()).toMatchObject({ conversationId: null, messages: [] })
  })

  it('stops the answer under way before leaving it', async () => {
    const done = ask('One', PLACE)
    await until(() => expect(api.stream).toHaveBeenCalled())
    startNew()
    await done
    expect(useChat.getState()).toMatchObject({ messages: [], busy: false, conversationId: null })
  })

  it('leaves nothing behind for the next person', async () => {
    await answered('Private', 'Yes')
    useChat.setState({ draft: 'half', open: true })
    resetChat()
    expect(useChat.getState()).toMatchObject({
      messages: [],
      draft: '',
      open: false,
      conversationId: null,
    })
  })
})
