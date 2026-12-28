import { useQueryClient } from '@tanstack/react-query'
import { useId } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  getAgentsAccessOfQueryKey,
  useAgentsAccessOf,
  useAgentsSetAccess,
} from '@/api/generated/agents/agents'
import { PageSection } from '@/components/admin/page-section'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { errorMessage } from '@/lib/errors'

/** Staff switches for an organization's outside agents (ADR 0025) and the built-in bill reader
 * (ADR 0037). Each applies at once. Staff who can't change the organization read the state. */
export function AgentAccess({ orgId, canEdit }: { orgId: string; canEdit: boolean }) {
  const t = useTranslations('agents.access')
  const tc = useTranslations('app.common')
  const queryClient = useQueryClient()
  const access = useAgentsAccessOf(orgId)
  const save = useAgentsSetAccess({
    mutation: {
      onSuccess: ({ result }, { data }) => {
        queryClient.setQueryData(getAgentsAccessOfQueryKey(orgId), result)
        toast.success(
          typeof data.documentsEnabled === 'boolean'
            ? t(result.documentsEnabled ? 'documentsOn' : 'documentsOff')
            : t(result.enabled ? 'on' : 'off'),
        )
      },
      onError: (error) => toast.error(errorMessage(error, tc('somethingWrong'))),
    },
  })

  return (
    <PageSection title={t('title')} className="max-w-2xl">
      {access.data ? (
        <div className="divide-y rounded-xl border bg-card px-4">
          <AccessRow
            label={t('label')}
            on={access.data.enabled}
            canEdit={canEdit}
            disabled={save.isPending}
            onChange={(enabled) => save.mutate({ data: { orgId, enabled } })}
          />
          <AccessRow
            label={t('documentsLabel')}
            on={access.data.documentsEnabled}
            canEdit={canEdit}
            disabled={save.isPending}
            onChange={(documentsEnabled) => save.mutate({ data: { orgId, documentsEnabled } })}
          />
        </div>
      ) : access.isError ? (
        <p role="alert" className="rounded-xl border bg-card p-4 text-sm text-destructive">
          {tc('loadFailed')}
        </p>
      ) : (
        <Skeleton className="h-24 w-full rounded-xl" />
      )}
    </PageSection>
  )
}

function AccessRow({
  label,
  on,
  canEdit,
  disabled,
  onChange,
}: {
  label: string
  on: boolean
  canEdit: boolean
  disabled: boolean
  onChange: (on: boolean) => void
}) {
  const t = useTranslations('admin.customer')
  const id = useId()
  return (
    <div className="flex min-h-12 items-center justify-between gap-4 text-sm">
      {canEdit ? (
        <>
          <label htmlFor={id} className="flex-1 cursor-pointer py-3">
            {label}
          </label>
          <Switch id={id} checked={on} disabled={disabled} onCheckedChange={onChange} />
        </>
      ) : (
        <>
          <span className="py-3">{label}</span>
          <Badge variant={on ? 'secondary' : 'outline'}>{t(on ? 'on' : 'off')}</Badge>
        </>
      )}
    </div>
  )
}
