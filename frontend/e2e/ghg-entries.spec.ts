import { expect as baseExpect, type Page, test } from '@playwright/test'

// Every dev-server request takes about two seconds on this machine, so screens settle slowly.
const expect = baseExpect.configure({ timeout: 45_000 })

// A seeded org admin with at least one site and Scope 1 enabled; an admin's entries are
// approved on save, so the row can be deleted again (a reviewer's would wait for approval).
const email = process.env.E2E_EMAIL ?? ''
const password = process.env.E2E_PASSWORD ?? ''
const PDF = Buffer.from('%PDF-1.7\n%e2e evidence\n')

test.skip(!email || !password, 'E2E_EMAIL and E2E_PASSWORD name a seeded org admin')

async function signIn(page: Page) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill(password)
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expect(page.getByText('Logged in successfully')).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
}

/** Last month, so the period is always open for entries. */
function pastMonth() {
  const now = new Date()
  const date = new Date(now.getFullYear(), now.getMonth() - 1, 1)
  return { month: String(date.getMonth() + 1), year: String(date.getFullYear()) }
}

test('a Q1 entry is saved, listed with its emission and deleted', async ({ page }) => {
  test.setTimeout(300_000)
  await signIn(page)

  // The site list's Calculate action (or the single-site redirect) opens Scope 1's first question.
  const { month, year } = pastMonth()
  await page.goto(`/sites?month=${month}&year=${year}`)
  const calculate = page.getByRole('link', { name: 'Calculate' }).first()
  await expect(calculate.or(page.getByText('Stationary Combustion').first())).toBeVisible()
  if (await calculate.isVisible()) await calculate.click()
  await expect(page).toHaveURL(/\/ghg-emission\/[^/]+\/scope-1\/stationary-combustion/)
  // The router writes string search values JSON-quoted (%22).
  await expect(page).toHaveURL(new RegExp(`month=(%22)?${month}(%22)?&year=(%22)?${year}(%22)?`))
  await expect(
    page.getByText('GHG Inventory of Direct Emissions from Stationary Combustion'),
  ).toBeVisible()

  // A remark only this run writes picks its row out of whatever the month already holds.
  const remark = `e2e-${Date.now()}`
  await page.getByLabel('Type').click()
  await page.getByRole('option').first().click()
  const unit = page.getByLabel('Unit of Measurement')
  await expect(unit).toBeEnabled()
  // A single unit is picked by the form itself; otherwise take the first.
  if (/^Select|^$/.test((await unit.innerText()).trim())) {
    await unit.click()
    await page.getByRole('option').first().click()
  }
  await page.getByLabel('Consumption').fill('100')
  await page.getByLabel('Remarks').fill(remark)
  // The Supporting Document goes straight to storage on a signed link, then rides with the save.
  await page
    .locator('input[type=file]')
    .setInputFiles({ name: 'Fuel bill.pdf', mimeType: 'application/pdf', buffer: PDF })
  await expect(page.getByText('Selected:')).toBeVisible()
  // The dry-run preview shows the emission before anything is saved.
  await expect(page.locator('output', { hasText: 'Emission' })).toContainText(/\d/)
  await page.getByRole('button', { name: 'Save', exact: true }).click()
  await expect(page.getByText('Saved successfully')).toBeVisible()

  const row = page.getByRole('row').filter({ hasText: remark })
  await expect(row).toBeVisible()
  // The emission column holds a number once the server has calculated it.
  const emission = row.getByRole('cell').nth(-4)
  await expect(emission).toHaveText(/^\d[\d,]*(\.\d+)?$/)
  await expect(page.getByText(/^Emission From Stationary Combustion$/)).toBeVisible()

  // The row downloads the stored file under the name it was picked with.
  const download = page.waitForEvent('download')
  await row.getByRole('link', { name: 'Download Fuel bill.pdf' }).click()
  expect((await download).suggestedFilename()).toBe('Fuel bill.pdf')

  await row.getByRole('button', { name: 'Delete' }).click()
  await page.getByRole('alertdialog').getByRole('button', { name: 'Delete' }).click()
  await expect(page.getByText('Assessment deleted successfully')).toBeVisible()
  await expect(row).toHaveCount(0)
})
