import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  getAgentsAccessOfQueryKey,
  useAgentsAccessOf,
  useAgentsSetAccess,
} from '@/api/generated/agents/agents'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { errorMessage } from '@/lib/errors'

/** Staff switch for an organization's outside agents (ADR 0025). It applies at once. */
export function AgentAccess({ orgId }: { orgId: string }) {
  const t = useTranslations('agents.access')
  const tc = useTranslations('app.common')
  const queryClient = useQueryClient()
  const access = useAgentsAccessOf(orgId)
  const save = useAgentsSetAccess({
    mutation: {
      onSuccess: ({ result }) => {
        queryClient.setQueryData(getAgentsAccessOfQueryKey(orgId), result)
        toast.success(t(result.enabled ? 'on' : 'off'))
      },
      onError: (error) => toast.error(errorMessage(error, tc('somethingWrong'))),
    },
  })

  return (
    <Card className="max-w-4xl">
      <CardHeader>
        <CardTitle>{t('title')}</CardTitle>
      </CardHeader>
      <CardContent>
        {access.data ? (
          <label className="flex w-fit cursor-pointer items-center gap-3 text-sm font-medium">
            <Switch
              checked={access.data.enabled}
              disabled={save.isPending}
              onCheckedChange={(enabled) => save.mutate({ data: { orgId, enabled } })}
            />
            {t('label')}
          </label>
        ) : access.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {tc('loadFailed')}
          </p>
        ) : (
          <Skeleton className="h-6 w-48" />
        )}
      </CardContent>
    </Card>
  )
}
