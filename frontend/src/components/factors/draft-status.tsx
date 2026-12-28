import { useTranslations } from 'use-intl'

import type { DraftSummary } from '@/api/generated/model'
import { StatusBadge } from '@/components/approvals/status'

/** Whether a draft still needs its approval. */
export function DraftStatus({ status }: { status: string }) {
  const t = useTranslations('factors.draft.status')
  const approved = status === 'approved'
  return (
    <StatusBadge tone={approved ? 'success' : 'warning'}>
      {t(approved ? 'approved' : 'draft')}
    </StatusBadge>
  )
}

/** What a draft was copied from, who worked on it and who approved it. */
export function DraftOrigin({ draft }: { draft: DraftSummary }) {
  const t = useTranslations('factors.draft')
  return (
    <span className="text-muted-foreground">
      {[
        draft.baseYear !== null &&
          draft.baseRevision !== null &&
          t('basedOn', { year: draft.baseYear, revision: draft.baseRevision }),
        draft.contributors.length > 0 &&
          t('contributors', { names: draft.contributors.map((p) => p.name).join(', ') }),
        draft.status === 'approved' &&
          draft.approvedBy &&
          t('approvedBy', { name: draft.approvedBy.name }),
      ]
        .filter(Boolean)
        .join('. ')}
    </span>
  )
}
