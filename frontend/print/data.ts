import type { GhgDashboard } from '@/api/generated/model'
import type { Filters } from '@/lib/dashboard/filters'

/** What the server embeds (backend/reports/dashboard_pdf.py `report_data`): the dashboard API's
 * answer for the requesting user and the filters the screen held. */
export interface ReportData {
  dashboard: GhgDashboard
  /** `allsites` or a site id. */
  site: string
  siteName: string | null
  filters: Filters
}

export const DATA_ID = 'report-data'

export function readReportData(doc: Document = document): ReportData {
  const element = doc.getElementById(DATA_ID)
  if (!element?.textContent) throw new Error(`Missing #${DATA_ID}`)
  return JSON.parse(element.textContent) as ReportData
}
