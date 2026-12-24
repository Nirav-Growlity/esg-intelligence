import { Link } from '@tanstack/react-router'
import { ArrowDown, ArrowLeft, ArrowUp, Inbox } from 'lucide-react'
import { useEffect, useEffectEvent, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { useApprovalsChange } from '@/api/generated/approvals/approvals'
import { EmptyState } from '@/components/admin/empty-state'
import { SimpleSelect } from '@/components/simple-select'
import { Button, buttonVariants } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useIsWide } from '@/hooks/use-wide'
import { usePendingCounts } from '@/lib/approvals/counts'
import {
  APPROVAL_VIEWS,
  APPROVAL_TYPES,
  type ApprovalItem,
  type ApprovalsSearch,
  mergeRequests,
  neighbourOf,
  viewOf,
} from '@/lib/approvals/requests'
import { errorMessage } from '@/lib/errors'

import { CountBadge } from './count-badge'
import { RequestList } from './request-list'
import { RequestPane } from './request-pane'
import { useApprovalItems } from './use-approval-items'

// Where a letter is typed, picks an option, or belongs to a dialog that is open.
const TAKES_LETTERS =
  'input, textarea, select, [contenteditable], [role=combobox], [role=listbox], [role=menu], [role=dialog], [role=alertdialog]'
const takesLetters = (target: EventTarget | null) =>
  target instanceof Element && target.closest(TAKES_LETTERS) !== null

/** The Super Admin's approvals: every request on the left, the open one on the right, and the
 * next one after each decision (ADR 0039). Without room for both, the list and the request take
 * turns. */
export function ApprovalsDesk({
  search,
  onSearch,
}: {
  search: ApprovalsSearch
  onSearch: (next: ApprovalsSearch, options?: { replace?: boolean }) => void
}) {
  const t = useTranslations('approvals')
  const ta = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  const wide = useIsWide()
  const view = search.view ?? 'waiting'
  const { items, loading, error, retry } = useApprovalItems(view, search.type)
  const counts = usePendingCounts(true).data
  const failed = !!error && !items.length

  const listed = items.find(({ id }) => id === search.id)
  // A link may name a request decided since it was sent; the lists hold only the latest ones.
  const linked = useLinkedChange(!loading && !listed ? search.id : undefined)
  // One just decided stays in the list until that is read again.
  const [decidedId, setDecidedId] = useState<string>()
  const first =
    wide && !search.id && !loading ? items.find(({ id }) => id !== decidedId) : undefined
  const open = listed ?? linked.item ?? first
  // The first one opens by itself, and the address then holds it: a newer request that arrives
  // must not take its place under a note, or under Approve.
  useEffect(() => {
    if (first) onSearch({ ...search, id: first.id }, { replace: true })
  }, [first?.id]) // eslint-disable-line react-hooks/exhaustive-deps -- once per opening

  // A link opens its request under the view it belongs to now.
  const [arrivedAt] = useState(search.id)
  const settled = linked.item && viewOf(linked.item)
  const misfiled = search.id === arrivedAt && !search.view && settled === 'history'
  useEffect(() => {
    if (misfiled) onSearch({ view: 'history', id: search.id }, { replace: true })
  }, [misfiled]) // eslint-disable-line react-hooks/exhaustive-deps -- once, on arriving

  // Where to take the reader when the open request changes without their picking it.
  const [taken, setTaken] = useState<string | null>(null)
  const go = (item: ApprovalItem) => {
    onSearch({ ...search, id: item.id }, { replace: true })
  }
  const at = open ? items.findIndex(({ id }) => id === open.id) : -1
  const previous = at > 0 ? items[at - 1] : null
  const next = at >= 0 ? (items[at + 1] ?? null) : null

  // A decision may be saved after its reader went to another request, or left the page.
  const now = useRef<{ search: ApprovalsSearch; items: ApprovalItem[]; openId?: string }>(null)
  useEffect(() => {
    now.current = { search, items, openId: open?.id }
    return () => {
      now.current = null
    }
  })
  const decided = (id: string) => {
    setDecidedId(id)
    if (now.current?.openId !== id) return
    const following = neighbourOf(now.current.items, id)
    setTaken(following?.id ?? 'none')
    onSearch({ ...now.current.search, id: following?.id }, { replace: true })
  }

  const onKeyDown = useEffectEvent((event: KeyboardEvent) => {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return
    if (takesLetters(event.target)) return
    const key = event.key.toLowerCase()
    const to = key === 'j' ? next : key === 'k' ? previous : null
    if (!to) return
    event.preventDefault()
    setTaken(to.id)
    go(to)
  })
  useEffect(() => {
    const listen = (event: KeyboardEvent) => {
      onKeyDown(event)
    }
    document.addEventListener('keydown', listen)
    return () => {
      document.removeEventListener('keydown', listen)
    }
  }, [])

  const empty = view === 'waiting' ? t('desk.noneWaiting') : t('desk.none')
  const listPane = (
    <div className="flex min-h-0 min-w-0 flex-col lg:border-r lg:bg-muted/20">
      <div className="grid gap-3 border-b p-4">
        <h1 className="text-xl font-medium tracking-[-0.01em]">{t('nav.approvals')}</h1>
        <ToggleGroup
          aria-label={t('desk.views')}
          value={[view]}
          onValueChange={([picked]) => {
            const chosen = APPROVAL_VIEWS.find((v) => v === picked)
            if (chosen)
              onSearch({ type: search.type, view: chosen === 'waiting' ? undefined : chosen })
          }}
          spacing={0}
          className="w-full"
        >
          {APPROVAL_VIEWS.map((v) => (
            <ToggleGroupItem key={v} value={v} className="flex-auto gap-1.5 px-2">
              {t(`desk.view.${v}`)}
              {v === 'waiting' && counts && <CountBadge count={counts.changes + counts.access} />}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
        {view !== 'active' && (
          <SimpleSelect
            aria-label={t('desk.type')}
            value={search.type ?? ''}
            onChange={(type) =>
              onSearch({ view: search.view, type: APPROVAL_TYPES.find((v) => v === type) })
            }
            options={[
              { value: '', label: t('desk.allTypes') },
              { value: 'changes', label: t('changes.tab') },
              { value: 'access', label: t('access.tab') },
            ]}
          />
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
        {loading ? (
          <div aria-hidden className="grid gap-4 p-4">
            {Array.from({ length: 6 }, (_, i) => (
              <div key={i} className="grid gap-2">
                <Skeleton className="h-4 w-4/5" />
                <Skeleton className="h-3 w-1/2" />
              </div>
            ))}
          </div>
        ) : failed ? (
          <div className="grid justify-items-start gap-3 p-4">
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(error, tc('loadFailed'))}
            </p>
            <Button variant="outline" size="sm" onClick={retry}>
              {ta('tryAgain')}
            </Button>
          </div>
        ) : items.length ? (
          <RequestList items={items} openId={open?.id} replace={wide} />
        ) : (
          !wide && <EmptyState icon={Inbox} title={empty} />
        )}
      </div>
    </div>
  )

  const requestPane = (
    <div className="flex min-h-0 min-w-0 flex-col max-lg:flex-1">
      {open ? (
        <>
          <div className="flex min-h-12 items-center gap-1 px-4 pt-2 text-sm text-muted-foreground tabular-nums md:px-6">
            {!wide && (
              <Link
                to="/admin/approvals"
                search={{ ...search, id: undefined }}
                className={buttonVariants({ variant: 'ghost', size: 'sm', className: '-ml-2.5' })}
              >
                <ArrowLeft data-icon="inline-start" />
                {t('nav.approvals')}
              </Link>
            )}
            <span className="mr-auto max-lg:mr-2 max-lg:ml-auto">
              {at >= 0 && t('desk.position', { at: at + 1, total: items.length })}
            </span>
            <StepButton label={tc('previous')} shortcut="K" to={previous} onGo={go}>
              <ArrowUp />
            </StepButton>
            <StepButton label={tc('next')} shortcut="J" to={next} onGo={go}>
              <ArrowDown />
            </StepButton>
          </div>
          <RequestPane
            key={open.id}
            item={open}
            focused={taken === open.id}
            onDecided={() => decided(open.id)}
          />
        </>
      ) : loading || linked.loading ? (
        <div aria-hidden className="grid content-start gap-5 p-6">
          <Skeleton className="h-6 w-80 max-w-full" />
          <Skeleton className="h-16 w-full rounded-xl" />
          <Skeleton className="h-40 w-full rounded-xl" />
        </div>
      ) : (
        !failed && (
          <div className="grid flex-1 place-content-center">
            <EmptyState icon={Inbox} title={search.id ? t('desk.gone') : empty} />
          </div>
        )
      )}
    </div>
  )

  return (
    // The two panes fill the page and scroll on their own: the header is 3.25rem, and the inset
    // frame keeps half a rem above and below it.
    <div className="-mx-4 -my-6 grid min-h-0 flex-1 md:-mx-6 lg:-mx-8 lg:h-[calc(100svh-4.25rem)] lg:grid-cols-[22rem_minmax(0,1fr)] lg:overflow-hidden lg:rounded-b-xl">
      {wide ? (
        <>
          {listPane}
          {requestPane}
        </>
      ) : search.id ? (
        requestPane
      ) : (
        listPane
      )}
    </div>
  )
}

function StepButton({
  label,
  shortcut,
  to,
  onGo,
  children,
}: {
  label: string
  shortcut: string
  to: ApprovalItem | null
  onGo: (item: ApprovalItem) => void
  children: React.ReactNode
}) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            variant="ghost"
            size="icon"
            aria-label={label}
            aria-keyshortcuts={shortcut}
            aria-disabled={!to}
            className="aria-disabled:opacity-50"
            onClick={() => to && onGo(to)}
          />
        }
      >
        {children}
      </TooltipTrigger>
      <TooltipContent>
        {label} ({shortcut})
      </TooltipContent>
    </Tooltip>
  )
}

function useLinkedChange(id: string | undefined): { item?: ApprovalItem; loading: boolean } {
  const change = useApprovalsChange(id ?? '', { query: { enabled: !!id, retry: false } })
  if (!id) return { loading: false }
  return { item: change.data && mergeRequests([change.data], [])[0], loading: change.isLoading }
}
