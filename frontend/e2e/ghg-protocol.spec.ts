import { expect as baseExpect, type Page, test } from '@playwright/test'

// Every dev-server request takes about two seconds on this machine, so screens settle slowly.
const expect = baseExpect.configure({ timeout: 45_000 })

// A seeded org admin with at least one site, Scope 3 GHG Protocol enabled and a published GHG
// Protocol factor set for last month's year; an admin's entries are approved on save, so the
// row can be deleted again.
const email = process.env.E2E_EMAIL ?? ''
const password = process.env.E2E_PASSWORD ?? ''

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

/** Picks the first option of a select or searchable list unless the form already picked its
 * only one. By role: a required field's label text ends in a hidden asterisk. */
async function pickFirst(page: Page, label: string) {
  const select = page.getByRole('combobox', { name: label, exact: true })
  await expect(select).toBeEnabled()
  const searchable = (await select.getAttribute('aria-autocomplete')) !== null
  const shown = searchable ? await select.inputValue() : await select.innerText()
  if (/^Select|^$/.test(shown.trim())) {
    await select.click()
    await page.getByRole('option').first().click()
  }
}

test('a C1 average-data entry is saved, listed with its emission and deleted', async ({ page }) => {
  test.setTimeout(300_000)
  await signIn(page)
  const { month, year } = pastMonth()

  // A category slug under scope-3-ghg opens its first methodology on the methodology route.
  const sites = await page.request.get(`/api/v1/sites/list?month=${month}&year=${year}`)
  const siteId = ((await sites.json()) as { items: { id: string }[] }).items[0].id
  await page.goto(
    `/ghg-emission/${siteId}/scope-3-ghg/purchased-goods-services?month=${month}&year=${year}`,
  )
  await expect(page).toHaveURL(
    new RegExp(`/ghg-emission/${siteId}/scope-3/purchased-goods-services/average-data-method`),
  )
  await expect(page.getByRole('tab', { name: /GHG Protocol/ })).toHaveAttribute(
    'aria-selected',
    'true',
  )
  // The methodology is chosen by the page, so its select is not shown.
  await expect(page.getByLabel('Select Methodology')).toHaveCount(0)

  const remark = `e2e-${Date.now()}`
  await pickFirst(page, 'Type of Goods')
  await pickFirst(page, 'Loop')
  await pickFirst(page, 'Unit of Measurement')
  await page.getByLabel('Consumption').fill('100')
  await page.getByLabel('Remarks').fill(remark)
  await expect(page.locator('output', { hasText: 'Emission' })).toContainText(/\d/)
  await page.getByRole('button', { name: 'Save', exact: true }).click()
  await expect(page.getByText('Saved successfully')).toBeVisible()

  const row = page.getByRole('row').filter({ hasText: remark })
  await expect(row).toBeVisible()
  // The emission column, before Supporting Document, Remarks and Actions.
  await expect(row.getByRole('cell').nth(-4)).toHaveText(/^\d[\d,]*(\.\d+)?$/)
  await expect(
    page.getByText(/^Emission From Category 1: Purchased Goods & Services$/),
  ).toBeVisible()

  // Next walks to the category's next methodology.
  await page.getByRole('link', { name: 'Next question' }).click()
  await expect(page).toHaveURL(/\/purchased-goods-services\/spend-based-method/)
  await expect(row).toHaveCount(0)
  await page.getByRole('link', { name: 'Previous question' }).click()
  await expect(page).toHaveURL(/\/purchased-goods-services\/average-data-method/)

  await row.getByRole('button', { name: 'Delete' }).click()
  await page.getByRole('alertdialog').getByRole('button', { name: 'Delete' }).click()
  await expect(page.getByText('Assessment deleted successfully')).toBeVisible()
  await expect(row).toHaveCount(0)
})
