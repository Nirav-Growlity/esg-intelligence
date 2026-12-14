import { expect, type Page, test } from '@playwright/test'

// A seeded, active user (see frontend/AGENTS.md, "Browser tests"). Mail is read from Mailpit.
const email = process.env.E2E_EMAIL ?? ''
const password = process.env.E2E_PASSWORD ?? ''
const mailpit = process.env.E2E_MAILPIT_URL ?? 'http://localhost:8025'

test.skip(!email || !password, 'E2E_EMAIL and E2E_PASSWORD name a seeded user')

interface MailSummary {
  ID: string
  Created: string
  Subject: string
}

async function latestCode(page: Page, since: Date): Promise<string> {
  const query = encodeURIComponent(`to:"${email}" subject:"Your sign-in code"`)
  let code = ''
  await expect
    .poll(
      async () => {
        const list = await page.request.get(`${mailpit}/api/v1/search?query=${query}`)
        const { messages } = (await list.json()) as { messages: MailSummary[] }
        const fresh = messages.find((m) => new Date(m.Created) >= since)
        if (!fresh) return ''
        const message = await page.request.get(`${mailpit}/api/v1/message/${fresh.ID}`)
        const { Text } = (await message.json()) as { Text: string }
        code = /\b(\d{6})\b/.exec(Text)?.[1] ?? ''
        return code
      },
      { timeout: 15_000 },
    )
    .not.toBe('')
  return code
}

async function expectSignedIn(page: Page) {
  await expect(page.getByText('Logged in successfully')).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
  await expect(page.getByRole('button', { name: 'Account menu' })).toBeVisible()
}

test.beforeEach(async ({ page }) => {
  await page.goto('/login')
})

test('signs in with email and password', async ({ page }) => {
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill(password)
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expectSignedIn(page)
})

test('refuses a wrong password', async ({ page }) => {
  await page.getByLabel('Email').fill(email)
  await page.getByRole('textbox', { name: 'Password' }).fill('Wrong-password-1')
  await page.getByRole('button', { name: 'Sign In' }).click()
  await expect(page.getByText('Invalid email or password')).toBeVisible()
  await expect(page).toHaveURL(/\/login/)
})

test('signs in with a code sent by email', async ({ page }) => {
  await page.getByRole('tab', { name: 'Email code' }).click()
  await expect(page).toHaveURL(/tab=code/)
  const panel = page.getByRole('tabpanel', { name: 'Email code' })
  const since = new Date(Date.now() - 1000)
  await panel.getByLabel('Email').fill(email)
  await panel.getByRole('button', { name: 'Send code' }).click()
  await expect(page.getByText(`Code sent to ${email}`)).toBeVisible()

  const code = await latestCode(page, since)
  // The form submits by itself once six digits are in.
  await page.getByLabel('6-digit code').fill(code)
  await expectSignedIn(page)
})
