/** The conversation on screen. It lives outside the pages, so an answer goes on while the person
 * moves between them or closes the panel. */
import { create } from 'zustand'

import { apiStream } from '@/api/fetcher'
import { assistantAsk, assistantConversation } from '@/api/generated/assistant/assistant'
import type { AskContext, ConversationOut, MessageRow } from '@/api/generated/model'

import { openAddData } from './add-data'
import { applyEvent, type Part, readEvents, type RunningAnswer } from './events'

export interface ChatMessage extends RunningAnswer {
  id: string
  role: MessageRow['role']
}

interface Chat {
  open: boolean
  /** The list of saved conversations stands in the thread's place. */
  listing: boolean
  conversationId: string | null
  messages: ChatMessage[]
  /** A saved conversation is on its way. */
  loading: boolean
  /** An answer is being written here. */
  busy: boolean
  draft: string
  /** The last question the draft takes the place of. */
  editing: string | null
  /** Why the last question was not taken, or a conversation could not be opened. */
  refusal: unknown
}

const EMPTY: Chat = {
  open: false,
  listing: false,
  conversationId: null,
  messages: [],
  loading: false,
  busy: false,
  draft: '',
  editing: null,
  refusal: null,
}

export const useChat = create<Chat>()(() => EMPTY)

const { getState: get, setState: set } = useChat

const LOOK_AGAIN_MS = 2_000
const isUnfinished = (message: ChatMessage | undefined) =>
  message?.status === 'waiting' || message?.status === 'running'

/** The answer under way. One that was left behind finds itself replaced and writes nothing more. */
let current: AbortController | null = null
let lookAgain: number | undefined
// Until the server names a question, so that a late reply can't touch another one.
let unnamed = 0

export const textOf = (message: ChatMessage) =>
  message.parts.map((part) => (part.type === 'text' ? part.text : '')).join('\n\n')

const lastQuestion = () => get().messages.findLast((message) => message.role === 'user')

function changeLast(change: (answer: ChatMessage) => ChatMessage) {
  set(({ messages }) => {
    const last = messages.at(-1)
    return last ? { messages: [...messages.slice(0, -1), change(last)] } : {}
  })
}

const message = (
  id: string,
  role: ChatMessage['role'],
  over: Partial<ChatMessage>,
): ChatMessage => ({
  id,
  role,
  parts: [],
  steps: [],
  status: 'done',
  error: '',
  unverified: [],
  ...over,
})

/** Asks, in the place of the last question when `replaces` names it, and follows the answer to
 * its end. */
export async function ask(words: string, context: AskContext, replaces: string | null = null) {
  const text = words.trim()
  const before = get()
  if (!text || before.busy || before.loading) return
  clearTimeout(lookAgain)
  const run = new AbortController()
  current = run
  unnamed += 1
  const [questionId, answerId] = [`question-${unnamed}`, `answer-${unnamed}`]
  const from = before.messages.findIndex((m) => m.id === replaces)
  set({
    messages: [
      // The server stops an older answer when a new question comes.
      ...(from < 0 ? before.messages : before.messages.slice(0, from)).map((m) =>
        isUnfinished(m) ? { ...m, status: 'stopped' as const } : m,
      ),
      message(questionId, 'user', { parts: [{ type: 'text', text }] }),
      message(answerId, 'assistant', { status: 'waiting' }),
    ],
    busy: true,
    draft: '',
    editing: null,
    refusal: null,
  })
  try {
    const { result } = await assistantAsk({
      text,
      conversationId: before.conversationId,
      context,
      replaces,
    })
    if (current !== run) return
    const names = { [questionId]: result.questionId, [answerId]: result.answerId }
    set(({ messages }) => ({
      conversationId: result.conversationId,
      messages: messages.map((m) => ({ ...m, id: names[m.id] ?? m.id })),
    }))
    if (result.answerId && !run.signal.aborted) await follow(result.answerId, run)
  } catch (error) {
    if (current !== run) return
    set({ messages: before.messages, draft: text, editing: replaces, refusal: error })
  }
  if (current !== run) return
  current = null
  set({ busy: false })
}

const offersToAdd = (part: Part) => part.type === 'link' && part.page === 'add-data'

async function follow(answerId: string, run: AbortController) {
  try {
    const body = await apiStream(`/api/v1/assistant/answers/${answerId}/stream`, {
      method: 'POST',
      signal: run.signal,
    })
    for await (const event of readEvents(body)) {
      if (run.signal.aborted) return
      changeLast((answer) => applyEvent({ ...answer, status: 'running' }, event))
      // Someone who closed the panel is busy with the page; the link waits for them.
      if (event.type === 'part' && offersToAdd(event.part) && get().open) openAddData()
    }
  } catch {
    // What arrived stays; how it ended is said below.
  }
  if (run.signal.aborted) return
  changeLast((answer) =>
    isUnfinished(answer) ? { ...answer, status: 'failed', error: 'unavailable' } : answer,
  )
}

/** Closing the stream stops the answer on the server too. A question still on its way is kept
 * there, so the thread stays busy until it has a name. */
export function stop() {
  if (!current || current.signal.aborted) return
  current.abort()
  changeLast((answer) => ({ ...answer, status: 'stopped' }))
}

export function retry(context: AskContext) {
  const question = lastQuestion()
  return question ? ask(textOf(question), context, question.id) : Promise.resolve()
}

export function edit() {
  const question = lastQuestion()
  if (question) set({ draft: textOf(question), editing: question.id, refusal: null })
}

export const cancelEdit = () => set({ draft: '', editing: null })

/** Ends what is under way, so the thread can hold something else. */
function leave() {
  current?.abort()
  current = null
  clearTimeout(lookAgain)
}

export function startNew() {
  leave()
  set({ ...EMPTY, open: get().open })
}

const saved = ({ messages }: ConversationOut): ChatMessage[] =>
  messages.map(({ steps, ...row }) => ({
    ...row,
    steps: steps.map(({ tool, ok }) => ({ tool, state: ok ? 'done' : 'refused' })),
  }))

export async function openConversation(id: string) {
  leave()
  set({ ...EMPTY, open: get().open, conversationId: id, loading: true })
  await load(id)
}

async function load(id: string) {
  const wanted = () => get().conversationId === id && !get().busy
  try {
    const messages = saved(await assistantConversation(id))
    if (!wanted()) return
    set({ messages, loading: false })
    // Another tab is writing it, or it was left a moment ago.
    if (isUnfinished(messages.at(-1))) {
      clearTimeout(lookAgain)
      lookAgain = window.setTimeout(() => void load(id), LOOK_AGAIN_MS)
    }
  } catch (error) {
    if (wanted()) set({ loading: false, refusal: error })
  }
}

/** When the organization's pages are left: the next person on this screen sees none of it. */
export function resetChat() {
  leave()
  set(EMPTY)
}
