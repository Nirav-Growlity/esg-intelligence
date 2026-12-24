import { describe, expect, it } from 'vitest'

import { applyEvent, type AnswerEvent, readEvents, type RunningAnswer } from './events'

const EMPTY: RunningAnswer = { parts: [], steps: [], status: 'running', error: '', unverified: [] }

const play = (...events: AnswerEvent[]) => events.reduce(applyEvent, EMPTY)

const link = { type: 'link', page: 'sites' } as const

async function read(...chunks: Uint8Array[]) {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk)
      controller.close()
    },
  })
  const events = []
  for await (const event of readEvents(body)) events.push(event)
  return events
}

const bytes = (text: string) => new TextEncoder().encode(text)

describe('applyEvent', () => {
  it('joins text until a part comes between', () => {
    const answer = play(
      { type: 'text', text: 'Your sites ' },
      { type: 'text', text: 'are here.' },
      { type: 'part', part: link },
      { type: 'text', text: 'Anything else?' },
    )
    expect(answer.parts).toEqual([
      { type: 'text', text: 'Your sites are here.' },
      link,
      { type: 'text', text: 'Anything else?' },
    ])
  })

  it('takes back what a broken-off reply showed', () => {
    const answer = play(
      { type: 'text', text: 'Kept' },
      { type: 'text', text: ' and lost' },
      { type: 'part', part: link },
      { type: 'rewind', parts: 1, length: 4 },
      { type: 'text', text: '.' },
    )
    expect(answer.parts).toEqual([{ type: 'text', text: 'Kept.' }])
  })

  it('takes everything back when nothing was shown before', () => {
    const answer = play({ type: 'text', text: 'Lost' }, { type: 'rewind', parts: 0, length: 0 })
    expect(answer.parts).toEqual([])
  })

  it('follows a lookup from its start to its end', () => {
    const running = play({ type: 'step', index: 0, tool: 'get_emissions', state: 'running' })
    expect(running.steps).toEqual([{ tool: 'get_emissions', state: 'running' }])
    const done = applyEvent(running, {
      type: 'step',
      index: 0,
      tool: 'get_emissions',
      state: 'refused',
    })
    expect(done.steps).toEqual([{ tool: 'get_emissions', state: 'refused' }])
  })

  it('ends with the reason and the figures no source holds', () => {
    const answer = play({
      type: 'end',
      status: 'failed',
      error: 'too_long',
      unverified: ['12.5'],
    })
    expect(answer).toMatchObject({ status: 'failed', error: 'too_long', unverified: ['12.5'] })
  })
})

describe('readEvents', () => {
  it('reads events split anywhere, inside a letter too, and skips the keep-alive lines', async () => {
    const all = bytes(
      ': \n\ndata: {"type":"text","text":"Größe"}\n\ndata: {"type":"text","text":" 日本"}\n\n',
    )
    const pieces = Array.from(all, (_, at) => all.slice(at, at + 1))
    expect(await read(...pieces)).toEqual([
      { type: 'text', text: 'Größe' },
      { type: 'text', text: ' 日本' },
    ])
  })

  it('leaves out an event that was cut off', async () => {
    expect(await read(bytes('data: {"type":"text","text":"a"}\n\ndata: {"type":"te'))).toEqual([
      { type: 'text', text: 'a' },
    ])
  })
})
