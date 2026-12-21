import { Check, Send, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  useFactorsApprove,
  useFactorsDiscard,
  useFactorsEditDraft,
  useFactorsPublish,
  useFactorsSetRows,
} from '@/api/generated/factors/factors'
import type { DraftSummary, Row } from '@/api/generated/model'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DraftChanges } from '@/components/factors/draft-changes'
import { type FactorEdit, FactorTable } from '@/components/factors/factor-table'
import { useRefreshFactors } from '@/components/factors/hooks'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { errorMessage } from '@/lib/errors'
import { pulse } from '@/lib/motion'

/** The open draft of (method, question, year): edit, review the changes, approve, publish. */
export function DraftPanel({
  draft,
  question,
  canManage,
  canApprove,
}: {
  draft: DraftSummary
  question: string
  canManage: boolean
  canApprove: boolean
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const refresh = useRefreshFactors()
  const rows = useFactorsSetRows(draft.id)
  const edit = useFactorsEditDraft()
  const approve = useFactorsApprove()
  const publish = useFactorsPublish()
  const discard = useFactorsDiscard()
  const [publishing, setPublishing] = useState(false)
  const [discarding, setDiscarding] = useState(false)
  const statusBadge = useRef<HTMLSpanElement>(null)
  const approved = draft.status === 'approved'
  // The server refuses the maker too (ADR 0013); this only keeps the button honest.
  const blocked = draft.youWorkedOnIt

  const save = async (row: Row, change: FactorEdit) => {
    try {
      await edit.mutateAsync({
        data: {
          draftId: draft.id,
          changes: [
            {
              contextKey: row.contextKey,
              unitKey: row.unitKey,
              sourceKey: row.sourceKey,
              ...change,
            },
          ],
        },
      })
      toast.success('factor' in change ? t('edit.factorSaved') : t('edit.nameSaved'))
      await refresh()
      return true
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
      return false
    }
  }

  // `settled` takes the success pulse once the refresh has drawn the new state.
  const run = async (action: () => Promise<unknown>, done: string, settled?: Element | null) => {
    try {
      await action()
      toast.success(done)
      await refresh()
      pulse(settled)
      return true
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
      await refresh()
      return false
    }
  }

  const approveButton = (
    <Button
      variant="outline"
      disabled={blocked}
      pending={approve.isPending}
      onClick={() =>
        void run(
          () => approve.mutateAsync({ data: { draftId: draft.id } }),
          t('draft.approved'),
          statusBadge.current,
        )
      }
    >
      <Check data-icon="inline-start" />
      {approve.isPending ? t('draft.approving') : t('draft.approve')}
    </Button>
  )
  const publishButton = (
    <Button disabled={blocked} onClick={() => setPublishing(true)}>
      <Send data-icon="inline-start" />
      {t('draft.publish')}
    </Button>
  )

  return (
    <section
      aria-labelledby="draft-title"
      className="grid gap-4 rounded-xl border border-primary/30 bg-primary/[0.03] p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="grid gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 id="draft-title" className="text-base font-medium">
              {t('draft.title')}
            </h2>
            <Badge ref={statusBadge} variant={approved ? 'default' : 'outline'}>
              {t(approved ? 'draft.status.approved' : 'draft.status.draft')}
            </Badge>
            <Badge variant="secondary" className="tabular-nums">
              {t('revision', { revision: draft.revision })}
            </Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            {[
              draft.baseYear !== null &&
                draft.baseRevision !== null &&
                t('draft.basedOn', { year: draft.baseYear, revision: draft.baseRevision }),
              draft.contributors.length > 0 &&
                t('draft.contributors', {
                  names: draft.contributors.map((p) => p.name).join(', '),
                }),
              approved &&
                draft.approvedBy &&
                t('draft.approvedBy', { name: draft.approvedBy.name }),
            ]
              .filter(Boolean)
              .join('. ')}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {canManage && (
            <Button variant="ghost" onClick={() => setDiscarding(true)}>
              <Trash2 data-icon="inline-start" />
              {t('draft.discard')}
            </Button>
          )}
          {canApprove && !approved && approveButton}
          {canApprove && approved && publishButton}
        </div>
      </div>
      <Tabs defaultValue="factors">
        <TabsList>
          <TabsTrigger value="factors">{t('draft.factorsTab')}</TabsTrigger>
          <TabsTrigger value="changes">{t('draft.changesTab')}</TabsTrigger>
        </TabsList>
        <TabsContent value="factors" className="pt-3">
          <FactorTable
            columns={rows.data?.columns ?? []}
            rows={rows.data?.rows}
            loading={rows.isPending}
            error={rows.isError ? errorMessage(rows.error, tc('loadFailed')) : undefined}
            onSave={canManage ? save : undefined}
          />
        </TabsContent>
        <TabsContent value="changes" className="pt-3">
          <DraftChanges draftId={draft.id} />
        </TabsContent>
      </Tabs>
      <ConfirmDialog
        open={publishing}
        onOpenChange={setPublishing}
        title={t('draft.publishTitle', { question, year: draft.year, revision: draft.revision })}
        body={t('draft.publishBody')}
        confirmLabel={t('draft.publish')}
        busyLabel={t('draft.publishing')}
        variant="default"
        onConfirm={() =>
          run(() => publish.mutateAsync({ data: { draftId: draft.id } }), t('draft.published'))
        }
      />
      <ConfirmDialog
        open={discarding}
        onOpenChange={setDiscarding}
        title={t('draft.discardTitle')}
        confirmLabel={t('draft.discard')}
        busyLabel={t('draft.discarding')}
        onConfirm={() =>
          run(() => discard.mutateAsync({ data: { draftId: draft.id } }), t('draft.discarded'))
        }
      />
    </section>
  )
}
