import { Download, LoaderCircle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { apiFetch } from '@/api/fetcher'
import { Button } from '@/components/ui/button'
import type { Filters } from '@/lib/dashboard/filters'
import { downloadFile, JobFailed, JobTimedOut, waitForJob } from '@/lib/reports/jobs'

// dashboard.md O6: poll every 3 s, give up after 120 s.
const TIMEOUT_MS = 120_000

/** The dashboard's filters as the PDF job takes them: the target is the dashboard itself. */
function pdfRequest(filters: Filters, site: string) {
  return {
    site,
    yearType: filters.yearType,
    fromYear: filters.fromYear,
    fromMonth: filters.fromMonth,
    toYear: filters.toYear,
    toMonth: filters.toMonth,
    ...(filters.yearType !== 'TIMEFRAME' && filters.baselineYear !== null
      ? { baselineYear: filters.baselineYear }
      : {}),
    ...(filters.emissionType ? { scope3View: filters.emissionType } : {}),
    scope1ViewMode: filters.scope1,
    scope2ViewMode: filters.scope2,
  }
}

/** "Export as PDF" (O5, O6): starts the job, polls its status, then downloads the file. */
export function ExportPdfButton({ filters, site }: { filters: Filters; site: string }) {
  const t = useTranslations('reports.dashboardPdf')
  const [busy, setBusy] = useState(false)
  const polling = useRef<AbortController | null>(null)

  useEffect(() => () => polling.current?.abort(), [])

  const start = async () => {
    setBusy(true)
    let jobId: string
    try {
      ;({ jobId } = await apiFetch<{ jobId: string }>('/api/v1/reports/dashboard/pdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(pdfRequest(filters, site)),
      }))
    } catch {
      setBusy(false)
      toast.error(t('startFailed'))
      return
    }
    const controller = new AbortController()
    polling.current = controller
    try {
      const job = await waitForJob(jobId, { timeoutMs: TIMEOUT_MS, signal: controller.signal })
      downloadFile(job.downloadUrl, job.fileName ?? 'dashboard-report.pdf')
    } catch (error) {
      if (error instanceof JobTimedOut) toast.error(t('timedOut'))
      else if (error instanceof JobFailed) {
        toast.error(t('failed', { message: error.jobMessage || t('unknownError') }))
      }
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <Button
      variant="outline"
      size="icon"
      aria-label={busy ? t('exporting') : t('export')}
      title={busy ? t('exporting') : t('export')}
      disabled={busy}
      onClick={() => void start()}
    >
      {busy ? <LoaderCircle className="animate-spin" /> : <Download />}
    </Button>
  )
}
