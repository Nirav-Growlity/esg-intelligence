import { Link } from '@tanstack/react-router'
import {
  ChartColumn,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  ChevronRight,
  ChevronsUpDown,
  Lock,
  PanelLeftClose,
  PanelLeftOpen,
  Zap,
} from 'lucide-react'
import { type ReactNode, useCallback, useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { EntryLink } from '@/components/ghg/entry-link'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { effectiveState } from '@/lib/access'
import { useProtocolMetadata, useScopeQuestions } from '@/lib/ghg/api'
import { useQuestionList } from '@/lib/ghg/question-list'
import {
  byScope,
  CATEGORIES,
  featureFor,
  SCOPE_TABS,
  type ScopeKey,
  type Step,
} from '@/lib/ghg/questions'
import { pageScope, type Place, summaryLinkSearch } from '@/lib/ghg/place'
import {
  ENERGY_ROUTE,
  SCOPE_SUMMARY_ROUTE,
  SITE_SUMMARY_ROUTE,
  summaryScopeSlug,
} from '@/lib/ghg/summary'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { useFeatures } from '@/lib/session'
import { cn } from '@/lib/utils'

/** What the "more" button covers at the foot of the rows, in pixels. */
const BUTTON_ROOM = 48

const searchOf = ({ month, year }: Place) => ({ month: String(month), year: String(year) })

const ROW =
  'flex min-h-9 w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-sm leading-snug transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50'
const rowClass = (current: boolean) =>
  cn(
    ROW,
    current
      ? 'bg-accent font-medium text-accent-foreground'
      : 'text-muted-foreground hover:bg-muted hover:text-foreground',
  )

/** The question list as a column beside the page, with the way to fold it (ADR 0034). */
export function QuestionList(place: Place) {
  const t = useTranslations('ghg')
  return (
    <div className="overflow-hidden rounded-xl border">
      <div className="flex items-center justify-between border-b py-1.5 pr-1.5 pl-3">
        <h2 className="text-sm font-medium text-muted-foreground">{t('scopeNav.label')}</h2>
        <FoldButton folded={false} />
      </div>
      <ScopeSections {...place} className="max-h-[calc(100dvh-17rem)]" />
    </div>
  )
}

/** The folded list: one button that says where the page is and opens the same list. */
export function JumpBar(place: Place) {
  const t = useTranslations('ghg')
  const ts = useTranslations('summary.nav')
  const { page, siteId, month, year } = place
  const scope = pageScope(page)
  const names = useStepNames(year, scope === '3-ghg')
  const progress = useScopeQuestions({ siteId, month, year, scope: scope ?? '1' }, scope !== null)
    .data?.progress
  const stepName = ({ code, methodology }: Step) =>
    methodology
      ? `${names.listName(code)} - ${names.methodologyName(code, methodology)}`
      : names.listName(code)
  const jumpName =
    page.kind === 'question'
      ? stepName(page.step)
      : ts(page.kind === 'scope' ? 'summary' : page.kind)
  const [open, setOpen] = useState(false)
  return (
    <div className="flex items-center gap-2">
      {/* Below `lg` the list has no room beside the form, so there is nothing to unfold. */}
      <FoldButton folded className="max-lg:hidden" />
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger
          render={<Button variant="outline" className="min-w-0 flex-1 justify-start" />}
        >
          {scope && (
            <span className="text-muted-foreground max-sm:hidden">{t(`scopes.${scope}`)}</span>
          )}
          <span className="min-w-0 flex-1 truncate text-left">{jumpName}</span>
          {scope && progress && progress.total > 0 && (
            <span className="text-xs font-normal text-muted-foreground tabular-nums">
              {t('page.progress', { answered: progress.answered, total: progress.total })}
            </span>
          )}
          <ChevronsUpDown data-icon="inline-end" className="size-3.5 text-muted-foreground" />
        </PopoverTrigger>
        <PopoverContent
          align="start"
          aria-label={t('scopeNav.label')}
          className="flex max-h-(--available-height) w-(--anchor-width) flex-col gap-0 overflow-hidden p-0"
        >
          <ScopeSections {...place} className="min-h-0" onNavigate={() => setOpen(false)} />
        </PopoverContent>
      </Popover>
    </div>
  )
}

function FoldButton({ folded, className }: { folded: boolean; className?: string }) {
  const t = useTranslations('ghg')
  const setFolded = useQuestionList((s) => s.setFolded)
  return (
    <Button
      variant={folded ? 'outline' : 'ghost'}
      size="icon"
      aria-label={t('scopeNav.label')}
      title={t('scopeNav.label')}
      aria-expanded={!folded}
      className={className}
      onClick={() => setFolded(!folded)}
    >
      {folded ? <PanelLeftOpen /> : <PanelLeftClose />}
    </Button>
  )
}

/** The open scope's rows. They scroll by themselves, so the other scopes stay in sight, and a
 * button says how many are further down (ADR 0034). */
function ScrollingRows({ current, children }: { current: string; children: ReactNode }) {
  const t = useTranslations('ghg')
  const boxRef = useRef<HTMLDivElement>(null)
  // `null` while every row fits.
  const [below, setBelow] = useState<number | null>(null)

  const measure = useCallback(() => {
    const box = boxRef.current
    if (!box || box.scrollHeight - box.clientHeight <= 1) {
      setBelow(null)
      return
    }
    const end = box.scrollTop + box.clientHeight - BUTTON_ROOM
    const rows = [...box.querySelectorAll<HTMLElement>('[data-row]')]
    setBelow(rows.filter((row) => row.offsetTop + row.offsetHeight / 2 > end).length)
  }, [])

  useEffect(() => {
    const box = boxRef.current
    if (!box) return
    const observer = new ResizeObserver(measure)
    observer.observe(box)
    // The methodologies arrive later and make the rows taller, not the box.
    if (box.firstElementChild) observer.observe(box.firstElementChild)
    return () => observer.disconnect()
  }, [measure])

  // Previous and Next can open a question that is out of view. The room for the button comes
  // after the first measure, and the last rows need it to clear the button.
  const overflows = below !== null
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const box = boxRef.current
      const row = box?.querySelector<HTMLElement>('[aria-current="page"]')
      if (!box || !row) return
      const hidden =
        row.offsetTop < box.scrollTop ||
        row.offsetTop + row.offsetHeight > box.scrollTop + box.clientHeight - BUTTON_ROOM
      if (hidden) box.scrollTo({ top: row.offsetTop - box.clientHeight / 3, behavior: 'instant' })
    })
    return () => cancelAnimationFrame(frame)
  }, [current, overflows])

  const move = () => {
    const box = boxRef.current
    box?.scrollTo({ top: below ? box.scrollTop + box.clientHeight - 2 * BUTTON_ROOM : 0 })
  }

  return (
    <div className="relative flex min-h-24 flex-col">
      <div
        ref={boxRef}
        onScroll={measure}
        className={cn(
          'relative min-h-0 [scrollbar-width:none] overflow-y-auto scroll-smooth',
          overflows && 'scroll-pb-12 pb-10',
        )}
      >
        {children}
      </div>
      {overflows && (
        <div className="pointer-events-none absolute inset-x-0 bottom-0 flex h-14 items-end justify-center bg-linear-to-t from-background from-40% to-transparent pb-2 in-data-[slot=popover-content]:from-popover">
          <Button
            variant="outline"
            size="sm"
            className="pointer-events-auto min-h-8 rounded-full px-3 tabular-nums"
            onClick={move}
          >
            {below ? t('scopeNav.more', { count: below }) : t('scopeNav.backToTop')}
            <ChevronDown
              className={cn('transition-transform duration-200', !below && 'rotate-180')}
            />
          </Button>
        </div>
      )}
    </div>
  )
}

/** Every scope with its count, one open at a time, then the pages about the whole site. A hidden
 * feature drops its scope or page, a locked one says so; the GHG Protocol shows from 2020 on
 * (SideNav.tsx). */
function ScopeSections({
  className,
  onNavigate,
  ...place
}: Place & { className?: string; onNavigate?: () => void }) {
  const t = useTranslations('ghg')
  const features = useFeatures()
  const [open, setOpen] = useState<ScopeKey | null>(pageScope(place.page))
  const scopes = SCOPE_TABS.filter(
    (tab) =>
      effectiveState(features, tab.feature) !== 'hidden' &&
      (tab.fromYear === undefined || place.year >= tab.fromYear),
  )
  return (
    <nav
      aria-label={t('scopeNav.label')}
      // A window too short for the scopes and a few rows scrolls the whole list.
      className={cn('flex flex-col divide-y overflow-y-auto', className)}
    >
      {scopes.map((tab) => (
        <ScopeSection
          key={tab.scope}
          {...place}
          scope={tab.scope}
          locked={effectiveState(features, tab.feature) === 'locked'}
          open={open === tab.scope}
          onToggle={() => setOpen(open === tab.scope ? null : tab.scope)}
          onNavigate={onNavigate}
        />
      ))}
      <SitePages {...place} onNavigate={onNavigate} />
    </nav>
  )
}

/** Energy Analytics and the Site Summary, under the scopes (ADR 0036). */
function SitePages({ onNavigate, ...place }: Place & { onNavigate?: () => void }) {
  const t = useTranslations('summary.nav')
  const tn = useTranslations('ghg.scopeNav')
  const energy = effectiveState(useFeatures(), 'dashboards.environment.energy')
  const { siteId, page } = place
  const current = (kind: 'energy' | 'site') => (page.kind === kind ? 'page' : undefined)
  const energyRow = (
    <>
      <Zap className="size-4 shrink-0" aria-hidden />
      <span className="min-w-0 flex-1">{t('energy')}</span>
    </>
  )
  return (
    <ul className="grid shrink-0 grid-cols-1 gap-0.5 p-1.5">
      {energy !== 'hidden' && (
        <li>
          {energy === 'locked' ? (
            <button
              type="button"
              className={rowClass(false)}
              onClick={() => toast.info(tn('locked'))}
            >
              {energyRow}
              <Lock className="size-3.5 shrink-0" aria-hidden />
            </button>
          ) : (
            <Link
              to={ENERGY_ROUTE}
              params={{ siteId }}
              search={searchOf(place)}
              aria-current={current('energy')}
              className={rowClass(page.kind === 'energy')}
              onClick={onNavigate}
            >
              {energyRow}
            </Link>
          )}
        </li>
      )}
      <li>
        <Link
          to={SITE_SUMMARY_ROUTE}
          params={{ siteId }}
          search={summaryLinkSearch(place)}
          aria-current={current('site')}
          className={rowClass(page.kind === 'site')}
          onClick={onNavigate}
        >
          <ChartNoAxesCombined className="size-4 shrink-0" aria-hidden />
          <span className="min-w-0 flex-1">{t('site')}</span>
        </Link>
      </li>
    </ul>
  )
}

/** One scope: its questions or categories in order, the open one highlighted and the filled
 * ones ticked, then its summary; the open category lists its form's methodologies
 * (MenuNav.tsx). */
function ScopeSection({
  scope,
  locked: scopeLocked,
  open,
  onToggle,
  onNavigate,
  ...place
}: Place & {
  scope: ScopeKey
  locked: boolean
  open: boolean
  onToggle: () => void
  onNavigate?: () => void
}) {
  const { siteId, page, month, year } = place
  const step = page.kind === 'question' ? page.step : null
  const onSummary = page.kind === 'scope' && page.scope === scope
  const t = useTranslations('ghg')
  const ts = useTranslations('summary.nav')
  const features = useFeatures()
  const protocol = scope === '3-ghg'
  const names = useStepNames(year, protocol && open)
  const metadata = useProtocolMetadata(year, protocol && open)
  const { data } = useScopeQuestions({ siteId, scope, month, year }, !scopeLocked)
  const filled = new Set(data?.questions.filter((q) => q.filled).map((q) => q.code))
  const codes = protocol ? CATEGORIES.map((c) => c.code) : byScope(scope).map((q) => q.code)
  const items = codes.filter((code) => effectiveState(features, featureFor(code)) !== 'hidden')
  const optionsOf = (code: string) =>
    (protocol && metadata.data?.find((c) => c.code === code)?.methodologies) || []
  const sayLocked = () => toast.info(t('scopeNav.locked'))
  const progress = data?.progress
  return (
    <section
      className={cn(
        'flex flex-col',
        open && !scopeLocked && items.length > 0 ? 'min-h-47' : 'shrink-0',
      )}
    >
      <button
        type="button"
        aria-expanded={scopeLocked ? undefined : open}
        onClick={scopeLocked ? sayLocked : onToggle}
        className="flex min-h-10 w-full shrink-0 items-center gap-1.5 px-2.5 text-left text-sm font-medium transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset"
      >
        {scopeLocked ? (
          <Lock className="size-4 text-muted-foreground" aria-hidden />
        ) : (
          <ChevronRight
            aria-hidden
            className={cn(
              'size-4 text-muted-foreground transition-transform duration-200',
              open && 'rotate-90',
            )}
          />
        )}
        <span className="min-w-0 flex-1">{t(`scopeNav.${scope}`)}</span>
        {progress && progress.total > 0 && (
          <span
            className={cn(
              'shrink-0 text-xs font-normal tabular-nums',
              progress.answered >= progress.total ? 'text-success' : 'text-muted-foreground',
            )}
          >
            {t('page.progress', { answered: progress.answered, total: progress.total })}
          </span>
        )}
      </button>
      {open &&
        !scopeLocked &&
        (!items.length ? (
          <p className="px-3 pb-3 text-sm text-muted-foreground">{t('scopeNav.noQuestions')}</p>
        ) : (
          <>
            <ScrollingRows current={step ? `${step.code} ${step.methodology ?? ''}` : ''}>
              <ol className="grid animate-reveal grid-cols-1 gap-0.5 px-1.5 pb-2">
                {items.map((code) => {
                  const current = code === step?.code
                  const locked = effectiveState(features, featureFor(code)) === 'locked'
                  const options = optionsOf(code)
                  const target: Step =
                    step && current ? step : { code, methodology: options.at(0)?.value }
                  const content = (
                    <>
                      <span className="min-w-0 flex-1">{names.listName(code)}</span>
                      {locked ? (
                        <Lock className="size-3.5 shrink-0" aria-hidden />
                      ) : (
                        filled.has(code) && (
                          <Check className="size-4 shrink-0 text-success" aria-hidden />
                        )
                      )}
                    </>
                  )
                  const row = rowClass(current)
                  return (
                    <li key={code} data-row>
                      {locked ? (
                        <button type="button" className={row} onClick={sayLocked}>
                          {content}
                        </button>
                      ) : (
                        <EntryLink
                          siteId={siteId}
                          step={target}
                          search={searchOf(place)}
                          aria-current={current ? 'page' : undefined}
                          className={row}
                          onClick={onNavigate}
                        >
                          {content}
                        </EntryLink>
                      )}
                      {current && !locked && options.length > 0 && (
                        <ul
                          aria-label={t('scopeNav.methodologiesLabel')}
                          className="mt-0.5 mb-1 ml-4 grid grid-cols-1 gap-0.5 border-l pl-2"
                        >
                          {options.map((option) => {
                            const active = option.value === step.methodology
                            return (
                              <li key={option.value}>
                                <EntryLink
                                  siteId={siteId}
                                  step={{ code, methodology: option.value }}
                                  search={searchOf(place)}
                                  aria-current={active ? 'page' : undefined}
                                  onClick={onNavigate}
                                  className={cn(
                                    'flex min-h-8 items-center rounded-md px-2 py-1 text-xs transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50',
                                    active
                                      ? 'font-medium text-primary'
                                      : 'text-muted-foreground hover:text-foreground',
                                  )}
                                >
                                  {names.methodologyName(code, option.value)}
                                </EntryLink>
                              </li>
                            )
                          })}
                        </ul>
                      )}
                    </li>
                  )
                })}
              </ol>
            </ScrollingRows>
            <div className="shrink-0 border-t p-1.5">
              <Link
                to={SCOPE_SUMMARY_ROUTE}
                params={{ siteId, scopeSlug: summaryScopeSlug(scope) }}
                search={summaryLinkSearch(place)}
                aria-current={onSummary ? 'page' : undefined}
                className={rowClass(onSummary)}
                onClick={onNavigate}
              >
                <ChartColumn className="size-4 shrink-0" aria-hidden />
                <span className="min-w-0 flex-1">{ts('summary')}</span>
              </Link>
            </div>
          </>
        ))}
    </section>
  )
}
