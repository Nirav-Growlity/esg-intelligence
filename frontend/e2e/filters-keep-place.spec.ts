import { expect as baseExpect, type Locator, type Page, test } from '@playwright/test'

// Every dev-server request takes about two seconds on this machine, so screens settle slowly.
const expect = baseExpect.configure({ timeout: 45_000 })

// The filters live in the address, and choosing one halfway down a page leaves the page where it
// is. Same seeded user as phone-width.spec.ts.
const email = process.env.E2E_EMAIL ?? ''
const password = process.env.E2E_PASSWORD ?? ''

// Low enough that every page below has somewhere to scroll.
test.use({ viewport: { width: 1280, height: 600 } })

// A string, as the e2e TypeScript config has no DOM types.
const scrollTop = (page: Page) => page.evaluate<number>('Math.round(scrollY)')

/** Where the page is once the new view stands. The router moves the page after it has drawn, which
 * nothing on the page tells, so this waits it out. */
async function settledScrollTop(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.waitForTimeout(1500)
  return scrollTop(page)
}

/** The bare mouse: Playwright's own click scrolls the page when something moves or covers the
 * target, and the scroll position is what is measured here. */
async function press(page: Page, target: Locator) {
  await expect(target).toBeVisible()
  const box = await target.boundingBox()
  if (!box) throw new Error('nothing to press')
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2)
}

test('choosing a filter keeps the page where it is', async ({ page }) => {
  test.skip(!email || !password, 'E2E_EMAIL and E2E_PASSWORD name a seeded org admin')
  test.setTimeout(300_000)
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill(password)
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expect(page).not.toHaveURL(/\/login/)
  const sites = await page.request.get('/api/v1/sites/list?month=1&year=2026')
  const site = ((await sites.json()) as { items: { id: string }[] }).items[0].id

  await test.step('the Scope 1 chart of the dashboard', async () => {
    await page.goto('/ghg-emission/dashboard/allsites')
    const view = page
      .locator('[data-slot=card]')
      .filter({ has: page.getByText('Scope 1', { exact: true }) })
      .getByRole('combobox')
      .first()
    await view.scrollIntoViewIfNeeded()
    await page.waitForLoadState('networkidle')
    const before = await scrollTop(page)
    expect(before).toBeGreaterThan(0)
    await press(page, view)
    await press(page, page.getByRole('option', { name: 'Breakdown (All)' }))
    await expect(page).toHaveURL(/scope1ViewMode=breakdown/)
    expect(await settledScrollTop(page)).toBe(before)
  })

  await test.step('the period of a scope summary', async () => {
    await page.goto(`/ghg-emission/${site}/scope-1/summary?year=2026&entryMonth=1&entryYear=2026`)
    await expect(page.getByText('Scope 1 Emission Source Inventory')).toBeVisible()
    await page.waitForLoadState('networkidle')
    await page.evaluate('scrollTo(0, 40)')
    await press(page, page.getByRole('button', { name: /Reporting Year/ }))
    await press(page, page.getByRole('button', { name: '2025', exact: true }))
    await expect(page).toHaveURL(/year=(%22)?2025/)
    expect(await settledScrollTop(page)).toBe(40)
  })
})
