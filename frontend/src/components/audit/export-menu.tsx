import { Download } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { getAuditGrowlityExportUrl, getAuditOrgExportUrl } from '@/api/generated/audit/audit'
import { apiFile } from '@/api/fetcher'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { type AuditSearch } from '@/lib/audit'
import { errorMessage } from '@/lib/errors'
import { downloadFile } from '@/lib/reports/jobs'

type Format = 'csv' | 'xlsx'

/** The file for the current filters (audit.md O8); Admin Logs has none. */
export function ExportMenu({
  variant,
  search,
}: {
  variant: 'org' | 'growlity'
  search: AuditSearch
}) {
  const t = useTranslations('audit')
  const [busy, setBusy] = useState(false)

  const download = async (format: Format) => {
    if (!search.from || !search.to) {
      toast.error(t('exportNeedsRange'))
      return
    }
    // eslint-disable-next-line @typescript-eslint/no-unused-vars
    const { page, orgId, platformOnly, ...filters } = search
    setBusy(true)
    try {
      const url =
        variant === 'org'
          ? getAuditOrgExportUrl({ ...filters, format })
          : getAuditGrowlityExportUrl({ ...filters, orgId, platformOnly, format })
      const { blob, fileName } = await apiFile(url, { method: 'POST' })
      const link = URL.createObjectURL(blob)
      downloadFile(link, fileName ?? `audit-log.${format}`)
      // Revoking in the same tick can cancel the download in Firefox and Safari.
      setTimeout(() => URL.revokeObjectURL(link), 1000)
    } catch (error) {
      toast.error(errorMessage(error, t('exportFailed')))
    } finally {
      setBusy(false)
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button variant="outline" disabled={busy} />}>
        <Download aria-hidden />
        {t('export')}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-40">
        <DropdownMenuItem onClick={() => void download('csv')}>{t('csvFile')}</DropdownMenuItem>
        <DropdownMenuItem onClick={() => void download('xlsx')}>{t('excelFile')}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
