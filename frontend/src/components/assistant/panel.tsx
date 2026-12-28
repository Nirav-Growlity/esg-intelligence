import { ArrowLeft, History as HistoryIcon, SquarePen, X } from 'lucide-react'
import { type DragEvent, useEffect, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { openAddData } from '@/lib/assistant/add-data'
import { startNew, useChat } from '@/lib/assistant/chat'
import { useSession } from '@/lib/session'

import { Composer } from './composer'
import { History } from './history'
import { Thread } from './thread'

const ICON = 'text-muted-foreground pointer-coarse:size-11'

/** What the panel holds: one conversation, or the list of them. */
export default function Panel({ onClose }: { onClose: () => void }) {
  const t = useTranslations('assistant')
  const { listing, messages, busy } = useChat()
  const { over, drop } = useFileDrop(useSession().org?.documentsEnabled ?? false)
  const list = (shown: boolean) => useChat.setState({ listing: shown })
  return (
    <div {...drop} className="relative flex min-h-0 flex-1 flex-col">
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
      {over && (
        <div className="pointer-events-none absolute inset-0 z-10 grid animate-reveal place-items-center rounded-xl border-2 border-dashed border-primary bg-background/90 p-4 text-center text-base font-medium">
          {t('addData.dropHere')}
        </div>
      )}
    </div>
  )
}

const holdsFiles = (event: DragEvent) => event.dataTransfer.types.includes('Files')

/** Opens the window with the files dropped on the element that takes `drop`; `over` while they
 * are held above it. */
function useFileDrop(enabled: boolean) {
  const [over, setOver] = useState(false)
  const entered = useRef<EventTarget | null>(null)
  if (!enabled) return { over: false, drop: {} }
  const drop = {
    onDragEnter: (event: DragEvent) => {
      if (!holdsFiles(event)) return
      event.preventDefault()
      entered.current = event.target
      setOver(true)
    },
    onDragOver: (event: DragEvent) => {
      if (holdsFiles(event)) event.preventDefault()
    },
    // The next element is entered before the last one is left, so leaving the one entered last
    // is leaving the panel. Safari names the next one (`relatedTarget`) only since 26.5.
    onDragLeave: (event: DragEvent) => {
      if (event.target === entered.current) setOver(false)
    },
    onDrop: (event: DragEvent) => {
      if (!holdsFiles(event)) return
      event.preventDefault()
      setOver(false)
      openAddData([...event.dataTransfer.files])
    },
  }
  return { over, drop }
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
