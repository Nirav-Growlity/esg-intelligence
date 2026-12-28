import { type Browser, expect as baseExpect, type Page, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { join } from 'node:path'

// Every dev-server request takes about two seconds on this machine, so screens settle slowly.
const expect = baseExpect.configure({ timeout: 45_000 })

// Two seeded active staff users with the Admin grants (frontend/e2e/seed-staff.py).
const password = process.env.E2E_STAFF_PASSWORD ?? ''
const maker = process.env.E2E_STAFF_A_EMAIL ?? ''
const checker = process.env.E2E_STAFF_B_EMAIL ?? ''
// Optional folder for screenshots of the draft's steps (light and dark).
const shots = process.env.E2E_SHOTS_DIR ?? ''

test.skip(
  !password || !maker || !checker,
  'E2E_STAFF_PASSWORD, E2E_STAFF_A_EMAIL and E2E_STAFF_B_EMAIL name two seeded staff users',
)

// One DEFRA set; every run adds a published revision to it (a published set never changes).
const question = '/admin/emission-factors/Q1?method=defra&year=2026'
// What links from before each question had a page of its own say.
const oldLink = '/admin/emission-factors?method=defra&question=Q1&year=2026'

const publishedOn = (page: Page) => page.getByRole('region', { name: 'Published' })
const draftOn = (page: Page) => page.getByRole('region', { name: 'Draft', exact: true })
const barOn = (page: Page) => page.getByRole('region', { name: 'Draft actions' })
const stepOn = (page: Page) => page.getByRole('navigation', { name: 'Steps' })

async function signIn(page: Page, email: string) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill(password)
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expect(page.getByText('Logged in successfully')).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
}

async function open(page: Page, url = question) {
  await page.goto(url)
  await expect(publishedOn(page)).toBeVisible()
  // The draft is fetched with the sets; wait until the page has settled on one or the other.
  await expect(page.getByRole('button', { name: 'New draft' }).or(draftOn(page))).toBeVisible()
}

/** A draft left by an earlier, failed run would block "New draft"; drop it first. */
async function discardOpenDraft(page: Page) {
  await open(page)
  if (!(await draftOn(page).isVisible())) return
  await draftOn(page).getByRole('link', { name: 'Continue' }).click()
  await barOn(page).getByRole('button', { name: 'Discard draft' }).click()
  await page.getByRole('alertdialog').getByRole('button', { name: 'Discard draft' }).click()
  await expect(page.getByText('Draft discarded')).toBeVisible()
  await expect(page.getByRole('button', { name: 'New draft' })).toBeVisible()
}

async function revisionOf(section: ReturnType<Page['locator']>) {
  const text = await section
    .getByText(/^Revision \d+$/)
    .first()
    .innerText()
  return Number(/\d+/.exec(text)?.[0])
}

async function shoot(page: Page, name: string) {
  if (!shots) return
  mkdirSync(shots, { recursive: true })
  for (const scheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme: scheme })
    // The theme store follows the media query listener; give it a frame.
    await page.waitForTimeout(200)
    await page.screenshot({ path: join(shots, `${name}-${scheme}.png`), fullPage: false })
  }
  await page.emulateMedia({ colorScheme: 'light' })
}

async function signedInPage(browser: Browser, email: string) {
  const context = await browser.newContext({ colorScheme: 'light' })
  const page = await context.newPage()
  await signIn(page, email)
  return { context, page }
}

test('a factor set is published only through a second staff member', async ({ browser }) => {
  test.setTimeout(480_000)
  const a = await signedInPage(browser, maker)
  const b = await signedInPage(browser, checker)
  try {
    await discardOpenDraft(a.page)
    await open(a.page, oldLink)
    await expect(a.page).toHaveURL(/\/emission-factors\/Q1\?/)
    const revisionBefore = await revisionOf(publishedOn(a.page))
    const revision = revisionBefore + 1

    // A starts a draft, an unscaled copy of the set in effect, and lands on its first step.
    await a.page.getByRole('button', { name: 'New draft' }).click()
    const dialog = a.page.getByRole('dialog')
    await dialog.getByRole('button', { name: '1.0' }).click()
    await dialog.getByRole('button', { name: 'Start draft' }).click()
    await expect(a.page.getByText(`Draft revision ${revision} started`)).toBeVisible()
    await expect(a.page).toHaveURL(/\/emission-factors\/Q1\/edit/)
    await expect(a.page.getByRole('heading', { level: 1 })).toHaveText(
      `Q1 2026 revision ${revision}`,
    )
    await expect(a.page.getByText('Contributors:')).toBeVisible()

    // The Factor column is last; the draft's cells are buttons, the published view's plain text.
    const factorCells = (page: Page) => page.locator('tbody tr td:last-child')
    // Skeleton rows are rows too; wait for a real factor cell.
    await expect(factorCells(a.page).filter({ hasText: /\d/ }).first()).toBeVisible()
    const texts = await factorCells(a.page).allInnerTexts()
    const index = texts.findIndex((text) => /^[\d.,]+$/.test(text.trim()))
    expect(index, 'a row with a numeric factor').toBeGreaterThanOrEqual(0)
    const before = texts[index].trim()

    // A edits it inline; the server stores the digits as typed.
    const newValue = `${(Math.floor(Math.random() * 90000) + 10000) / 1000}`
    await factorCells(a.page).nth(index).getByRole('button').click()
    const input = a.page.getByRole('textbox', { name: /^Factor for / })
    await input.fill(newValue)
    await input.press('Enter')
    await expect(a.page.getByText('Factor value updated')).toBeVisible()
    // The cell leaves edit mode once the rows are refetched.
    const cell = factorCells(a.page).nth(index)
    await expect(cell.getByRole('button')).toBeVisible()
    const after = (await cell.innerText()).trim()
    expect(after).toMatch(/\d/)
    expect(after).not.toBe(before)
    await shoot(a.page, 'draft-edit')

    // A is a contributor: the server would refuse, and the second step says so.
    await barOn(a.page).getByRole('link', { name: 'Check changes' }).click()
    await expect(a.page.getByText('1 changed').first()).toBeVisible()
    await expect(barOn(a.page).getByRole('button', { name: 'Approve' })).toBeDisabled()
    await expect(barOn(a.page).getByText('You worked on this draft')).toBeVisible()
    await expect(stepOn(a.page).getByRole('link', { name: 'Publish' })).toHaveCount(0)
    await shoot(a.page, 'draft-check')

    // B finds the draft on the overview. B did not touch it, so B may approve and publish.
    await b.page.goto('/admin/emission-factors')
    await b.page
      .getByRole('link', { name: new RegExp(`Q1\\b.*2026`) })
      .first()
      .click()
    await stepOn(b.page).getByRole('link', { name: 'Check and approve' }).click()
    await barOn(b.page).getByRole('button', { name: 'Approve' }).click()
    await expect(b.page.getByText('Draft approved')).toBeVisible()
    await expect(b.page).toHaveURL(/\/emission-factors\/Q1\/publish/)
    await shoot(b.page, 'draft-publish')
    await barOn(b.page).getByRole('button', { name: 'Publish' }).click()
    const confirm = b.page.getByRole('alertdialog')
    await expect(confirm.getByText(`Publish Q1 2026 revision ${revision}?`)).toBeVisible()
    await confirm.getByRole('button', { name: 'Publish' }).click()
    await expect(b.page.getByText('Factors published')).toBeVisible()

    // The draft is gone; the question's page shows the new value and the new revision.
    await expect(b.page).toHaveURL(/\/emission-factors\/Q1\?/)
    await expect(draftOn(b.page)).toHaveCount(0)
    await expect(publishedOn(b.page).getByText(`Revision ${revision}`)).toBeVisible()
    await expect(publishedOn(b.page).getByText(/^Published .* by E2E Staff B$/)).toBeVisible()
    await expect(factorCells(b.page).nth(index)).toHaveText(after)

    // A sees the same after a reload, and may start the next draft.
    await open(a.page)
    await expect(draftOn(a.page)).toHaveCount(0)
    await expect(a.page.getByRole('button', { name: 'New draft' })).toBeVisible()
    await expect(publishedOn(a.page).getByText(`Revision ${revision}`)).toBeVisible()
  } finally {
    // Leave no open draft behind, so the spec can run again.
    await discardOpenDraft(a.page).catch(() => undefined)
    await a.context.close()
    await b.context.close()
  }
})
