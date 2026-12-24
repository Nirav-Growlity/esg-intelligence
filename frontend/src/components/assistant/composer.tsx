import { ArrowUp, Paperclip, Square } from 'lucide-react'
import { type KeyboardEvent, useEffect, useId, useRef } from 'react'
import { useTranslations } from 'use-intl'

import { SwapIcon } from '@/components/swap-icon'
import { Button } from '@/components/ui/button'
import { openAddData } from '@/lib/assistant/add-data'
import { ask, cancelEdit, stop, useChat } from '@/lib/assistant/chat'
import { usePlace } from '@/lib/assistant/use-place'
import { errorMessage } from '@/lib/errors'
import { useSession } from '@/lib/session'

// The server's own limit (backend/assistant/operations.py).
const MAX_CHARACTERS = 4_000

// Only ahead of time: opening the window loads it again and says when that fails.
const loadWindow = () => void import('./add-data/window').catch(() => undefined)

export function Composer() {
  const t = useTranslations('assistant.composer')
  const ta = useTranslations('assistant.addData')
  const documents = useSession().org?.documentsEnabled
  const { draft, editing, busy, loading, refusal, messages, conversationId, open } = useChat()
  const place = usePlace()
  const errorId = useId()
  const input = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (open || editing) input.current?.focus({ preventScroll: true })
  }, [open, editing])
  useEffect(() => {
    // A first question gives its conversation a name while the person may be typing elsewhere.
    const { open: shown, busy: naming } = useChat.getState()
    if (shown && !naming) input.current?.focus({ preventScroll: true })
  }, [conversationId])

  const count = draft.trim().length
  // A conversation that could not be opened says so in the thread.
  const refused = refusal && (messages.length > 0 || !conversationId)
  const error =
    count > MAX_CHARACTERS
      ? t('tooLong', { max: MAX_CHARACTERS, count })
      : refused
        ? errorMessage(refusal, t('failed'))
        : null

  const send = () => {
    if (busy || loading) return
    if (count === 0 || count > MAX_CHARACTERS) input.current?.focus()
    else void ask(draft, place(), editing)
  }
  const onKeyDown = (event: KeyboardEvent) => {
    // Enter also ends a word being composed (Japanese, Chinese, Hindi). Safari says so only
    // through the key's old code.
    // eslint-disable-next-line @typescript-eslint/no-deprecated
    const composing = event.nativeEvent.isComposing || event.keyCode === 229
    if (event.key !== 'Enter' || event.shiftKey || composing) return
    event.preventDefault()
    send()
  }

  return (
    <div className="grid gap-2 border-t p-3">
      {editing && (
        <div className="flex items-center justify-between gap-2 pl-1 text-muted-foreground">
          {t('editing')}
          <Button variant="ghost" size="sm" onClick={cancelEdit}>
            {t('cancel')}
          </Button>
        </div>
      )}
      <div className="flex items-end gap-1 rounded-xl bg-field p-1 shadow-well transition-shadow has-[textarea:focus-visible]:ring-3 has-[textarea:focus-visible]:ring-ring/50">
        {documents && (
          <Button
            variant="ghost"
            size="icon"
            aria-label={ta('open')}
            onClick={() => openAddData()}
            onPointerEnter={loadWindow}
            onFocus={loadWindow}
            className="text-muted-foreground pointer-coarse:size-11"
          >
            <Paperclip aria-hidden />
          </Button>
        )}
        <textarea
          ref={input}
          rows={1}
          value={draft}
          aria-label={t('label')}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          placeholder={t('placeholder')}
          onChange={(event) =>
            useChat.setState({ draft: event.target.value, ...(refused ? { refusal: null } : {}) })
          }
          onKeyDown={onKeyDown}
          className="field-sizing-content max-h-32 min-h-8 min-w-0 flex-1 resize-none bg-transparent px-2 py-1.5 text-base outline-none placeholder:text-muted-foreground md:text-sm pointer-coarse:min-h-11 pointer-coarse:py-2.5"
        />
        <Button
          size="icon"
          aria-label={busy ? t('stop') : t('send')}
          disabled={loading}
          onClick={busy ? stop : send}
          className="pointer-coarse:size-11"
        >
          <SwapIcon
            showOn={busy}
            on={<Square className="size-3.5 fill-current" aria-hidden />}
            off={<ArrowUp aria-hidden />}
          />
        </Button>
      </div>
      {error && (
        <p id={errorId} role="alert" className="px-1 text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
