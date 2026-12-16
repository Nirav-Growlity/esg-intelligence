/** Report jobs the browser polls (`GET /api/v1/reports/jobs/{id}`) and the file hand-off. */
import { apiFetch } from '@/api/fetcher'
import { getReportsJobUrl } from '@/api/generated/reports/reports'
import type { JobStatus } from '@/api/generated/model'

export const POLL_MS = 3000

/** The job ended in `error`; `message` is the server's fixed text, when it gave one. */
export class JobFailed extends Error {
  readonly jobMessage: string | null

  constructor(jobMessage: string | null) {
    super(jobMessage ?? 'Report job failed')
    this.name = 'JobFailed'
    this.jobMessage = jobMessage
  }
}

export class JobTimedOut extends Error {
  constructor() {
    super('Report job timed out')
    this.name = 'JobTimedOut'
  }
}

/** Polls every 3 s until the job completes (resolves with its status), fails or runs past
 * `timeoutMs`. A failed poll is ignored and polling goes on, as today (dashboard.md O6). */
export function waitForJob(
  jobId: string,
  { timeoutMs, signal }: { timeoutMs: number; signal?: AbortSignal },
): Promise<JobStatus & { downloadUrl: string }> {
  return new Promise((resolve, reject) => {
    const started = Date.now()
    let inFlight = false
    const timer = window.setInterval(() => {
      if (signal?.aborted) {
        window.clearInterval(timer)
        return
      }
      if (inFlight) return
      if (Date.now() - started > timeoutMs) {
        window.clearInterval(timer)
        reject(new JobTimedOut())
        return
      }
      inFlight = true
      apiFetch<JobStatus>(getReportsJobUrl(encodeURIComponent(jobId)))
        .then((job) => {
          if (signal?.aborted) return
          if (job.status === 'completed' && job.downloadUrl) {
            window.clearInterval(timer)
            resolve({ ...job, downloadUrl: job.downloadUrl })
          } else if (job.status === 'error') {
            window.clearInterval(timer)
            reject(new JobFailed(job.message || null))
          }
        })
        .catch(() => undefined)
        .finally(() => {
          inFlight = false
        })
    }, POLL_MS)
    signal?.addEventListener('abort', () => window.clearInterval(timer), { once: true })
  })
}

/** Saves a file from a link (signed URL or object URL) under the given name. */
export function downloadFile(url: string, fileName: string) {
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  link.remove()
}
