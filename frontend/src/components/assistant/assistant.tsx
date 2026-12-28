import { useQueryClient } from '@tanstack/react-query'
import { CatchBoundary, lazyRouteComponent } from '@tanstack/react-router'
import { Bot } from 'lucide-react'
import { type ReactNode, useEffect, useState, useSyncExternalStore } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetTitle } from '@/components/ui/sheet'
import { useSidebar } from '@/components/ui/sidebar'
import { Spinner } from '@/components/ui/spinner'
import { useIsMobile } from '@/hooks/use-mobile'
import { resetAddData, useAddData } from '@/lib/assistant/add-data'
import { resetChat, startNew, useChat } from '@/lib/assistant/chat'
import { sessionQuery, useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

// With its Markdown reader, so it loads when the panel is first opened. As with a page, a file
// that a newer version replaced reloads the app.
const Panel = lazyRouteComponent(() => import('./panel'))
const loadPanel = () => void Panel.preload?.()
const AddDataWindow = lazyRouteComponent(() => import('./add-data/window'))

const PANEL = 'assistant'
const LAUNCHER = 'assistant-launcher'

const setOpen = (open: boolean) => useChat.setState({ open })

function close() {
  setOpen(false)
  document.getElementById(LAUNCHER)?.focus()
}

export function AssistantLauncher() {
  const t = useTranslations('assistant')
  const { open, busy } = useChat()
  return (
    <Button
      id={LAUNCHER}
      variant="outline"
      aria-label={t('name')}
      aria-expanded={open}
      aria-controls={PANEL}
      onClick={() => setOpen(!open)}
      onPointerEnter={loadPanel}
      onFocus={loadPanel}
      className="px-2.5 aria-expanded:bg-accent aria-expanded:bg-none aria-expanded:text-accent-foreground"
    >
      {busy && !open ? <Spinner aria-hidden /> : <Bot aria-hidden />}
      <span className="hidden sm:inline">{t('name')}</span>
    </Button>
  )
}

// The panel stands beside the page only where the page keeps the width its own layout needs;
// elsewhere it lies over the page's edge. The folded sidebar leaves 200px more.
const ROOM = { expanded: '(min-width: 1536px)', collapsed: '(min-width: 1336px)' }

function useMedia(query: string) {
  return useSyncExternalStore(
    (onChange) => {
      const list = window.matchMedia(query)
      list.addEventListener('change', onChange)
      return () => list.removeEventListener('change', onChange)
    },
    () => window.matchMedia(query).matches,
  )
}

/** The assistant stays while the person moves between the organization's pages, and forgets
 * everything after them. */
export function Assistant() {
  const documents = useSession().org?.documentsEnabled
  useEffect(
    () => () => {
      resetChat()
      resetAddData()
    },
    [],
  )
  return (
    <>
      <Dock />
      {documents && <AddData />}
    </>
  )
}

/** The panel: beside the page, over its edge, or a full sheet on a phone. */
function Dock() {
  const t = useTranslations('assistant')
  const open = useChat((chat) => chat.open)
  const phone = useIsMobile()
  const { state } = useSidebar()
  const beside = useMedia(ROOM[state])
  // Kept after its first opening, so it can slide away and come back as it was.
  const [opened, setOpened] = useState(open)
  if (open && !opened) setOpened(true)
  // The chat asks outside the query client, whose handler sends an ended session to sign-in.
  const queryClient = useQueryClient()
  const ended = useChat(({ refusal }) => refusal instanceof ApiError && refusal.status === 401)
  useEffect(() => {
    if (ended) void queryClient.invalidateQueries({ queryKey: sessionQuery.queryKey })
  }, [ended, queryClient])

  if (phone) {
    return (
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent
          id={PANEL}
          showCloseButton={false}
          className="gap-0 data-[side=right]:w-full data-[side=right]:border-l-0"
        >
          <SheetTitle className="sr-only">{t('name')}</SheetTitle>
          <Contents />
        </SheetContent>
      </Sheet>
    )
  }
  return (
    <aside
      id={PANEL}
      aria-label={t('name')}
      inert={!open}
      className={cn(
        // Clipped, or the panel that waits past the window's edge would widen the page. The
        // padding leaves its shadow room.
        '-ml-1 shrink-0 overflow-x-clip pl-1 transition-[width] ease-drawer',
        open ? 'duration-300' : 'duration-240',
        open && beside ? 'w-107' : 'w-1',
      )}
    >
      <div
        className={cn(
          'flex w-104 flex-col overflow-hidden rounded-xl bg-background text-sm transition-[translate,visibility] ease-drawer',
          open ? 'translate-x-0 duration-300' : 'invisible translate-x-106 duration-240',
          beside
            ? 'sticky top-2 my-2 h-[calc(100svh-1rem)] shadow-sm'
            : // Under the top bar, so its buttons stay in reach.
              'fixed top-16 right-2 bottom-2 z-30 shadow-popup',
        )}
      >
        {opened && <Contents />}
      </div>
    </aside>
  )
}

/** A fault in the panel stays in it: the page beside it may hold a half-filled form. */
function Contents() {
  return (
    <CatchBoundary getResetKey={() => PANEL} errorComponent={Fault}>
      <Loaded part={Panel}>
        <Panel onClose={close} />
      </Loaded>
    </CatchBoundary>
  )
}

/** The window that adds bills and spreadsheets. A fault closes it, and the next opening starts
 * afresh. */
function AddData() {
  const t = useTranslations('assistant')
  const open = useAddData((adding) => adding.open)
  const phone = useIsMobile()
  const [faults, setFaults] = useState(0)
  // Two sheets over each other would fight for the focus.
  useEffect(() => {
    if (open && phone) setOpen(false)
  }, [open, phone])
  const onCatch = () => {
    resetAddData()
    setFaults(faults + 1)
    toast.error(t('answer.errors.failed'))
  }
  return (
    <CatchBoundary getResetKey={() => faults} errorComponent={() => null} onCatch={onCatch}>
      <KeptWindow open={open} />
    </CatchBoundary>
  )
}

/** Inside the boundary, so that a fault also forgets that the window was ever opened. */
function KeptWindow({ open }: { open: boolean }) {
  const [opened, setOpened] = useState(open)
  if (open && !opened) setOpened(true)
  return (
    opened && (
      <Loaded part={AddDataWindow}>
        <AddDataWindow />
      </Loaded>
    )
  )
}

interface LoadedProps {
  part: { preload?: () => Promise<unknown> | undefined }
  children: ReactNode
}

function Loaded({ part, children }: LoadedProps) {
  // `preload` is gone once the code is here.
  const [ready, setReady] = useState(!part.preload)
  useEffect(() => {
    if (!ready) void Promise.resolve(part.preload?.()).then(() => setReady(true))
  }, [ready, part])
  return ready && children
}

function Fault({ reset }: { reset: () => void }) {
  const t = useTranslations('assistant')
  const again = () => {
    startNew()
    reset()
  }
  return (
    <div className="m-auto grid justify-items-center gap-3 p-4">
      <p role="alert" className="text-destructive">
        {t('answer.errors.failed')}
      </p>
      <div className="flex gap-2">
        <Button variant="outline" onClick={close}>
          {t('close')}
        </Button>
        <Button onClick={again}>{t('new')}</Button>
      </div>
    </div>
  )
}
