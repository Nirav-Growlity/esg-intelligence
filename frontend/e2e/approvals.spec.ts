import { expect as baseExpect, type Page, test } from '@playwright/test'

// Every dev-server request takes about two seconds on this machine, so screens settle slowly.
const expect = baseExpect.configure({ timeout: 45_000 })

// A seeded org admin whose org has Maker-Checker on, and a seeded Super Admin.
const orgEmail = process.env.E2E_EMAIL ?? ''
const orgPassword = process.env.E2E_PASSWORD ?? ''
const superEmail = process.env.E2E_SUPER_EMAIL ?? ''
const superPassword = process.env.E2E_SUPER_PASSWORD ?? ''

async function signIn(page: Page, email: string, password: string) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill(password)
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expect(page.getByText('Logged in successfully')).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
}

test.describe('org approvals', () => {
  test.skip(!orgEmail || !orgPassword, 'E2E_EMAIL and E2E_PASSWORD name a seeded org admin')

  test('the Sites page leads to the pending review list and the approval queue', async ({
    page,
  }) => {
    test.setTimeout(300_000)
    await signIn(page, orgEmail, orgPassword)

    await page.goto('/sites')
    await page.getByRole('link', { name: /^Pending Review \(\d+\)$/ }).click()
    await expect(page).toHaveURL(/\/approval\/pending-review\?tab=ghg/)
    await expect(page.getByText('GHG Emission - Pending Review')).toBeVisible()

    // A site the queue is opened without lands on the org's first site.
    await page.goto('/approval/ghg-emission')
    await expect(page).toHaveURL(/\/approval\/ghg-emission\/[^/?]+/)
    await expect(page.getByText('GHG Emission Approval')).toBeVisible()
    await expect(page.getByLabel('Scope')).toContainText('Scope 1')
    await expect(page.getByLabel('Approval Status')).toContainText('Under Review')

    // Rows waiting for review can be picked; approved rows cannot.
    const rows = page.getByRole('row').filter({ has: page.getByRole('checkbox') })
    if ((await rows.count()) > 0) {
      await page.getByLabel('Approval Status').click()
      await page.getByRole('option', { name: 'Accepted' }).click()
      for (const box of await page.getByRole('row').getByRole('checkbox').all()) {
        await expect(box).toBeDisabled()
      }
    }
  })
})

test.describe('staff approvals', () => {
  test.skip(
    !superEmail || !superPassword,
    'E2E_SUPER_EMAIL and E2E_SUPER_PASSWORD name a seeded Super Admin',
  )

  test('a Super Admin sees changes and access requests', async ({ page }) => {
    test.setTimeout(300_000)
    await signIn(page, superEmail, superPassword)

    // The dashboard links there too, beside the requests that wait.
    const sidebar = page.getByRole('navigation', { name: 'Main' })
    await sidebar.getByRole('link', { name: /^Approvals/ }).click()
    await expect(page).toHaveURL(/\/admin\/approvals/)
    const views = page.getByRole('group', { name: 'Requests' })
    await expect(views.getByRole('button', { name: /^Waiting/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await views.getByRole('button', { name: 'History' }).click()
    await expect(page).toHaveURL(/view=history/)

    // Mails and notifications sent before the two lists became one say `?tab=access`.
    await page.goto('/admin/approvals?tab=access')
    await expect(page.getByRole('combobox', { name: 'Type' })).toContainText('Access Requests')
  })
})
