import { test, expect } from '@playwright/test';

test('the game library opens the remaster and keeps the original one disclosure away', async ({ page }) => {
  await page.goto('/');
  const library = page.getByRole('region', { name: '选择游戏' });
  const classic = library.locator('#classic-edition');
  await expect(library.getByRole('link')).toHaveCount(3);
  await expect(classic.locator('a')).toBeHidden();
  await classic.locator('summary').focus();
  await page.keyboard.press('Enter');
  await expect(classic.getByRole('link')).toHaveAttribute('href', '/rpg/');
  await classic.locator('summary').click();
  await page.locator('#studio-language').click();
  await expect(page.locator('#games-title')).toHaveText('Choose a game');
  await page.locator('#launch-chronicle').click();
  await expect(page).toHaveURL(/\/rpg\/chronicle\.html$/);
  await expect(page.locator('#chronicle-workbench')).toHaveAccessibleName(/Tool journal/);
});

test('the basketball and matrix links retain their game destinations', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('.game-matrix')).toHaveAttribute('href', '/rpg/noesis/');
  await page.locator('.game-court').click();
  await expect(page.locator('#game-library')).toBeHidden();
  await expect(page.locator('#warmup-button')).toBeVisible();
  await page.getByRole('link', { name: '选择游戏', exact: true }).click();
  await expect(page.locator('#launch-chronicle')).toBeVisible();
});
