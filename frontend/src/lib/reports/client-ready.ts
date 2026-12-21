/** The client-ready summary report (reports.md "GHG client-ready generate", UI bullet): the popup
 * closes, a loading toast runs while the file is built, then the file downloads. The run lives
 * outside React so it survives leaving the page, and only one runs at a time. */
import { toast } from 'sonner'
import { z } from 'zod'
import { create } from 'zustand'

import { ApiError } from '@/api/fetcher'
import { reportsClientReadyGenerate } from '@/api/generated/reports/reports'
import type { GenerateIn } from '@/api/generated/model'

import { downloadFile, JobFailed, JobTimedOut, waitForJob } from './jobs'

export const FORMATS = ['pptx', 'pdf', 'docx'] as const
export type ReportFormat = (typeof FORMATS)[number]
export const MAX_YEARS = 4
// The job builds for up to 295 s (today's route limit was 300 s); the wait adds room for the
// worker to pick it up and upload the file, so a slow report is never shown as timed out.
export const WORD_TIMEOUT_MS = 330_000

export function clientReadySchema(messages: {
  selectSite: string
  selectYear: string
  maxYears: string
}) {
  return z.object({
    siteIds: z.array(z.string()).min(1, messages.selectSite),
    financialYears: z
      .array(z.number().int())
      .min(1, messages.selectYear)
      .max(MAX_YEARS, messages.maxYears),
    scope3Selection: z.enum(['defra', 'ghg_protocol']),
    format: z.enum(FORMATS),
  })
}

export type ClientReadyValues = z.infer<ReturnType<typeof clientReadySchema>>

/** The format being generated, or null. */
export const useClientReadyRun = create<{ format: ReportFormat | null }>(() => ({ format: null }))

export interface RunMessages {
  generating: string
  success: string
  failed: string
  timedOut: string
}

/** Builds the request: every reachable site is `null`, years sorted, Scope 3 only for an org on
 * both (GenerateReportPopup.tsx:151-168). */
export function generateRequest(
  values: ClientReadyValues,
  {
    allSiteIds,
    orgSelection,
    locale,
  }: { allSiteIds: string[]; orgSelection: string; locale: string },
): GenerateIn {
  const everySite = allSiteIds.length > 0 && allSiteIds.every((id) => values.siteIds.includes(id))
  return {
    siteIds: everySite ? null : values.siteIds,
    format: values.format,
    financialYears: [...values.financialYears].sort((a, b) => a - b),
    ...(orgSelection === 'both' ? { scope3Selection: values.scope3Selection } : {}),
    locale,
  }
}

function failure(error: unknown, messages: RunMessages): string {
  if (error instanceof JobTimedOut) return messages.timedOut
  if (error instanceof JobFailed) return error.jobMessage || messages.failed
  if (error instanceof ApiError) return error.problem.detail || messages.failed
  return messages.failed
}

/** Runs one generation; returns false without doing anything while another runs. */
export async function runClientReady(body: GenerateIn, messages: RunMessages): Promise<boolean> {
  const format = body.format ?? 'pptx'
  if (useClientReadyRun.getState().format) return false
  useClientReadyRun.setState({ format })
  const id = toast.loading(messages.generating)
  try {
    const result = await reportsClientReadyGenerate(body)
    const file =
      'jobId' in result ? await waitForJob(result.jobId, { timeoutMs: WORD_TIMEOUT_MS }) : result
    downloadFile(file.downloadUrl, file.fileName || `GHG-Report.${format}`)
    toast.success(messages.success, { id, duration: 3000 })
  } catch (error) {
    toast.error(failure(error, messages), { id, duration: 4000 })
  } finally {
    useClientReadyRun.setState({ format: null })
  }
  return true
}
