import { useFormatter, useNow, useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import type { AuditSearch } from '@/lib/audit'
import { errorMessage } from '@/lib/errors'

import { useActorSummary, type Variant } from './api'
import { useAuditLabels } from './labels'

interface Props {
  variant: Variant
  actorId: string | null
  search: AuditSearch
  onClose: () => void
  onShowAll: (actorId: string) => void
}

/** What one person did in the chosen date range. */
export function PersonPanel({ variant, actorId, search, onClose, onShowAll }: Props) {
  const t = useTranslations('audit')
  const tc = useTranslations('app.common')
  const labels = useAuditLabels()
  const format = useFormatter()
  const now = useNow()
  const { data, error, isPending } = useActorSummary(variant, actorId, {
    from: search.from,
    to: search.to,
  })

  const byModule = new Map<string, number>()
  for (const row of data?.totals ?? []) {
    byModule.set(row.module, (byModule.get(row.module) ?? 0) + row.count)
  }
  const modules = [...byModule].sort((a, b) => b[1] - a[1])
  const total = modules.reduce((sum, [, count]) => sum + count, 0)
  const top = modules[0]?.[1] ?? 1

  return (
    <Sheet open={actorId !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="w-full gap-0 overflow-y-auto sm:max-w-md">
        <SheetHeader className="border-b">
          <SheetTitle>{t('person.title', { name: data?.actor.name ?? '' })}</SheetTitle>
          {data && (
            <p className="text-sm text-muted-foreground">
              {[
                labels.role(data.actor.role),
                t('person.lastActive', {
                  time: format.relativeTime(new Date(data.actor.lastActiveAt), now),
                }),
              ]
                .filter(Boolean)
                .join(', ')}
            </p>
          )}
        </SheetHeader>
        <div className="grid gap-6 p-4">
          {isPending ? (
            <div className="grid gap-3">
              <Skeleton className="h-4 w-1/2" />
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="h-4 w-2/3" />
            </div>
          ) : error ? (
            <p className="text-destructive">{errorMessage(error, tc('loadFailed'))}</p>
          ) : !total ? (
            <p className="py-6 text-center text-muted-foreground">{t('person.noActivity')}</p>
          ) : (
            <>
              <section className="grid gap-2">
                <h3 className="flex items-baseline justify-between font-medium">
                  {t('person.byModule')}
                  <span className="text-sm text-muted-foreground tabular-nums">
                    {format.number(total)}
                  </span>
                </h3>
                <ul className="grid gap-2">
                  {modules.map(([module, count]) => (
                    <li key={module} className="grid gap-1">
                      <div className="flex justify-between text-sm">
                        <span>{labels.module(module)}</span>
                        <span className="tabular-nums">{format.number(count)}</span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                        <div
                          className="h-full rounded-full bg-primary"
                          style={{ width: `${(count / top) * 100}%` }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
              {!!data.topSites.length && (
                <section className="grid gap-2">
                  <h3 className="font-medium">{t('person.topSites')}</h3>
                  <ul className="grid gap-1 text-sm">
                    {data.topSites.map((site) => (
                      <li key={site.siteId} className="flex justify-between">
                        <span>{site.name}</span>
                        <span className="tabular-nums">{format.number(site.count)}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </>
          )}
          {actorId && (
            <Button variant="outline" onClick={() => onShowAll(actorId)}>
              {t('person.showAll')}
            </Button>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}
