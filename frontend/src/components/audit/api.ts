import { keepPreviousData, useQuery } from '@tanstack/react-query'

import {
  auditAdminLog,
  auditAdminLogs,
  auditAdminOptions,
  auditGrowlityLog,
  auditGrowlityLogs,
  auditGrowlityOptions,
  auditGrowlitySummary,
  auditOrgLog,
  auditOrgLogs,
  auditOrgOptions,
  auditOrgSummary,
} from '@/api/generated/audit/audit'
import type { LogFilters, OptionFilters, TimeRange } from '@/api/generated/model'

/** Org Audit Logs, Growlity Audit Logs and Admin Logs share one explorer. */
export type Variant = 'org' | 'growlity' | 'admin'

const API = {
  org: { logs: auditOrgLogs, log: auditOrgLog, options: auditOrgOptions, summary: auditOrgSummary },
  growlity: {
    logs: auditGrowlityLogs,
    log: auditGrowlityLog,
    options: auditGrowlityOptions,
    summary: auditGrowlitySummary,
  },
  admin: { logs: auditAdminLogs, log: auditAdminLog, options: auditAdminOptions, summary: null },
} as const

export const PAGE_SIZE = 20

export function useLogs(variant: Variant, params: LogFilters, enabled = true) {
  return useQuery({
    queryKey: ['audit', variant, 'logs', params],
    queryFn: ({ signal }) => API[variant].logs(params, { signal }),
    placeholderData: keepPreviousData,
    enabled,
  })
}

/** A row to open: an archived one is read from its archived year. */
export interface OpenLog {
  id: string
  archiveId: string | null
}

export function useLog(variant: Variant, log: OpenLog | null) {
  return useQuery({
    queryKey: ['audit', variant, 'log', log],
    queryFn: ({ signal }) =>
      API[variant].log(log?.id ?? '', log?.archiveId ? { archiveId: log.archiveId } : undefined, {
        signal,
      }),
    enabled: log !== null,
  })
}

export function useOptions(variant: Variant, params: OptionFilters) {
  return useQuery({
    queryKey: ['audit', variant, 'options', params],
    queryFn: ({ signal }) => API[variant].options(params, { signal }),
    placeholderData: keepPreviousData,
  })
}

export function useActorSummary(variant: Variant, actor: string | null, params: TimeRange) {
  const summary = API[variant].summary
  return useQuery({
    queryKey: ['audit', variant, 'summary', actor, params],
    queryFn: ({ signal }) => {
      if (!summary || !actor) throw new Error('No person panel on this screen')
      return summary(actor, params, { signal })
    },
    enabled: actor !== null && summary !== null,
  })
}

export const hasPersonPanel = (variant: Variant) => API[variant].summary !== null
