import { expect as baseExpect, test } from '@playwright/test'

// Every dev-server request takes about two seconds on this machine, so screens settle slowly.
const expect = baseExpect.configure({ timeout: 45_000 })

// A seeded user (seed-org-admin.py) with one pending proposal (seed-agent-proposal.py), whose
// printed summary is E2E_PROPOSAL. Rejecting it saves nothing, so the run leaves no entry.
const email = process.env.E2E_EMAIL ?? ''
const password = process.env.E2E_PASSWORD ?? ''
const proposal = process.env.E2E_PROPOSAL ?? ''

test.skip(
  !email || !password || !proposal,
  'E2E_EMAIL, E2E_PASSWORD and E2E_PROPOSAL name a seeded user and their proposal',
)

test('a pending agent proposal is listed and rejected', async ({ page }) => {
  test.setTimeout(180_000)
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill(password)
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expect(page).not.toHaveURL(/\/login/)

  await page.getByRole('link', { name: 'Agent proposals' }).click()
  await expect(page).toHaveURL(/\/agent-proposals/)
  const row = page.getByRole('row').filter({ has: page.getByLabel(`Select ${proposal}`) })
  await expect(row).toContainText('Skip question')
  await expect(row).toContainText('E2E Agent')

  await row.getByRole('button', { name: 'Reject' }).click()
  await expect(page.getByText('1 proposal rejected')).toBeVisible()
  await expect(row).toHaveCount(0)

  await page.getByRole('tab', { name: 'Rejected' }).click()
  await expect(page.getByRole('row').filter({ hasText: 'E2E Agent' }).first()).toContainText(
    'Rejected',
  )
})
