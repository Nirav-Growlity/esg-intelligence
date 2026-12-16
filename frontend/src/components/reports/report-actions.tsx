import { FileSpreadsheet, FileText, Lock, type LucideIcon, Presentation } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { toast } from 'sonner'
import { useLocale, useTranslations } from 'use-intl'

import { apiFile } from '@/api/fetcher'
import { getReportsGhgXlsxUrl, reportsGhgPdf } from '@/api/generated/reports/reports'
import type { GhgReportIn, SiteListRow } from '@/api/generated/model'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { effectiveState, type FeatureState, type FeatureStates } from '@/lib/access'
import { errorMessage } from '@/lib/errors'
import { useClientReadyRun } from '@/lib/reports/client-ready'
import { downloadFile } from '@/lib/reports/jobs'

import { ClientReadyDialog } from './client-ready-dialog'

type Busy = 'pdf' | 'excel' | null

/** The workbook's query: the generated URL writes `null` as text, so empty values stay out. */
function xlsxParams(body: GhgReportIn) {
  return Object.fromEntries(
    Object.entries(body).filter(
      ([, value]) => value !== null && value !== undefined && value !== '',
    ),
  )
}

/** PDF, Excel and the summary report (TableData.tsx:254, :537). Each action follows its own key;
 * when neither key is enabled but one is visible, the page shows "Report locked". */
export function ReportActions({
  features,
  request,
  sites,
  siteIds,
}: {
  features: FeatureStates
  /** The PDF and Excel body for what the page shows now. */
  request: () => GhgReportIn
  sites: SiteListRow[]
  siteIds: string[]
}) {
  const t = useTranslations('reports')
  const locale = useLocale()
  const [busy, setBusy] = useState<Busy>(null)
  const [summaryOpen, setSummaryOpen] = useState(false)
  const running = useClientReadyRun((state) => state.format)
  const download = effectiveState(features, 'reports.ghg.download')
  const summary = effectiveState(features, 'reports.ghg_client_ready')

  if (download === 'hidden' && summary === 'hidden') return null
  if (download !== 'enabled' && summary !== 'enabled') {
    return (
      <span className="inline-flex h-8 items-center gap-1.5 text-sm font-medium text-warning">
        <Lock className="size-3.5" aria-hidden />
        {t('ghg.reportLocked')}
      </span>
    )
  }

  const locked = () => toast.info(t('locked'))

  const pdf = async () => {
    setBusy('pdf')
    try {
      const link = await reportsGhgPdf(request(), { locale })
      window.location.assign(link.downloadUrl)
    } catch (error) {
      toast.error(errorMessage(error, t('ghg.pdfFailed')))
    } finally {
      setBusy(null)
    }
  }

  const excel = async () => {
    setBusy('excel')
    try {
      const { blob, fileName } = await apiFile(getReportsGhgXlsxUrl(xlsxParams(request())))
      const url = URL.createObjectURL(blob)
      downloadFile(url, fileName ?? 'ghg-report.xlsx')
      // Revoking in the same tick can cancel the download in Firefox and Safari.
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (error) {
      toast.error(errorMessage(error, t('ghg.excelFailed')))
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      {download !== 'hidden' && (
        <>
          <Action
            state={download}
            busy={busy === 'pdf'}
            disabled={busy !== null}
            icon={FileText}
            onClick={download === 'enabled' ? () => void pdf() : locked}
          >
            {t('ghg.pdf')}
          </Action>
          <Action
            state={download}
            busy={busy === 'excel'}
            disabled={busy !== null}
            icon={FileSpreadsheet}
            onClick={download === 'enabled' ? () => void excel() : locked}
          >
            {t('ghg.excel')}
          </Action>
        </>
      )}
      {summary !== 'hidden' && (
        <Action
          state={summary}
          variant="default"
          busy={running !== null}
          disabled={running !== null}
          icon={Presentation}
          onClick={summary === 'enabled' ? () => setSummaryOpen(true) : locked}
        >
          {running !== null ? t('ghg.generating') : t('ghg.summaryReport')}
        </Action>
      )}
      {summary === 'enabled' && (
        <ClientReadyDialog
          open={summaryOpen}
          onOpenChange={setSummaryOpen}
          sites={sites}
          initialSiteIds={siteIds}
        />
      )}
    </>
  )
}

function Action({
  state,
  busy,
  disabled,
  icon: Icon,
  variant = 'outline',
  onClick,
  children,
}: {
  state: FeatureState
  busy: boolean
  disabled: boolean
  icon: LucideIcon
  variant?: 'outline' | 'default'
  onClick: () => void
  children: ReactNode
}) {
  const isLocked = state === 'locked'
  return (
    <Button
      variant={isLocked ? 'outline' : variant}
      aria-disabled={isLocked || undefined}
      disabled={!isLocked && disabled}
      onClick={onClick}
      className={isLocked ? 'text-muted-foreground' : undefined}
    >
      {busy ? (
        <Spinner data-icon="inline-start" />
      ) : isLocked ? (
        <Lock data-icon="inline-start" />
      ) : (
        <Icon data-icon="inline-start" />
      )}
      {children}
    </Button>
  )
}
