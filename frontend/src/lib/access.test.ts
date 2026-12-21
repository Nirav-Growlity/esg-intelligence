import type { SessionOut } from '@/api/generated/model'

import {
  adminGate,
  canReadOrgAudit,
  DASHBOARD_HOME,
  effectiveState,
  firstAdminPath,
  landingFor,
  ORG_HOME,
  orgGate,
  orgHome,
  showsGhgDashboard,
} from './access'

const ORG = {
  id: 'o1',
  orgCode: 'ACME01',
  companyName: 'Acme',
  subscription: 'pro',
  measurementYear: 'Calendar Year',
  scope3Selection: 'both',
  makerCheckerEnabled: false,
  expiryDate: '2027-03-31',
}

function session(overrides: Partial<SessionOut> & { role?: string; platformRole?: string } = {}) {
  const { role = 'org_admin', platformRole = '', ...rest } = overrides
  return {
    user: {
      id: 'u1',
      name: 'Asha',
      email: 'asha@acme.test',
      mobile: '',
      designation: '',
      role,
      platformRole,
    },
    org: ORG,
    staff: null,
    impersonation: null,
    siteGate: 'ok',
    ...rest,
  } satisfies SessionOut
}

const GHG_ON = { ghg: 'enabled' }
const DASHBOARDS_ON = { dashboards: 'enabled', 'dashboards.ghg': 'enabled' }

describe('effectiveState', () => {
  it('is enabled only when every level of the path is enabled', () => {
    expect(effectiveState({ ghg: 'enabled', 'ghg.scope1': 'enabled' }, 'ghg.scope1')).toBe(
      'enabled',
    )
  })

  it('lets a hidden or locked parent win over an enabled child', () => {
    expect(effectiveState({ ghg: 'hidden', 'ghg.scope1': 'enabled' }, 'ghg.scope1')).toBe('hidden')
    expect(effectiveState({ ghg: 'locked', 'ghg.scope1': 'enabled' }, 'ghg.scope1')).toBe('locked')
  })

  it('treats a missing key as hidden', () => {
    expect(effectiveState({}, 'theme_switch')).toBe('hidden')
  })
})

describe('landingFor', () => {
  it('sends a visitor to sign in', () => {
    expect(landingFor(null, null)).toBe('/login')
  })

  it('sends Super Admin and Admin to the admin panel, even with an org', () => {
    const staff = { role: 'super_admin', grants: [] }
    expect(landingFor(session({ platformRole: 'super_admin', staff }), GHG_ON)).toBe('/admin')
    expect(landingFor(session({ platformRole: 'admin', staff, org: null }), null)).toBe('/admin')
  })

  it('asks staff who also belong to an org where to go, unless they chose the org', () => {
    const s = session({ platformRole: 'admin_user', staff: { role: 'admin_user', grants: [] } })
    expect(landingFor(s, GHG_ON)).toBe('/choose-panel')
    expect(landingFor(s, GHG_ON, 'org')).toBe(ORG_HOME)
  })

  it('sends staff without an org to the admin panel', () => {
    const s = session({ platformRole: 'admin_user', org: null, staff: { role: 'x', grants: [] } })
    expect(landingFor(s, null)).toBe('/admin')
  })

  it('ends login as when it reaches the root', () => {
    expect(landingFor(session({ impersonation: { byName: 'S', byEmail: 's@g' } }), GHG_ON)).toBe(
      'stop-login-as',
    )
  })

  it('opens the org when GHG is enabled for it, else the unavailable page', () => {
    expect(landingFor(session(), GHG_ON)).toBe(ORG_HOME)
    expect(landingFor(session(), { ghg: 'locked' })).toBe('/feature-unavailable')
  })

  it('opens the GHG dashboard when the org has it, as today', () => {
    expect(landingFor(session({ role: 'user' }), { ...GHG_ON, ...DASHBOARDS_ON })).toBe(
      DASHBOARD_HOME,
    )
    expect(landingFor(session(), { ghg: 'locked', ...DASHBOARDS_ON })).toBe('/feature-unavailable')
  })

  it('sends a client the site gate stops to its page first', () => {
    expect(landingFor(session({ role: 'user', siteGate: 'no_assign' }), GHG_ON)).toBe('/no-assign')
    expect(landingFor(session({ role: 'user', siteGate: 'site_locked' }), GHG_ON)).toBe(
      '/site-locked',
    )
    expect(landingFor(session({ siteGate: 'lock_sites' }), { ghg: 'locked' })).toBe('/lock-sites')
  })
})

describe('orgHome', () => {
  it('is the GHG dashboard only when both its keys are on, else the site list', () => {
    expect(orgHome({ ...GHG_ON, ...DASHBOARDS_ON })).toBe('/ghg-emission/dashboard/allsites')
    expect(orgHome(GHG_ON)).toBe('/sites')
    expect(orgHome({ ...GHG_ON, dashboards: 'enabled', 'dashboards.ghg': 'locked' })).toBe('/sites')
    expect(orgHome({ ...GHG_ON, dashboards: 'hidden', 'dashboards.ghg': 'enabled' })).toBe('/sites')
    expect(showsGhgDashboard({ ghg: 'hidden', ...DASHBOARDS_ON })).toBe(false)
  })
})

describe('adminGate', () => {
  it('admits staff and turns everyone else away', () => {
    expect(adminGate(null)).toBe('/login')
    expect(adminGate(session())).toBe('/')
    expect(adminGate(session({ staff: { role: 'admin', grants: [] } }))).toBe('ok')
  })

  it('ends login as before entering the admin panel', () => {
    expect(adminGate(session({ impersonation: { byName: 'S', byEmail: 's@g' } }))).toBe(
      'stop-login-as',
    )
  })
})

describe('orgGate', () => {
  it('admits members of an org', () => {
    expect(orgGate(session({ role: 'user' }))).toBe('ok')
    expect(orgGate(session({ platformRole: 'admin_user', staff: { role: 'x', grants: [] } }))).toBe(
      'ok',
    )
  })

  it('turns away visitors, people without an org and the raw admin roles', () => {
    expect(orgGate(null)).toBe('/login')
    expect(orgGate(session({ org: null }))).toBe('/')
    expect(orgGate(session({ platformRole: 'admin', staff: { role: 'admin', grants: [] } }))).toBe(
      '/',
    )
  })

  it('admits a staff member logged in as the org', () => {
    const s = session({ impersonation: { byName: 'S', byEmail: 's@g' } })
    expect(orgGate(s)).toBe('ok')
  })

  it('keeps a client the site gate stops out of every org page', () => {
    expect(orgGate(session({ siteGate: 'lock_sites' }))).toBe('/lock-sites')
    expect(orgGate(session({ role: 'manager', siteGate: 'site_locked' }))).toBe('/site-locked')
    expect(orgGate(session({ role: 'manager', siteGate: 'no_assign' }))).toBe('/no-assign')
    expect(orgGate(session({ siteGate: 'ok' }))).toBe('ok')
  })
})

describe('firstAdminPath', () => {
  it('opens the first section the grants allow', () => {
    expect(firstAdminPath(['users.view', 'admin_logs.view'])).toBe('/admin/user')
    expect(firstAdminPath(['organizations.view', 'users.view'])).toBe('/admin/organization')
  })

  it('opens the dashboard for staff who may see it', () => {
    expect(firstAdminPath(['users.view', 'dashboard.view'])).toBe('/admin/dashboard')
  })

  it('shows access denied when no section is allowed', () => {
    expect(firstAdminPath(['organizations.context_switch'])).toBe('/admin/access-denied')
  })
})

describe('canReadOrgAudit', () => {
  it('is for org admins and owners only', () => {
    expect(['org_admin', 'owner', 'manager', 'user'].map(canReadOrgAudit)).toEqual([
      true,
      true,
      false,
      false,
    ])
  })
})
