import { Check, Copy, Pencil, RotateCcw, TriangleAlert } from 'lucide-react'
import { memo, useEffect, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { SwapIcon } from '@/components/swap-icon'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { type ChatMessage, edit, textOf } from '@/lib/assistant/chat'

import { AnswerLink } from './answer-link'
import { AnswerText } from './answer-text'
import { ResultCard } from './result-card'

export const Question = memo(function Question({
  message,
  editable,
}: {
  message: ChatMessage
  /** The last question, once its answer has ended. */
  editable: boolean
}) {
  const t = useTranslations('assistant')
  return (
    <div className="group/question flex items-center justify-end gap-1">
      {editable && (
        <Button
          variant="ghost"
          size="icon"
          aria-label={t('answer.edit')}
          onClick={edit}
          className="text-muted-foreground opacity-0 transition-opacity group-hover/question:opacity-100 focus-visible:opacity-100 pointer-coarse:size-11 pointer-coarse:opacity-100"
        >
          <Pencil aria-hidden />
        </Button>
      )}
      <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-secondary px-3 py-2 wrap-anywhere whitespace-pre-wrap">
        <span className="sr-only">{t('thread.you')}: </span>
        {textOf(message)}
      </div>
    </div>
  )
})

export const Answer = memo(function Answer({
  message,
  onRetry,
}: {
  message: ChatMessage
  /** Only the last answer can be asked for again. */
  onRetry?: () => void
}) {
  const t = useTranslations('assistant')
  const { parts, status, unverified } = message
  const writing = status === 'waiting' || status === 'running'
  return (
    <div className="grid min-w-0 gap-3">
      <span className="sr-only">{t('name')}: </span>
      {parts.map((part, n) =>
        part.type === 'text' ? (
          <AnswerText key={n} text={part.text} writing={writing && n === parts.length - 1} />
        ) : part.type === 'result' ? (
          <ResultCard key={n} part={part} />
        ) : part.type === 'link' ? (
          <AnswerLink key={n} link={part} />
        ) : null,
      )}
      {writing && <Working message={message} />}
      {!writing && unverified.length > 0 && <Unverified figures={unverified} />}
      {!writing && <Ending message={message} onRetry={onRetry} />}
    </div>
  )
})

/** What the assistant is doing until its words arrive. */
function Working({ message }: { message: ChatMessage }) {
  const t = useTranslations('assistant.answer')
  const step = message.steps.findLast(({ state }) => state === 'running')
  // The words themselves show that it is working.
  if (!step && message.parts.at(-1)?.type === 'text') return null
  const key = step && t.has(`steps.${step.tool}`) ? step.tool : 'other'
  return (
    <p className="flex items-center gap-2 text-muted-foreground">
      <Spinner aria-hidden />
      {step ? t(`steps.${key}`) : t('waiting')}
    </p>
  )
}

function Unverified({ figures }: { figures: string[] }) {
  const t = useTranslations('assistant.answer')
  return (
    <p className="flex max-w-[65ch] items-start gap-2 text-warning">
      <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
      {t('unverified', { figures: figures.join('; '), count: figures.length })}
    </p>
  )
}

function Ending({ message, onRetry }: { message: ChatMessage; onRetry?: () => void }) {
  const t = useTranslations('assistant.answer')
  const { status, error } = message
  const text = textOf(message).trim()
  const failed = status === 'failed'
  return (
    <div className="grid gap-1">
      {failed && (
        <p className="max-w-[65ch] text-destructive">
          {t(`errors.${t.has(`errors.${error}`) ? error : 'failed'}`)}
        </p>
      )}
      {status === 'stopped' && <p className="text-muted-foreground">{t('stopped')}</p>}
      <div className="-ml-2 flex items-center gap-0.5 text-muted-foreground">
        {text && <CopyButton text={text} />}
        {onRetry &&
          (failed || status === 'stopped' ? (
            <Button variant="ghost" onClick={onRetry} className="px-2 pointer-coarse:min-h-11">
              <RotateCcw data-icon="inline-start" aria-hidden />
              {t('retry')}
            </Button>
          ) : (
            <Button
              variant="ghost"
              size="icon"
              aria-label={t('retry')}
              onClick={onRetry}
              className="pointer-coarse:size-11"
            >
              <RotateCcw aria-hidden />
            </Button>
          ))}
      </div>
    </div>
  )
}

const COPIED_MS = 1_500

function CopyButton({ text }: { text: string }) {
  const t = useTranslations('assistant.answer')
  const [copied, setCopied] = useState(false)
  useEffect(() => {
    if (!copied) return
    const timer = setTimeout(() => setCopied(false), COPIED_MS)
    return () => clearTimeout(timer)
  }, [copied])
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
    } catch {
      toast.error(t('copyFailed'))
    }
  }
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={copied ? t('copied') : t('copy')}
      onClick={() => void copy()}
      className="pointer-coarse:size-11"
    >
      <SwapIcon showOn={copied} on={<Check aria-hidden />} off={<Copy aria-hidden />} />
    </Button>
  )
}
