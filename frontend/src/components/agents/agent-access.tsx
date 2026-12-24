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

/** Staff switches for an organization's outside agents (ADR 0025) and the built-in bill reader
 * (ADR 0037). Each applies at once. */
export function AgentAccess({ orgId }: { orgId: string }) {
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
    <Card className="max-w-4xl">
      <CardHeader>
        <CardTitle>{t('title')}</CardTitle>
      </CardHeader>
      <CardContent>
        {access.data ? (
          <div className="grid gap-4">
            <label className="flex w-fit cursor-pointer items-center gap-3 text-sm font-medium">
              <Switch
                checked={access.data.enabled}
                disabled={save.isPending}
                onCheckedChange={(enabled) => save.mutate({ data: { orgId, enabled } })}
              />
              {t('label')}
            </label>
            <label className="flex w-fit cursor-pointer items-center gap-3 text-sm font-medium">
              <Switch
                checked={access.data.documentsEnabled}
                disabled={save.isPending}
                onCheckedChange={(documentsEnabled) =>
                  save.mutate({ data: { orgId, documentsEnabled } })
                }
              />
              {t('documentsLabel')}
            </label>
          </div>
        ) : access.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {tc('loadFailed')}
          </p>
        ) : (
          <Skeleton className="h-16 w-72 max-w-full" />
        )}
      </CardContent>
    </Card>
  )
}
