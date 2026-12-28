/** An answer as it arrives: the server's events (backend/assistant/answering.py) and what each
 * one does to the answer on screen. */
import type { MessageRow } from '@/api/generated/model'

export type Part = MessageRow['parts'][number]
export type StepState = 'running' | 'done' | 'refused'

export interface RunningAnswer {
  parts: Part[]
  steps: { tool: string; state: StepState }[]
  status: MessageRow['status']
  error: string
  unverified: string[]
}

export type AnswerEvent =
  | { type: 'text'; text: string }
  | { type: 'part'; part: Part }
  | { type: 'step'; index: number; tool: string; state: StepState }
  /** A reply broke off: keep the first `parts`, the last one's text cut to `length`. */
  | { type: 'rewind'; parts: number; length: number }
  | { type: 'end'; status: MessageRow['status']; error: string; unverified: string[] }

export function applyEvent<T extends RunningAnswer>(answer: T, event: AnswerEvent): T {
  switch (event.type) {
    case 'text': {
      const last = answer.parts.at(-1)
      return last?.type === 'text'
        ? {
            ...answer,
            parts: [...answer.parts.slice(0, -1), { ...last, text: last.text + event.text }],
          }
        : { ...answer, parts: [...answer.parts, { type: 'text', text: event.text }] }
    }
    case 'part':
      return { ...answer, parts: [...answer.parts, event.part] }
    case 'step': {
      const steps = [...answer.steps]
      steps[event.index] = { tool: event.tool, state: event.state }
      return { ...answer, steps }
    }
    case 'rewind': {
      const parts = answer.parts.slice(0, event.parts)
      const last = parts.at(-1)
      if (last?.type === 'text') {
        // The server counts code points, a string's own length counts UTF-16 units.
        const text = Array.from(last.text).slice(0, event.length).join('')
        parts[parts.length - 1] = { ...last, text }
      }
      return { ...answer, parts }
    }
    case 'end':
      return {
        ...answer,
        status: event.status,
        error: event.error,
        unverified: event.unverified,
      }
  }
}

/** The events of a stream; an event cut off at its end is left out. */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<AnswerEvent> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let held = ''
  try {
    for (;;) {
      const { done, value } = await reader.read()
      if (done) return
      held += decoder.decode(value, { stream: true })
      const events = held.split('\n\n')
      held = events.pop() ?? ''
      for (const event of events) {
        if (event.startsWith('data: ')) yield JSON.parse(event.slice(6)) as AnswerEvent
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined)
  }
}
