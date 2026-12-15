// Run against the packaged website, with no saved profile or provider credentials.
import assert from 'node:assert/strict';
import { chromium } from '@playwright/test';

const home = new URL(process.argv[2] ?? 'http://127.0.0.1:8429/EduGame-Agent/');
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || undefined,
  args: ['--enable-unsafe-swiftshader'],
});
try {
  const page = await browser.newPage({ viewport: { width: 1360, height: 820 }, reducedMotion: 'reduce' });
  page.setDefaultTimeout(100_000);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('request', r => {
    if (r.method() === 'POST') errors.push('Unexpected network POST in local mode');
  });
  const open = () => page.goto(home.href, { waitUntil: 'domcontentloaded' });
  await open();
  for (const width of [1360, 390, 320]) {
    await page.setViewportSize({ width, height: 820 });
    for (const lang of ['zh-CN', 'en']) {
      assert.equal(await page.locator('html').getAttribute('lang'), lang);
      const ok = await page.evaluate(async () => {
        await document.fonts.ready;
        const available = new Set([...document.fonts].filter(font => font.status === 'loaded').map(font => font.family));
        return ['ArcadeLatin', 'ArcadeText', 'LanternInk', 'LanternBook'].every(font => available.has(font))
          && document.body.scrollWidth <= innerWidth;
      });
      assert.ok(ok, 'Check font loading and horizontal overflow at ' + width + 'px, ' + lang);
      await page.click('#lang');
    }
  }
  await page.setViewportSize({ width: 1360, height: 820 });
  for (const name of ['class', 'court', 'tools', 'original', 'matrix', 'chronicle']) {
    await page.click('[data-video=' + name + ']');
    await page.waitForFunction(() => document.querySelector('video').currentTime > 0);
    await page.click('#close');
  }
  console.log('Passed: layout, bilingual typography and six films');
  for (const [link, target] of [
    ['#start', '#title-screen #cover-actions button'],
    ['#original a.pill', '#journey button'],
    ['#warmup', '#court-stage canvas'],
  ]) {
    await open();
    await page.click(link);
    await page.locator(target).first().waitFor();
    console.log('Passed:', link);
  }
  await open();
  await page.click('#matrix a.pill');
  await page.click('#btn-launch-campaign');
  await page.waitForSelector('body[data-view=macro]');
  assert.equal(await page.locator('#onboarding-factions > *').count(), 3);
  console.log('Passed: Noesis Matrix sector map');
  await open();
  await page.click('#studio a.pill');
  await page.locator('[name=mode][value=local]').check();
  await page.waitForSelector('#local-info:visible');
  await page.click('#sample');
  assert.match(await page.locator('#count').textContent(), /8 (组|pairs)/);
  await page.click('button#start');
  await page.waitForSelector('#court-stage canvas');
  await page.waitForFunction(() => /\/\s*8\b/.test(document.querySelector('#play-progress')?.textContent));
  assert.deepEqual(errors, []);
  console.log('Passed: sample handout to 8-pair basketball court');
} finally {
  await browser.close();
}
