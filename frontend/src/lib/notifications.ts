import type { AdminNotificationOut, NotificationOut } from '@/api/generated/model'

// Both bells ask again every 30 seconds (NotificationsProvider.tsx:123-143,
// AdminNotificationsProvider.tsx:35-53).
export const INBOX_REFRESH_MS = 30_000
export const PAGE_SIZE = 20

// The fixed titles of the Super Admin's rows, translated by type; any other row shows its
// stored title.
export const TITLE_KEYS: Partial<Record<string, string>> = {
  'admin.change.requested': 'changeRequested',
  'admin.org_access.requested': 'accessRequested',
  'admin.organization.changed': 'organizationChanged',
}

/** A user-inbox row opens `data.url` when it is a path (NotificationList.tsx:20-26). */
export function userLink(row: NotificationOut): string | null {
  const url = (row.data as Record<string, unknown>).url
  return typeof url === 'string' && url.startsWith('/') ? url : null
}

/** Where a Super Admin's row leads (AdminNotificationBell.tsx:24-28). */
export function adminLink(row: AdminNotificationOut): string {
  const data = row.data as Record<string, unknown>
  if (row.type === 'admin.change.requested' && typeof data.changeRequestId === 'string') {
    return `/admin/approvals?id=${encodeURIComponent(data.changeRequestId)}`
  }
  if (row.type === 'admin.org_access.requested') return '/admin/approvals?tab=access'
  if (typeof data.targetId === 'string') {
    return `/admin/admin-logs?objectType=organizations&objectId=${encodeURIComponent(data.targetId)}`
  }
  return '/admin/admin-logs'
}
