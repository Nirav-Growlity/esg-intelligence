import { expect as baseExpect, type Page, test } from '@playwright/test'

// Every dev-server request takes about two seconds on this machine, so screens settle slowly.
const expect = baseExpect.configure({ timeout: 45_000 })

// The M5 to M7 screens at phone width: nothing makes the page scroll sideways (wide tables
// scroll inside their own box). Same seeded users as approvals.spec.ts.
const orgEmail = process.env.E2E_EMAIL ?? ''
const orgPassword = process.env.E2E_PASSWORD ?? ''
const superEmail = process.env.E2E_SUPER_EMAIL ?? ''
const superPassword = process.env.E2E_SUPER_PASSWORD ?? ''

test.use({ viewport: { width: 390, height: 844 } })

async function signIn(page: Page, email: string, password: string) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill(password)
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expect(page.getByText('Logged in successfully')).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
}

async function expectNoSidewaysScroll(page: Page, path: string, ready: string | RegExp) {
  await page.goto(path)
  await expect(page.getByText(ready).first()).toBeVisible()
  await page.waitForLoadState('networkidle')
  // A string, as the e2e TypeScript config has no DOM types.
  const scrollWidth = await page.evaluate<number>('document.documentElement.scrollWidth')
  expect(scrollWidth, path).toBeLessThanOrEqual(page.viewportSize()?.width ?? 0)
}

/** Last month, so the period is always open for entries. */
function pastMonth() {
  const now = new Date()
  const date = new Date(now.getFullYear(), now.getMonth() - 1, 1)
  return `month=${date.getMonth() + 1}&year=${date.getFullYear()}`
}

test('org admin screens fit a phone', async ({ page }) => {
  test.skip(!orgEmail || !orgPassword, 'E2E_EMAIL and E2E_PASSWORD name a seeded org admin')
  test.setTimeout(300_000)
  await signIn(page, orgEmail, orgPassword)
  const period = pastMonth()
  const sites = await page.request.get(`/api/v1/sites/list?${period}`)
  const site = ((await sites.json()) as { items: { id: string }[] }).items[0].id

  const screens: [string, string | RegExp][] = [
    [`/ghg-emission/${site}/scope-1/stationary-combustion?${period}`, 'Stationary Combustion'],
    [
      `/ghg-emission/${site}/scope-3/purchased-goods-services/average-data-method?${period}`,
      'Category 1: Purchased Goods & Services',
    ],
    ['/approval/pending-review?tab=ghg', 'GHG Emission - Pending Review'],
    [`/approval/ghg-emission/${site}`, 'GHG Emission Approval'],
    ['/ghg-emission/dashboard/allsites', 'GHG Dashboard'],
    [`/ghg-emission/dashboard/${site}`, 'Site intensity'],
    ['/intensity-metrics', 'Intensity Metrics'],
    [`/ghg-emission/${site}/operating-figures`, 'Operating figures'],
    [`/ghg-emission/${site}/calorific-values`, 'Calorific values'],
    [`/ghg-emission/${site}/scope-1/summary?${period}`, 'Scope 1 Emission Source Inventory'],
    [`/ghg-emission/${site}/scope-3-ghg/summary?${period}`, 'Emissions by Category'],
    [`/ghg-emission/${site}/energy?${period}`, 'Energy Analytics'],
    [`/ghg-emission/${site}/summary?${period}`, 'Site Emission Summary'],
  ]
  for (const [path, ready] of screens) await expectNoSidewaysScroll(page, path, ready)
})

test('Super Admin approval screens fit a phone', async ({ page }) => {
  test.skip(
    !superEmail || !superPassword,
    'E2E_SUPER_EMAIL and E2E_SUPER_PASSWORD name a seeded Super Admin',
  )
  test.setTimeout(300_000)
  await signIn(page, superEmail, superPassword)
  await expectNoSidewaysScroll(page, '/admin/approvals', 'Requested by')
  await expectNoSidewaysScroll(page, '/admin/approvals?tab=access', 'Requested By')
  await expectNoSidewaysScroll(page, '/admin/access-requests', 'Requested By')
})
