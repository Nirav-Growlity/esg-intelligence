import { Undo2 } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import type { OrgDetail } from '@/api/generated/model'
import type { OrgDraft } from '@/components/admin/use-org-draft'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useOrgText, useOrgFieldLabel } from '@/lib/admin/labels'

interface Line {
  key: string
  label: string
  before: string
  after: string
  /** Left out for a feature the new plan switches by itself. */
  undo?: () => void
}

/** Every unsaved change to an organization, before and after, each one undone on its own. */
export function ReviewDialog({
  open,
  onOpenChange,
  org,
  draft,
  action,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  org: OrgDetail
  draft: OrgDraft
  action: ReactNode
}) {
  const t = useTranslations('admin.customer')
  const ta = useTranslations('approvals.changes')
  const tc = useTranslations('app.common')
  const tf = useTranslations('admin.features')
  const labelOf = useOrgFieldLabel()
  const before = useOrgText(draft.saved)
  const after = useOrgText(draft.values)

  const lines: Line[] = [
    ...draft.fields.map((field) => ({
      key: field,
      label: labelOf(field),
      before: before(field),
      after: after(field),
      undo: () => draft.undo(field),
    })),
    ...(draft.logoChanged
      ? [
          {
            key: 'logo',
            label: t('blocks.logo'),
            before: org.logoUrl ? t('currentLogo') : t('noLogo'),
            after: draft.logo.file
              ? t('newLogo', { name: draft.logo.file.name })
              : t('logoRemoved'),
            undo: () => draft.pickLogo({ file: null, remove: false }),
          },
        ]
      : []),
    ...draft.features.changes.map(({ key, path, before: was, after: now, own }) => ({
      key: `feature:${key}`,
      label: path.join(' › '),
      before: tf(was as 'enabled'),
      after: tf(now as 'enabled'),
      undo: own ? () => draft.undoPick(key) : undefined,
    })),
  ]

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle className="pr-8">
            {t('save.reviewTitle', { name: org.companyName })}
          </DialogTitle>
        </DialogHeader>
        <div className="max-h-[60svh] overflow-auto rounded-lg border">
          <Table>
            <TableHeader className="bg-muted/60">
              <TableRow className="hover:bg-transparent">
                <TableHead className="px-3">{ta('field')}</TableHead>
                <TableHead className="px-3">{ta('before')}</TableHead>
                <TableHead className="px-3">{ta('after')}</TableHead>
                <TableHead className="w-12">
                  <span className="sr-only">{tc('actions')}</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {lines.map((line) => (
                <TableRow key={line.key} className="align-top hover:bg-transparent">
                  <TableCell className="px-3 py-2.5 font-medium whitespace-normal">
                    {line.label}
                  </TableCell>
                  <TableCell className="px-3 py-2.5 [overflow-wrap:anywhere] whitespace-normal text-muted-foreground line-through decoration-destructive/50">
                    {line.before || '—'}
                  </TableCell>
                  <TableCell className="px-3 py-2.5 [overflow-wrap:anywhere] whitespace-normal">
                    {line.after || '—'}
                  </TableCell>
                  <TableCell className="text-right whitespace-normal">
                    {line.undo ? (
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={t('save.undo', { field: line.label })}
                        onClick={line.undo}
                      >
                        <Undo2 />
                      </Button>
                    ) : (
                      <span className="text-xs text-muted-foreground">{t('save.byPlan')}</span>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {tc('cancel')}
          </Button>
          {action}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
