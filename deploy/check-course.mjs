// node deploy/check-course.mjs [site-root-url]
// With no URL, Playwright serves just the checked-in form in memory. In both
// modes the local reader is a stub and no file or model request leaves the tab.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { chromium, expect } from '@playwright/test';

const home = new URL(process.argv[2] ?? 'http://127.0.0.1/EduGame-Agent/');
if (!home.pathname.endsWith('/')) home.pathname += '/';
const course = new URL('course/', home);
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || undefined });
try {
  const page = await browser.newPage({ serviceWorkers: 'block', reducedMotion: 'reduce' });
  page.setDefaultTimeout(10_000);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.slice(home.pathname.length);
    if (request.method() !== 'GET' || url.origin !== home.origin || !url.pathname.startsWith(home.pathname)) {
      errors.push('Unexpected network request: ' + request.method());
      return route.abort();
    }
    if (path === 'runtime/bridge.js') return route.fulfill({ contentType: 'text/javascript', body: '' });
    if (process.argv[2]) return route.continue();
    const source = path === 'runtime/course-import.js' ? 'pages/course-import.js'
      : 'portal/' + (path === 'course/' ? 'course/index.html' : path);
    return route.fulfill({ path: fileURLToPath(new URL('./' + source, import.meta.url)) });
  });
  await page.addInitScript(() => {
    window.eduGameLocal = true;
    window.readSizes = [];
    window.unexpectedCalls = 0;
    window.fetch = async (path, options) => {
      if (path !== '/edugame/read' || options?.method !== 'POST') {
        window.unexpectedCalls++;
        throw Error('Unexpected API call');
      }
      const file = options.body.get('file');
      window.readSizes.push(file.size);
      return Response.json({ name: file.name, sections: [
        { text: 'Queue: The earliest item is removed first.', ref: 'test' },
      ] });
    };
  });

  const el = selector => page.locator(selector);
  const ai = el('[name=mode][value=ai]');
  const local = el('[name=mode][value=local]');
  const toggle = el('#developer-toggle');
  const dialog = el('#developer-dialog');
  const key = el('#key');
  const max = 10_485_760;
  async function personal() {
    await expect(ai).toBeChecked();
    await expect(toggle).not.toBeChecked();
    await expect(dialog).not.toBeVisible();
    await expect(key).toBeVisible();
    await expect(key).toBeEnabled();
    await expect(el('#file')).toHaveJSProperty('multiple', true);
  }
  async function ask() {
    if (!await toggle.isVisible()) await el('#developer-options summary').click();
    await toggle.click();
    await expect(dialog).toBeVisible();
  }
  async function confirm() {
    await el('#developer-confirm').click();
    await expect(dialog).not.toBeVisible();
    await expect(toggle).toBeChecked();
    await expect(key).toBeHidden();
    await expect(key).toBeDisabled();
    await expect(el('#file')).toHaveJSProperty('multiple', false);
    assert.ok(await key.evaluate(input => !input.value), 'Discard the personal key on confirmation');
    await expect(el('#notes')).toBeHidden();
    await expect(el('#sample')).toBeHidden();
    await expect(el('#output')).toBeVisible();
  }
  async function upload(sizes, { drop = false, valid = true } = {}) {
    const before = await page.evaluate(() => window.readSizes.length);
    // Create File objects inside the browser, including the exact Windows file-size boundary.
    await page.evaluate(({ sizes, drop }) => {
      const files = new DataTransfer();
      for (const [i, size] of sizes.entries()) {
        files.items.add(new File([new Uint8Array(size)], 'study-' + i + '.txt', { type: 'text/plain' }));
      }
      if (drop) {
        const target = document.getElementById('drop');
        for (const type of ['dragover', 'drop']) {
          target.dispatchEvent(new DragEvent(type, { dataTransfer: files, bubbles: true, cancelable: true }));
        }
      } else {
        const input = document.getElementById('file');
        input.files = files.files;
        input.dispatchEvent(new Event('change', { bubbles: true }));
      }
    }, { sizes, drop });
    if (valid) {
      await expect(el('#files')).toBeVisible();
      await expect(el('#filenames')).toContainText('study-' + (sizes.length - 1) + '.txt');
    } else {
      await expect(el('#status.error')).toBeVisible();
      await expect(el('#files')).toBeHidden();
    }
    assert.deepEqual(await page.evaluate(n => window.readSizes.slice(n), before), valid ? sizes : []);
  }

  await page.goto(course.href);
  assert.deepEqual(errors, []);
  await expect(el('#start')).toBeEnabled();
  await personal();
  await expect(el('#developer-options')).not.toHaveAttribute('open', '');
  await expect(toggle).toBeHidden();
  await expect(key).toHaveAttribute('type', 'password');
  await key.fill('placeholder-for-this-test-only');
  await ask();
  assert.equal(await el('#developer-body').textContent(),
    '您即将使用开发者密钥，将使用 deepseek-flash 模型。为防止滥用，单次上传文件限制为1份，且文件大小不能大于10MB。');
  await el('#developer-cancel').click();
  await personal();
  await ask();
  await page.keyboard.press('Escape');
  await personal();
  await ask();
  await confirm();
  console.log('Passed: personal key by default, collapsed options, Chinese consent, cancel and Escape');

  // Confirming access alone must never generate content or bypass the file requirement.
  await el('#start').click();
  await expect(el('#status.error')).toContainText('10 MB');
  await upload([max]);
  await upload([max + 1], { valid: false });
  await expect(el('#status')).toContainText('10 MB');
  await upload([0], { valid: false });
  await upload([10, 20], { valid: false });
  await upload([max], { drop: true });
  await upload([10, 20], { drop: true, valid: false });
  await upload([max + 1], { drop: true, valid: false });
  console.log('Passed: single file, 10,485,760-byte limit and drag-and-drop validation before parsing');

  await local.check();
  await expect(el('#developer-options')).toBeHidden();
  await expect(toggle).not.toBeChecked();
  await expect(el('#file')).toHaveJSProperty('multiple', true);
  await el('#sample').click();
  await expect(el('#count')).toContainText('8');
  await upload([10, 20, 30, 40]);
  await ai.check();
  await personal();
  await page.setViewportSize({ width: 390, height: 844 });
  await el('#language').click();
  await ask();
  await expect(el('#developer-body')).toHaveText(/developer API key.*deepseek-flash.*one file.*10 MB/);
  await expect(el('#developer-confirm')).toHaveText('Confirm');
  await expect(el('#developer-cancel')).toHaveText('Cancel');
  await confirm();
  await expect(el('#files')).toBeHidden();
  await expect(el('#status.error')).toContainText(/one .*file.*10 MB/);
  await toggle.uncheck();
  await personal();
  await upload([max + 1]);
  await ask();
  await confirm();
  await expect(el('#files')).toBeHidden();
  await expect(el('#status.error')).toBeVisible();
  assert.equal(await page.evaluate(() => window.unexpectedCalls), 0);
  await page.reload();
  await expect(el('#start')).toBeEnabled();
  await personal();
  await expect(toggle).toBeHidden();
  assert.deepEqual(errors, []);
  console.log('Passed: English consent, switching modes, clearing incompatible files and reload');
} finally {
  await browser.close();
}
