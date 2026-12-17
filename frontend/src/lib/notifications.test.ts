import { describe, expect, it } from 'vitest'

import type { AdminNotificationOut, NotificationOut } from '@/api/generated/model'

import { adminLink, userLink } from './notifications'

const base = {
  id: 'n1',
  title: 'T',
  message: 'M',
  readAt: null,
  createdAt: '2026-12-17T09:00:00Z',
}

function admin(type: string, data: Record<string, unknown>): AdminNotificationOut {
  return { ...base, type, data, organizationName: null }
}

describe('adminLink', () => {
  it('opens a change request in the approvals queue', () => {
    expect(adminLink(admin('admin.change.requested', { changeRequestId: 'c1' }))).toBe(
      '/admin/approvals?id=c1',
    )
  })

  it('opens the access tab for an access request', () => {
    expect(adminLink(admin('admin.org_access.requested', { accessRequestId: 'a1' }))).toBe(
      '/admin/approvals?tab=access',
    )
  })

  it('opens Admin Logs filtered to the organization, or unfiltered', () => {
    expect(adminLink(admin('admin.organization.changed', { targetId: 'o1' }))).toBe(
      '/admin/admin-logs?objectType=organizations&objectId=o1',
    )
    expect(adminLink(admin('admin.organization.changed', {}))).toBe('/admin/admin-logs')
  })
})

describe('userLink', () => {
  it('follows a path and nothing else', () => {
    const row = (data: Record<string, unknown>): NotificationOut => ({
      ...base,
      type: 'report.ready',
      data,
    })
    expect(userLink(row({ url: '/reports' }))).toBe('/reports')
    expect(userLink(row({ url: 'https://example.com' }))).toBeNull()
    expect(userLink(row({}))).toBeNull()
  })
})
