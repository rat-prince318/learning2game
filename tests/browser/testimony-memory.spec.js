import {readFileSync} from 'node:fs';
import {test, expect} from '@playwright/test';
import {parseStory} from '../../public/rpg/chronicle/script.js';

const chapter = parseStory(readFileSync(new URL('../../public/rpg/chronicle/script.zh.md', import.meta.url), 'utf8'))[7];
const english = JSON.parse(readFileSync(new URL('../../public/rpg/chronicle/en-8.json', import.meta.url), 'utf8'));
const saveKey = 'edugame.lantern.chronicle.1.history';
const panel = '#story-panel';
const memory = '#testimony-memory';

async function resumeAt(page, line, lang = 'zh') {
  const at = chapter.events.findIndex(event => event.line === line);
  expect(at).toBeGreaterThan(-1);
  await page.addInitScript(({at, saveKey}) => {
    if (localStorage.getItem(saveKey)) return;
    localStorage.setItem(saveKey, JSON.stringify({
      v: 1, storyOrder: 2, chapter: 8, at, seed: 42, draw: 0, choices: {},
      items: {power: 1, ward: 1, heal: 1}, encountered: [], seenNotes: [], answers: {},
    }));
  }, {at, saveKey});
  await page.goto('/rpg/chronicle.html?lang=' + lang);
  await page.locator('#cover-actions .primary').click();
  await expect(page.locator(panel)).toBeVisible();
}

function next(page) {
  return page.locator(panel + ' .primary').click();
}

async function expectMemory(page, name) {
  const image = page.locator(memory + ' img[data-current]');
  await expect(page.locator(memory)).toHaveAttribute('data-memory', name);
  await expect(image).toHaveCount(1);
  await expect(image).toHaveAttribute('data-memory', name);
  await expect(image).toBeVisible();
  expect(await image.evaluate(node => node.complete && node.naturalWidth > 0 && node.naturalHeight > 0)).toBe(true);
}

test('five memories follow the king’s testimony and hold through each reply', async ({page}) => {
  await resumeAt(page, 1666);
  await expect(page.locator(memory + '[data-memory]')).toHaveCount(0);
  for (const [line, name] of [[1669, 'levy'], [1675, 'headman'], [1681, 'elder'], [1686, 'fire'], [1691, 'petition']]) {
    await next(page);
    await expect(page.locator(panel + ' .speech p')).toHaveText(chapter.events.find(event => event.line === line).text);
    await expectMemory(page, name);
    await next(page);
    await expectMemory(page, name);
  }
  await next(page);
  await expect(page.locator(memory + '[data-memory]')).toHaveCount(0);
  await expect(page.locator(panel + ' .speech p')).toContainText('所以我飞过去了');
});

test('a phone restores the English testimony and leaves the illustrations on returning to title', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.emulateMedia({reducedMotion: 'reduce'});
  await resumeAt(page, 1686, 'en');
  await expectMemory(page, 'fire');
  await expect(page.locator(memory)).toHaveAttribute('aria-hidden', 'true');
  await expect(page.locator(memory)).toHaveCSS('pointer-events', 'none');
  const opacity = await page.locator(memory + ' img[data-current]').evaluate(node => Number(getComputedStyle(node).opacity));
  expect(opacity).toBeGreaterThan(0);
  expect(opacity).toBeLessThan(1);
  const motion = await page.locator(memory).evaluate(node => node.getAnimations({subtree: true})
    .some(animation => animation.effect.getComputedTiming().activeDuration > 500));
  expect(motion).toBe(false);
  await page.reload();
  await page.getByRole('button', {name: 'Continue journey'}).click();
  await expect(page.locator(panel + ' .speech p')).toHaveText(english[1686]);
  await expectMemory(page, 'fire');
  await page.getByRole('button', {name: 'Notebook', exact: true}).click();
  await expect(page.locator('#reader')).toBeVisible();
  await expect(page.locator(memory)).toBeHidden();
  await page.getByRole('button', {name: 'Close', exact: true}).click();
  await expectMemory(page, 'fire');
  await next(page);
  await next(page);
  await expectMemory(page, 'petition');
  await page.getByRole('button', {name: /Pack/}).click();
  await page.getByRole('button', {name: 'Save and return to title'}).click();
  await expect(page.locator('#title-screen')).toBeVisible();
  await expect(page.locator(memory + '[data-memory]')).toHaveCount(0);
});

test('a late illustration cannot replace the current one or reappear after skipping the scene', async ({page}) => {
  const delays = {levy: Promise.withResolvers(), elder: Promise.withResolvers()};
  for (const [name, delay] of Object.entries(delays)) {
    await page.route('**/memory-art/' + name + '.webp', async route => { await delay.promise; await route.continue(); });
  }
  async function finishImage(name) {
    const delivered = page.waitForResponse('**/memory-art/' + name + '.webp');
    delays[name].resolve();
    await delivered;
    await page.locator(memory + ' img[data-memory="' + name + '"]').evaluate(node => node.decode());
  }
  try {
    const requested = page.waitForRequest('**/memory-art/levy.webp');
    await resumeAt(page, 1669);
    await requested;
    await next(page);
    await next(page);
    await expectMemory(page, 'headman');
    await finishImage('levy');
    await expectMemory(page, 'headman');
    await page.locator(panel + ' .quiet').click();
    await finishImage('elder');
    await expect(page.locator(memory + '[data-memory]')).toHaveCount(0);
    await expect(page.locator(memory + ' [data-current]')).toHaveCount(0);
    await expect(page.locator(panel + ' .speech p')).toContainText('殿后的侧门推开了');
  } finally {
    for (const delay of Object.values(delays)) delay.resolve();
  }
});
