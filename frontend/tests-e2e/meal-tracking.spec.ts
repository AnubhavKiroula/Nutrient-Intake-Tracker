import { test, expect, type Page } from '@playwright/test'

// The mock API keeps its data in memory, so these flows move between pages
// through in-app links: page.goto() reloads the bundle and resets the store.
async function navigateTo(page: Page, href: string) {
  await page.locator(`a[href="${href}"]:visible`).first().click()
  await page.waitForURL(`**${href}`)
}

test.describe('Meal tracking', () => {
  test('a meal logged from search appears in the meal log and on the dashboard', async ({
    page,
  }) => {
    await page.goto('/dashboard')
    await expect(page.getByText('6 meals logged')).toBeVisible()

    await navigateTo(page, '/search')
    await page.getByPlaceholder(/Search verified foods/).fill('salmon')
    await page.getByText('Salmon (Atlantic, cooked)').click()
    await page.getByRole('button', { name: 'Add to Breakfast' }).click()
    await expect(page.getByText('Meal logged!', { exact: true })).toBeVisible()

    await navigateTo(page, '/meals')
    await expect(page.getByRole('button', { name: 'Edit Salmon (Atlantic, cooked)' })).toBeVisible()

    await navigateTo(page, '/dashboard')
    await expect(page.getByText('7 meals logged')).toBeVisible()
  })

  test('editing a meal scales its calories by the number of servings', async ({ page }) => {
    await page.goto('/meals')
    // Seeded as 1.5 servings of a 150 kcal food
    await expect(page.getByText('1.5 × 40 g · 225 kcal')).toBeVisible()

    await page.getByRole('button', { name: 'Edit Oatmeal (rolled oats, dry)' }).click()
    await page.getByLabel(/^Servings/).fill('2')
    await page.getByRole('button', { name: 'Save changes' }).click()

    await expect(page.getByText('2 × 40 g · 300 kcal')).toBeVisible()
  })

  test('deleting a meal removes it from the dashboard count', async ({ page }) => {
    await page.goto('/meals')
    await page.getByRole('button', { name: 'Delete Banana' }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click()
    await expect(page.getByText('Meal deleted successfully', { exact: true })).toBeVisible()

    await navigateTo(page, '/dashboard')
    await expect(page.getByText('5 meals logged')).toBeVisible()
  })

  test('water added on the dashboard stays added after the refetch', async ({ page }) => {
    await page.goto('/dashboard')
    await expect(page.getByText('1.8L', { exact: true })).toBeVisible()

    await page.getByRole('button', { name: 'Add 500ml of water' }).click()

    await expect(page.getByText('2.3L', { exact: true })).toBeVisible()
  })
})
