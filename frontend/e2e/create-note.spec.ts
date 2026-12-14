import { expect, test } from '@playwright/test'

test('preview does not save, save does', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('Connected')).toBeVisible()

  const text = `e2e ${Date.now()}`
  await page.getByLabel('Note').fill(text)

  await page.getByRole('button', { name: 'Preview' }).click()
  const result = page.getByRole('definition')
  await expect(page.getByText('Preview, not saved')).toBeVisible()
  await expect(result.filter({ hasText: 'None' })).toBeVisible()

  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByText('Saved', { exact: true })).toBeVisible()
  await expect(result.filter({ hasText: text })).toBeVisible()
})
