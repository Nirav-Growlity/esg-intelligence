import { type Browser, expect as baseExpect, type Page, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { join } from 'node:path'

// Every dev-server request takes about two seconds on this machine, so screens settle slowly.
const expect = baseExpect.configure({ timeout: 45_000 })

// Two seeded active staff users with the Admin grants (frontend/e2e/seed-staff.py).
const password = process.env.E2E_STAFF_PASSWORD ?? ''
const maker = process.env.E2E_STAFF_A_EMAIL ?? ''
const checker = process.env.E2E_STAFF_B_EMAIL ?? ''
// Optional folder for screenshots of the draft panel (light and dark).
const shots = process.env.E2E_SHOTS_DIR ?? ''

test.skip(
  !password || !maker || !checker,
  'E2E_STAFF_PASSWORD, E2E_STAFF_A_EMAIL and E2E_STAFF_B_EMAIL name two seeded staff users',
)

// One DEFRA set; every run adds a published revision to it (a published set never changes).
const screen = '/admin/emission-factors?method=defra&question=Q1&year=2026'

async function signIn(page: Page, email: string) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill(password)
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expect(page.getByText('Logged in successfully')).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
}

async function open(page: Page) {
  await page.goto(screen)
  await expect(page.locator('#published-title')).toBeVisible()
  // The draft is fetched with the sets; wait until the page has settled on one or the other.
  await expect(
    page.getByRole('button', { name: 'New draft' }).or(page.locator('#draft-title')),
  ).toBeVisible()
}

/** A draft left by an earlier, failed run would block "New draft"; drop it first. */
async function discardOpenDraft(page: Page) {
  await open(page)
  if (!(await page.locator('#draft-title').isVisible())) return
  await page.getByRole('button', { name: 'Discard draft' }).click()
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
    await page.locator('#draft-title').scrollIntoViewIfNeeded()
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
    const published = a.page.locator('section[aria-labelledby="published-title"]')
    const revisionBefore = await revisionOf(published)

    // A starts a draft: an unscaled copy of the set in effect.
    await a.page.getByRole('button', { name: 'New draft' }).click()
    const dialog = a.page.getByRole('dialog')
    await dialog.getByRole('button', { name: '1.0' }).click()
    await dialog.getByRole('button', { name: 'Start draft' }).click()
    await expect(a.page.getByText(`Draft revision ${revisionBefore + 1} started`)).toBeVisible()

    const draft = a.page.locator('section[aria-labelledby="draft-title"]')
    await expect(draft.getByText(`Revision ${revisionBefore + 1}`)).toBeVisible()
    await expect(draft.getByText(`Contributors:`)).toBeVisible()

    // The first row of the table with a number in the Factor column.
    const draftRows = draft.locator('tbody tr')
    // The Factor column is last; the draft's cells are buttons, the published view's plain text.
    const factorButtons = (rows: ReturnType<Page['locator']>) => rows.locator('td:last-child')
    // Skeleton rows are rows too; wait for a real factor cell.
    await expect(factorButtons(draftRows).filter({ hasText: /\d/ }).first()).toBeVisible()
    const texts = await factorButtons(draftRows).allInnerTexts()
    const index = texts.findIndex((text) => /^[\d.,]+$/.test(text.trim()))
    expect(index, 'a row with a numeric factor').toBeGreaterThanOrEqual(0)
    const before = texts[index].trim()

    // A edits it inline; the server stores the digits as typed.
    const newValue = `${(Math.floor(Math.random() * 90000) + 10000) / 1000}`
    await factorButtons(draftRows).nth(index).click()
    const input = draft.getByRole('textbox', { name: /^Factor for / })
    await input.fill(newValue)
    await input.press('Enter')
    await expect(a.page.getByText('Factor value updated')).toBeVisible()
    // The cell leaves edit mode once the rows are refetched.
    const cell = factorButtons(draftRows).nth(index)
    await expect(cell.getByRole('button')).toBeVisible()
    const after = (await cell.innerText()).trim()
    expect(after).toMatch(/\d/)
    expect(after).not.toBe(before)

    // A is a contributor: the server would refuse, and the button says so.
    await expect(draft.getByRole('button', { name: 'Approve' })).toBeDisabled()
    await shoot(a.page, 'draft-factors')

    await draft.getByRole('tab', { name: 'Changes' }).click()
    await expect(draft.getByText('1 changed').first()).toBeVisible()
    await expect(draft.getByRole('table')).toBeVisible()
    await shoot(a.page, 'draft-changes')

    // B opens the same screen: the draft is there, B did not touch it, so B may approve.
    await open(b.page)
    const bDraft = b.page.locator('section[aria-labelledby="draft-title"]')
    await expect(bDraft.getByRole('button', { name: 'Approve' })).toBeEnabled()
    await bDraft.getByRole('button', { name: 'Approve' }).click()
    await expect(b.page.getByText('Draft approved')).toBeVisible()
    await expect(bDraft.getByText('Approved', { exact: true })).toBeVisible()
    // B's approval does not make B a contributor to the factors; publishing is B's too.
    await bDraft.getByRole('button', { name: 'Publish' }).click()
    const confirm = b.page.getByRole('alertdialog')
    await expect(confirm.getByText(`Publish Q1 2026 revision ${revisionBefore + 1}?`)).toBeVisible()
    await confirm.getByRole('button', { name: 'Publish' }).click()
    await expect(b.page.getByText('Factors published')).toBeVisible()

    // The draft is gone; the published view shows the new value and the new revision.
    await expect(b.page.locator('#draft-title')).toHaveCount(0)
    const bPublished = b.page.locator('section[aria-labelledby="published-title"]')
    await expect(bPublished.getByText(`Revision ${revisionBefore + 1}`)).toBeVisible()
    await expect(bPublished.getByText(/^Published .* by E2E Staff B$/)).toBeVisible()
    const publishedRows = factorButtons(bPublished.locator('tbody tr'))
    await expect(publishedRows.nth(index)).toHaveText(after)

    // A sees the same after a reload, and may start the next draft.
    await open(a.page)
    await expect(a.page.locator('#draft-title')).toHaveCount(0)
    await expect(a.page.getByRole('button', { name: 'New draft' })).toBeVisible()
    await expect(
      a.page
        .locator('section[aria-labelledby="published-title"]')
        .getByText(`Revision ${revisionBefore + 1}`),
    ).toBeVisible()
  } finally {
    // Leave no open draft behind, so the spec can run again.
    await discardOpenDraft(a.page).catch(() => undefined)
    await a.context.close()
    await b.context.close()
  }
})
