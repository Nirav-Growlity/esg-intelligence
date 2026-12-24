import { ArrowLeft, History as HistoryIcon, SquarePen, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { startNew, useChat } from '@/lib/assistant/chat'

import { Composer } from './composer'
import { History } from './history'
import { Thread } from './thread'

const ICON = 'text-muted-foreground pointer-coarse:size-11'

/** What the panel holds: one conversation, or the list of them. */
export default function Panel({ onClose }: { onClose: () => void }) {
  const t = useTranslations('assistant')
  const { listing, messages, busy } = useChat()
  const list = (shown: boolean) => useChat.setState({ listing: shown })
  return (
    <>
      <header className="flex h-13 shrink-0 items-center gap-1 border-b pr-2 pl-4">
        <h2 className="mr-auto truncate font-medium">{listing ? t('history.title') : t('name')}</h2>
        <Button
          variant="ghost"
          size="icon"
          aria-label={listing ? t('history.back') : t('history.title')}
          onClick={() => list(!listing)}
          className={ICON}
        >
          {listing ? <ArrowLeft aria-hidden /> : <HistoryIcon aria-hidden />}
        </Button>
        {(listing || messages.length > 0) && (
          <Button
            variant="ghost"
            size="icon"
            aria-label={t('new')}
            onClick={startNew}
            className={ICON}
          >
            <SquarePen aria-hidden />
          </Button>
        )}
        <Button
          variant="ghost"
          size="icon"
          aria-label={t('close')}
          onClick={onClose}
          className={ICON}
        >
          <X aria-hidden />
        </Button>
      </header>
      {listing ? (
        <History />
      ) : (
        <>
          <Thread />
          <Composer />
        </>
      )}
      <Announcer busy={busy} />
    </>
  )
}

/** Tells a screen reader when an answer is ready; reading out every word as it comes would
 * talk over itself. */
function Announcer({ busy }: { busy: boolean }) {
  const t = useTranslations('assistant.answer')
  const was = useRef(busy)
  const [said, setSaid] = useState('')
  useEffect(() => {
    if (busy !== was.current) setSaid(busy ? t('waiting') : t('ready'))
    was.current = busy
  }, [busy, t])
  return (
    <p role="status" className="sr-only">
      {said}
    </p>
  )
}
