/** The reports hub (reports.md "List reports (hub)"). v1 carries the GHG report only
 * (v1-ghg-decisions.md); the other modules' cards come with their modules. */
import { effectiveState, type FeatureStates } from '@/lib/access'

export type ReportStatus = 'ready' | 'upload_required' | 'in_development'
export type StatusFilter = 'all' | ReportStatus

export interface HubReport {
  id: 'ghg'
  title: string
  category: string
  status: ReportStatus
  locked: boolean
}

/** The cards this org sees: hidden when the report's key is hidden, locked unless its preview
 * key is enabled (ReportsDashboardClient.tsx:58, :146). */
export function hubReports(
  features: FeatureStates,
  text: { ghgTitle: string; ghgCategory: string },
): HubReport[] {
  if (effectiveState(features, 'reports.ghg') === 'hidden') return []
  return [
    {
      id: 'ghg',
      title: text.ghgTitle,
      category: text.ghgCategory,
      status: 'ready',
      locked: effectiveState(features, 'reports.ghg.preview') !== 'enabled',
    },
  ]
}

/** The search box and status filter (ReportsDashboardClient.tsx:153-168). */
export function filterReports(reports: HubReport[], query: string, status: StatusFilter) {
  const q = query.trim().toLowerCase()
  return reports.filter(
    (report) =>
      (status === 'all' || report.status === status) &&
      (!q || report.title.toLowerCase().includes(q) || report.category.toLowerCase().includes(q)),
  )
}
