import { useTranslations } from 'use-intl'

import { actionLabelKey, readable } from '@/lib/audit'

const SOURCES: Record<string, string> = {
  web: 'sourceManual',
  bulk_import: 'sourceBulkImport',
  system: 'sourceAuto',
  script: 'sourceScript',
  legacy: 'sourceBeforeDetailedLogs',
}

/** Words for the stored codes; the server sends codes only (audit AGENTS.md). */
export function useAuditLabels() {
  const t = useTranslations('audit')
  const pick = (key: string, fallback: string) => (t.has(key) ? t(key) : fallback)
  return {
    action: (value: string) => {
      const key = actionLabelKey(value)
      return pick(`actions.${key}`, key)
    },
    module: (value: string) => pick(`modules.${value}`, readable(value)),
    source: (value: string) => (SOURCES[value] ? t(SOURCES[value]) : readable(value)),
    role: (value: string) => (value ? pick(`roles.${value}`, readable(value)) : ''),
    field: (value: string) => pick(`fields.${value}`, readable(value)),
    objectType: (value: string) => pick(`recordTypes.${value}`, readable(value)),
  }
}

export type AuditLabels = ReturnType<typeof useAuditLabels>
