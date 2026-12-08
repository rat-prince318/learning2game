import { test, expect } from '@playwright/test';

test('the game library opens the remaster and keeps the original one disclosure away', async ({ page }) => {
  await page.goto('/');
  const library = page.getByRole('region', { name: '选择游戏' });
  const classic = library.locator('#classic-edition');
  await expect(library.locator('.game-shelf').getByRole('link')).toHaveCount(3);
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

test('hover changes the banner and its destination, and leaving a card keeps the selection', async ({ page }) => {
  await page.goto('/');
  const banner = page.locator('#game-spotlight');
  await expect(banner).toHaveAttribute('data-game', 'court');
  await expect(page.locator('#warmup-button')).toBeVisible();
  await expect(page.locator('#go-upload')).toBeVisible();
  for (const [game, path] of [['lantern', '/rpg/chronicle.html'], ['matrix', '/rpg/noesis/']]) {
    await page.locator('.game-' + game).hover();
    await expect(banner).toHaveAttribute('data-game', game);
    const play = banner.locator('a[href="' + path + '"]:visible').first();
    await play.hover();
    await expect(banner).toHaveAttribute('data-game', game);
    await expect(page.locator('#warmup-button')).toBeHidden();
  }
  await page.locator('.game-court').hover();
  await expect(banner).toHaveAttribute('data-game', 'court');
  await expect(page.locator('#warmup-button')).toBeVisible();
  await page.locator('.game-lantern').hover();
  await banner.locator('a[href="/rpg/chronicle.html"]:visible').first().click();
  await expect(page).toHaveURL(/\/rpg\/chronicle\.html$/);
});

test('tab focus selects a game and changing language preserves its preview', async ({ page }) => {
  await page.goto('/');
  const banner = page.locator('#game-spotlight');
  await page.locator('.game-court').focus();
  await page.keyboard.press('Tab');
  await expect(page.locator('.game-lantern')).toBeFocused();
  await expect(banner).toHaveAttribute('data-game', 'lantern');
  const heading = banner.getByRole('heading').first();
  const chineseHeading = await heading.innerText();
  await page.locator('#studio-language').click();
  await expect(page.locator('#games-title')).toHaveText('Choose a game');
  await expect(banner).toHaveAttribute('data-game', 'lantern');
  await expect(heading).not.toHaveText(chineseHeading);
  await expect(heading).toHaveText(/[A-Za-z]/);
  await page.locator('a[data-route="create"]').click();
  await expect(page.locator('#game-library')).toBeHidden();
  await expect(page.locator('#warmup-button')).toBeVisible();
  await expect(page.locator('#go-upload')).toBeVisible();
});

test.describe('touch game library', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  test('can preview below the cards and still launch a game with one tap', async ({ page }) => {
    await page.goto('/');
    const banner = page.locator('#game-spotlight');
    await page.locator('button[data-preview="matrix"]').tap();
    await expect(banner).toHaveAttribute('data-game', 'matrix');
    await expect(banner).toBeInViewport();
    await expect(banner.locator('a[href="/rpg/noesis/"]:visible').first()).toBeVisible();
    await expect(page).toHaveURL(url => url.pathname === '/');
    await page.locator('.game-lantern').tap();
    await expect(page).toHaveURL(/\/rpg\/chronicle\.html$/);
  });
});
