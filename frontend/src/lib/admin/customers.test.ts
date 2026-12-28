// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'

import {
  customerAt,
  customerPath,
  customerSections,
  daysLeft,
  endingPlans,
  expiryNotice,
} from './customers'
import { MAX_RECENT, useRecentCustomers } from './recent'

const staff = (role: string, ...grants: string[]) => ({ role, grants })

describe('expiry', () => {
  const now = new Date(2026, 11, 24, 18, 0)
  const on = (month: number, day: number, year = 2026) =>
    expiryNotice(new Date(year, month - 1, day, 0, 0).toISOString(), now)

  it('counts whole days in the reader’s calendar', () => {
    expect(daysLeft(new Date(2026, 11, 25, 0, 30).toISOString(), now)).toBe(1)
    expect(daysLeft(new Date(2026, 11, 23, 23, 30).toISOString(), now)).toBe(-1)
  })

  it('warns from 30 days before, and says when the date has passed', () => {
    expect(on(12, 23)).toEqual({ kind: 'expired', days: -1 })
    expect(on(12, 24)).toEqual({ kind: 'today', days: 0 })
    expect(on(1, 23, 2027)).toEqual({ kind: 'soon', days: 30 })
    expect(on(1, 24, 2027)).toBeNull()
  })
})

describe('customer addresses', () => {
  it('reads the customer and its section from a path', () => {
    expect(customerAt('/admin/organization/abc')).toEqual({ orgId: 'abc', section: 'overview' })
    expect(customerAt('/admin/organization/abc/sites')).toEqual({ orgId: 'abc', section: 'sites' })
    expect(customerAt('/admin/organization/abc/')).toEqual({ orgId: 'abc', section: 'overview' })
  })

  it('takes neither the list nor the create page for a customer', () => {
    expect(customerAt('/admin/organization')).toBeNull()
    expect(customerAt('/admin/organization/create')).toBeNull()
    expect(customerAt('/admin/user')).toBeNull()
  })

  it('writes the address of a section', () => {
    expect(customerPath('abc', 'overview')).toBe('/admin/organization/abc')
    expect(customerPath('abc', 'plan')).toBe('/admin/organization/abc/plan')
  })
})

describe('customerSections', () => {
  it('shows a viewer what they may read', () => {
    expect(customerSections(staff('admin_user', 'organizations.view'))).toEqual([
      'overview',
      'details',
      'plan',
      'sites',
      'agents',
    ])
  })

  it('adds users, requests and history with their own grants', () => {
    const sections = (role: string, ...grants: string[]) => customerSections(staff(role, ...grants))
    expect(sections('admin', 'users.view')).toContain('users')
    expect(sections('admin', 'organizations.context_switch')).toContain('requests')
    expect(sections('super_admin')).toContain('requests')
    expect(sections('admin', 'audit_logs.view')).toContain('history')
    expect(sections('admin', 'admin_logs.view')).toContain('history')
  })
})

describe('recent customers', () => {
  beforeEach(() => {
    localStorage.clear()
    useRecentCustomers.setState({ recent: [], openId: null })
  })

  it('keeps the last five, newest first, without repeats', () => {
    const { open } = useRecentCustomers.getState()
    for (const id of ['a', 'b', 'c', 'd', 'e', 'f', 'c']) open(id)
    expect(MAX_RECENT).toBe(5)
    expect(useRecentCustomers.getState()).toMatchObject({
      recent: ['c', 'f', 'e', 'd', 'b'],
      openId: 'c',
    })
  })

  it('forgets a customer that is gone', () => {
    const { open, forget } = useRecentCustomers.getState()
    open('a')
    open('b')
    forget('b')
    expect(useRecentCustomers.getState()).toMatchObject({ recent: ['a'], openId: null })
  })
})

describe('endingPlans', () => {
  const now = new Date(2026, 11, 24, 10)
  const plan = (id: string, year: number, month: number, day: number) => ({
    id,
    expiryDate: new Date(year, month - 1, day).toISOString(),
  })

  it('lists what ends within 60 days, soonest first, after what just ended', () => {
    const plans = [
      plan('in 60 days', 2027, 2, 22),
      plan('in 61 days', 2027, 2, 23),
      plan('last week', 2026, 12, 17),
      plan('in 5 days', 2026, 12, 29),
      plan('last year', 2025, 12, 24),
    ]
    expect(endingPlans(plans, now).map(({ id }) => id)).toEqual([
      'last week',
      'in 5 days',
      'in 60 days',
    ])
  })
})
