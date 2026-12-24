import { ArrowDown, FileUp } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { openAddData } from '@/lib/assistant/add-data'
import { ask, openConversation, retry, useChat } from '@/lib/assistant/chat'
import { usePlace } from '@/lib/assistant/use-place'
import { errorMessage } from '@/lib/errors'
import { useSession } from '@/lib/session'

import { Answer, Question } from './message'

const START = ['total', 'sites', 'gaps', 'terms'] as const
// Closer to the end than this, the person is reading the newest words.
const NEAR_PX = 32

export function Thread() {
  const t = useTranslations('assistant')
  const { messages, loading, busy, refusal, conversationId } = useChat()
  const place = usePlace()
  const documents = useSession().org?.documentsEnabled
  const box = useRef<HTMLDivElement>(null)
  const content = useRef<HTMLDivElement>(null)
  const follow = useRef(true)
  const [away, setAway] = useState(false)

  const toEnd = () => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight
  }

  // New words keep the end in sight, unless the person scrolled up to read.
  useEffect(() => {
    if (!content.current) return
    const observer = new ResizeObserver(() => follow.current && toEnd())
    observer.observe(content.current)
    return () => observer.disconnect()
  }, [])
  // A question of one's own always comes into sight.
  useEffect(() => {
    follow.current = true
    toEnd()
  }, [messages.length, conversationId])

  const last = messages.length - 1
  const lastQuestion = messages.findLastIndex((message) => message.role === 'user')
  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      <div
        ref={box}
        role="region"
        aria-label={t('thread.label')}
        tabIndex={0}
        onScroll={({ currentTarget: at }) => {
          follow.current = at.scrollHeight - at.scrollTop - at.clientHeight < NEAR_PX
          setAway(!follow.current)
        }}
        className="flex-1 overflow-y-auto overscroll-contain outline-none focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset"
      >
        <div ref={content} className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-5 p-4">
          {loading ? (
            <Loading />
          ) : messages.length > 0 ? (
            messages.map((message, n) =>
              message.role === 'user' ? (
                <Question
                  key={message.id}
                  message={message}
                  editable={!busy && n === lastQuestion}
                />
              ) : (
                <Answer
                  key={message.id}
                  message={message}
                  onRetry={!busy && n === last ? () => void retry(place()) : undefined}
                />
              ),
            )
          ) : conversationId && refusal ? (
            <div className="grid justify-items-center gap-3 py-10 text-center">
              <p>{errorMessage(refusal, t('thread.failed'))}</p>
              <Button variant="outline" onClick={() => void openConversation(conversationId)}>
                {t('thread.retry')}
              </Button>
            </div>
          ) : (
            <div className="grid gap-3 pt-6">
              <h3 className="text-base font-medium">{t('start.title')}</h3>
              <ul className="grid justify-items-start gap-2">
                {documents && (
                  <li>
                    <Button
                      variant="outline"
                      className="text-left pointer-coarse:min-h-11"
                      onClick={() => openAddData()}
                    >
                      <FileUp data-icon="inline-start" aria-hidden />
                      {t('addData.open')}
                    </Button>
                  </li>
                )}
                {START.map((key) => (
                  <li key={key}>
                    <Button
                      variant="outline"
                      className="text-left pointer-coarse:min-h-11"
                      onClick={() => void ask(t(`start.${key}`), place())}
                    >
                      {t(`start.${key}`)}
                    </Button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
      {away && (
        <Button
          variant="outline"
          size="icon"
          aria-label={t('thread.latest')}
          onClick={() => {
            follow.current = true
            toEnd()
          }}
          className="absolute bottom-3 left-1/2 -translate-x-1/2 animate-reveal rounded-full"
        >
          <ArrowDown aria-hidden />
        </Button>
      )}
    </div>
  )
}

function Loading() {
  return (
    <div aria-hidden className="grid gap-5">
      <Skeleton className="h-9 w-3/5 justify-self-end rounded-2xl" />
      <div className="grid gap-2">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-4/5" />
      </div>
      <Skeleton className="h-40 w-full rounded-xl" />
    </div>
  )
}
