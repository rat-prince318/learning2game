import { test, expect } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

const ROOT = '/rpg/noesis/dev';
const open = page => page.goto('/rpg/noesis/?dev=1&lang=en', { waitUntil: 'domcontentloaded' });
const tab = (page, name) => page.locator(`[data-dev-tab="${name}"]`).click();
const action = (page, name) => page.locator(`[data-dev-action="${name}"]`).click();
const expand = async page => {
  if (!await page.locator('#noesis-dev-panel').isVisible()) await page.locator('#noesis-dev-toggle').click();
};
const current = async (page, request) => {
  const id = new URL(page.url()).searchParams.get('campaign');
  return (await request.get(`${ROOT}/saves/${id}`)).json();
};
const evidence = async (page, name) => {
  await mkdir('artifacts/noesis-dev-evidence', { recursive: true });
  await page.screenshot({ path: `artifacts/noesis-dev-evidence/${name}.png`, fullPage: true });
};

test.beforeEach(async ({ request }) => {
  const { saves } = await (await request.get(ROOT + '/saves')).json();
  for (const save of saves) await request.delete(`${ROOT}/saves/${save.campaign_id}`);
});

test('ordinary startup ignores the dev query and hides APIs and panel', async ({ page }) => {
  await page.goto('http://127.0.0.1:5193/rpg/noesis/?dev=1&lang=en');
  await expect(page.locator('[data-faction-card]')).toHaveCount(3);
  await expect(page.locator('#noesis-dev-toggle')).toHaveCount(0);
  const response = await page.request.post('http://127.0.0.1:5193' + ROOT + '/saves', { data: {} });
  expect(response.status()).toBe(404);
});

test('desktop scene controls, combat edits, keyboard isolation and forced victory', async ({ page, request }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await open(page);
  await action(page, 'create');
  await expect(page.locator('body')).toHaveAttribute('data-view', 'macro');
  await evidence(page, 'desktop-panel');
  await page.locator('#dev-chapter').selectOption({ index: 3 });
  await page.locator('[data-scene="boss"]').click();
  await expect(page.locator('body')).toHaveAttribute('data-view', 'battle');
  await expect(page.locator('#noesis-dev-panel')).toBeHidden();
  await expand(page);
  await page.locator('#dev-player-hp').fill('7');
  await page.locator('#dev-player-hp').press('q');
  await expect(page.locator('[data-act="standard"]')).toBeVisible();
  await page.locator('#dev-player-hp').fill('7');
  await page.locator('#dev-energy').fill('4');
  await page.locator('#dev-phase').fill('2');
  await page.locator('#dev-battle-values button').click();
  await expect(page.locator('#dev-energy')).toHaveValue('4');
  const before = await current(page, request);
  expect(before.state.active_battle.player_hp).toBe(7);
  expect(before.state.active_battle.enemy_phase).toBe(2);
  await action(page, 'correct');
  await expect(page.locator('.feedback-bar')).toBeVisible();
  const afterAnswer = await current(page, request);
  expect(afterAnswer.state.stats_log.total_answers).toBe(1);
  await action(page, 'victory');
  await expect(page.locator('#battle-console')).toContainText('Developer settlement');
  const won = await current(page, request);
  expect(won.state.stats_log.total_answers).toBe(1);
  expect(won.state.captured_chapters.length).toBe(1);
  await evidence(page, 'desktop-victory');
  await page.reload({ waitUntil: 'domcontentloaded' });
  await expect(page.locator('#battle-console')).toContainText('Developer settlement');
  await action(page, 'close');
  await page.locator('#top-bar [data-language]').click();
  await expect(page.locator('#battle-console')).toContainText('开发调试结算');
  await page.locator('#btn-battle-continue').click();
  await expect(page.locator('body')).toHaveAttribute('data-view', 'meso');
  expect(errors).toEqual([]);
});

test('imported course inspection, JSON export, reset and normal save preservation', async ({ page, request }) => {
  await open(page);
  await page.locator('#dev-source').selectOption('nm-browser-imported');
  await action(page, 'clone');
  await expect(page.locator('body')).toHaveAttribute('data-view', 'macro');
  await expect(page.locator('#hud-credits')).toHaveText('654');
  const initial = await current(page, request);
  expect(initial.state.credits).toBe(654);
  await tab(page, 'inspect');
  await expect(page.locator('.dev-question')).toContainText('fixture-notes.pdf page 7');
  await expect(page.locator('.dev-answer')).toContainText('Correct');
  const exported = page.waitForEvent('download');
  await action(page, 'download');
  expect((await exported).suggestedFilename()).toBe(`${initial.campaign.campaign_id}.json`);
  await tab(page, 'growth');
  await page.locator('#dev-credits').fill('9876');
  await page.locator('#dev-resources button').click();
  await expect(page.locator('#hud-credits')).toHaveText('9876');
  await tab(page, 'saves');
  await action(page, 'reset');
  await expect(page.locator('#hud-credits')).toHaveText('654');
  const normal = await (await request.get('http://127.0.0.1:5193/rpg/noesis/campaigns/nm-browser-imported')).json();
  expect(normal.credits).toBe(654);
  expect(normal.chapters[0].nodes[0].manual.source).toBe('fixture-notes.pdf page 7');
  const stored = await page.evaluate(() => ({
    normal: localStorage.getItem('noesis_campaign_id'), dev: localStorage.getItem('noesis_dev_campaign_id'),
  }));
  expect(stored.normal).toBeNull();
  expect(stored.dev).toBe(initial.campaign.campaign_id);
  await action(page, 'delete');
  await expect(page.locator('body')).toHaveAttribute('data-view', 'onboarding');
  expect((await request.get(`${ROOT}/saves/${initial.campaign.campaign_id}`)).status()).toBe(404);
});

test('mobile drawer collapses for gameplay and defeat survives a language switch', async ({ page, request }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.setViewportSize({ width: 390, height: 844 });
  await open(page);
  await expect(page.locator('#noesis-dev-panel')).toBeInViewport();
  await action(page, 'create');
  await evidence(page, 'mobile-panel');
  await page.locator('[data-scene="standard"]').click();
  await expect(page.locator('#noesis-dev-panel')).toBeHidden();
  await expect(page.locator('[data-act="standard"]')).toBeInViewport();
  await expand(page);
  await action(page, 'defeat');
  await expect(page.locator('#btn-battle-continue')).toBeInViewport();
  await evidence(page, 'mobile-defeat');
  const lost = await current(page, request);
  expect(lost.state.stats_log.battles_lost).toBe(1);
  expect(lost.state.stats_log.total_answers).toBe(0);
  await page.locator('#top-bar [data-language]').click();
  await expect(page.locator('#battle-console')).toContainText('开发调试结算');
  await page.locator('#btn-battle-continue').click();
  await expect(page.locator('#ws-root')).toContainText('裂隙');
  expect(errors).toEqual([]);
});
