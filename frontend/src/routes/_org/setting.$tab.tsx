import { createFileRoute, notFound, redirect } from '@tanstack/react-router'

import { SettingsWindow } from '@/components/settings/settings-window'
import { orgHome } from '@/lib/access'
import { parseAuditSearch } from '@/lib/audit'
import { useFeatures } from '@/lib/session'
import { isSection } from '@/lib/settings'

/** A Settings address opened on its own (a link, a new tab): the window with no page under it.
 * Inside the app the window opens over the current page instead (ADR 0035). */
export const Route = createFileRoute('/_org/setting/$tab')({
  validateSearch: parseAuditSearch,
  beforeLoad: ({ params }) => {
    // Today's Measurement Details tab; its one setting now sits with the organization.
    if (params.tab === 'measurement-details') {
      throw redirect({ to: '/setting/$tab', params: { tab: 'organization' }, replace: true })
    }
    if (!isSection(params.tab)) throw notFound()
  },
  component: SettingsPage,
})

function SettingsPage() {
  const { tab } = Route.useParams()
  const search = Route.useSearch()
  const navigate = Route.useNavigate()
  const home = orgHome(useFeatures())
  if (!isSection(tab)) return null
  return (
    <SettingsWindow
      place={{ section: tab, log: search }}
      onMove={({ section, log }) =>
        void navigate({
          to: '/setting/$tab',
          params: { tab: section },
          search: log ?? {},
          replace: true,
        })
      }
      onClose={() => void navigate({ href: home, replace: true })}
    />
  )
}
