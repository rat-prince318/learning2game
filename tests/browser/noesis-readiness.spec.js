import { test, expect } from '@playwright/test';

async function open(page, lang = 'en') {
  await page.goto('/rpg/noesis/?lang=' + lang, {waitUntil:'domcontentloaded'});
  await expect(page.locator('[data-faction-card]')).toHaveCount(3);
  await expect(page.locator('#onboard-file-input')).toBeEnabled();
}

test('actual processing disclosure, starter provenance and deletion survive refresh', async ({page}) => {
  await open(page);
  await expect(page.locator('#onboard-privacy')).toContainText('no external models');
  await page.locator('[data-faction-card="arbiter"]').click();
  await page.locator('#btn-launch-campaign').click();
  await expect(page.locator('body')).toHaveAttribute('data-view','macro');
  await page.screenshot({path:test.info().outputPath('course-map-desktop.png')});
  const id = new URL(page.url()).searchParams.get('campaign');
  await page.locator('[data-dock="rifts"]').click();
  await expect(page.locator('[data-rift-origin]')).toHaveText('Starter practice');
  await page.locator('[data-ws-switch="codex"]').click();
  await expect(page.locator('.ws-header')).toContainText('game progress');
  await page.locator('[data-course-evidence] > summary').click();
  await expect(page.locator('[data-learning-statistics]')).toContainText('0 recorded answers');
  await page.screenshot({path:test.info().outputPath('course-provenance-desktop.png'), fullPage:true});
  await page.reload({waitUntil:'domcontentloaded'});
  await page.locator('[data-dock="upload"]').click();
  const remove = page.locator('#delete-current-course');
  await expect(remove).toBeEnabled();
  page.once('dialog', dialog => dialog.dismiss());
  await remove.click();
  expect((await page.request.get('/rpg/noesis/campaigns/' + id)).status()).toBe(200);
  await page.route('**/rpg/noesis/campaigns/' + id, async route => {
    if (route.request().method() === 'DELETE') return route.fulfill({status:403,json:{error:{message:'Deletion token rejected'}}});
    await route.continue();
  });
  page.once('dialog', dialog => dialog.accept());
  await remove.click();
  await expect(page.locator('#toast')).toContainText('Deletion token rejected');
  await expect(remove).toBeEnabled();
  await page.unroute('**/rpg/noesis/campaigns/' + id);
  page.once('dialog', dialog => dialog.accept());
  await remove.click();
  await expect(page.locator('body')).toHaveAttribute('data-view','onboarding');
  expect((await page.request.get('/rpg/noesis/campaigns/' + id)).status()).toBe(404);
  expect(await page.evaluate(id => localStorage.getItem('noesis.delete.campaign.' + id), id)).toBeNull();
  await page.reload({waitUntil:'domcontentloaded'});
  await expect(page.locator('body')).toHaveAttribute('data-view','onboarding');
});

test('local import stores a single deletion receipt and shows its actual checks', async ({page}) => {
  await open(page);
  const accepted = page.waitForResponse(r => r.request().method() === 'POST' && new URL(r.url()).pathname === '/rpg/noesis/ingest');
  await page.locator('#onboard-file-input').setInputFiles({
    name:'practice.txt', mimeType:'text/plain', buffer:Buffer.from(
      'Queue: A collection where the first item added is removed first.\n' +
      'Stack: A collection where the last item added is removed first.\n' +
      'Capacity: The maximum number of items a collection can hold.\n' +
      'Overflow: Rejecting a new item when the collection is full.'),
  });
  const receipt = await (await accepted).json();
  expect(receipt.delete_token).toBeTruthy();
  await expect(page.locator('#onboard-upload-status')).toContainText('is ready', {timeout:30000});
  const job = await (await page.request.get('/rpg/noesis/ingest/' + receipt.job_id)).json();
  expect(job).not.toHaveProperty('delete_token');
  expect(job.generation_mode).toBe('offline');
  const id = job.campaign.campaign_id;
  expect(await page.evaluate(id => Boolean(localStorage.getItem('noesis.delete.campaign.' + id)), id)).toBe(true);
  expect(await page.evaluate(id => localStorage.getItem('noesis.delete.job.' + id), receipt.job_id)).toBeNull();
  await page.locator('#btn-launch-campaign').click();
  await expect(page.locator('body')).toHaveAttribute('data-view','macro');
  await page.locator('[data-dock="codex"]').click();
  await page.locator('[data-course-evidence] > summary').click();
  await expect(page.locator('[data-course-evidence]')).toContainText('Local rule checks');
  await page.locator('.course-source-quotes > summary').click();
  await expect(page.locator('.course-source-quotes blockquote')).not.toBeEmpty();
  await expect(page.locator('.course-source-quotes')).toContainText('practice.txt');
  await page.locator('[data-ws-switch="upload"]').click();
  page.once('dialog', dialog => dialog.accept());
  await page.locator('#delete-current-course').click();
  await expect(page.locator('body')).toHaveAttribute('data-view','onboarding');
  expect((await page.request.get('/rpg/noesis/ingest/' + receipt.job_id)).status()).toBe(404);
});

test('Chinese and English privacy controls and deletion fit a phone', async ({page}) => {
  await page.setViewportSize({width:390,height:844});
  await open(page, 'zh');
  await expect(page.locator('#onboard-privacy')).toContainText('不会调用外部模型');
  await page.locator('#onboard-privacy').scrollIntoViewIfNeeded();
  await page.screenshot({path:test.info().outputPath('privacy-mobile-zh.png'),fullPage:true});
  await page.locator('[data-language]:visible').click();
  await expect(page.locator('#onboard-privacy')).toContainText('no external models');
  await page.locator('#btn-launch-campaign').click();
  await expect(page.locator('body')).toHaveAttribute('data-view','macro');
  await page.locator('[data-dock="upload"]').click();
  await expect(page.locator('#delete-current-course')).toBeEnabled();
  await page.locator('#delete-current-course').scrollIntoViewIfNeeded();
  await expect(page.locator('#delete-current-course')).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
  await page.screenshot({path:test.info().outputPath('privacy-mobile-en.png'),fullPage:true});
});

for (const expired of [false, true]) {
  test('pending import resumes after refresh' + (expired ? ' even after job expiry' : ''), async ({page}) => {
    await open(page);
    let released = false;
    await page.route('**/rpg/noesis/ingest', async route => {
      const response = await route.fetch();
      const data = await response.json();
      await route.fulfill({response,json:{...data,status:'running',campaign:null}});
    });
    await page.route('**/rpg/noesis/ingest/*', async route => {
      if (!released) return route.fulfill({json:{job_id:'pending',status:'running',percent:20}});
      if (expired) return route.fulfill({status:404,json:{error:{message:'Import job expired'}}});
      return route.continue();
    });
    await page.locator('#onboard-file-input').setInputFiles({name:'refresh.txt',mimeType:'text/plain',buffer:Buffer.from(
      'Queue: First in, first out.\nStack: Last in, first out.\nCapacity: Maximum stored items.\nOverflow: Rejecting an item when full.')});
    await expect.poll(() => page.evaluate(() => Boolean(localStorage.getItem('noesis.pending_import')))).toBe(true);
    const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('noesis.pending_import')));
    expect(saved.campaign_id).toBeTruthy();
    await expect.poll(async () => (await page.request.get('/rpg/noesis/campaigns/' + saved.campaign_id)).status()).toBe(200);
    released = true;
    await page.reload({waitUntil:'domcontentloaded'});
    await expect(page.locator('body')).toHaveAttribute('data-view','macro');
    expect(new URL(page.url()).searchParams.get('campaign')).toBe(saved.campaign_id);
    await page.locator('[data-dock="upload"]').click();
    await expect(page.locator('#delete-current-course')).toBeEnabled();
    expect(await page.evaluate(() => localStorage.getItem('noesis.pending_import'))).toBeNull();
    page.once('dialog', dialog => dialog.accept());
    await page.locator('#delete-current-course').click();
    await expect(page.locator('body')).toHaveAttribute('data-view','onboarding');
  });
}

test('a changed processing mode is disclosed before any upload is sent', async ({page}) => {
  await open(page);
  let uploads = 0;
  page.on('request', r => { if (r.method() === 'POST' && new URL(r.url()).pathname === '/rpg/noesis/ingest') uploads++; });
  await page.route('**/rpg/noesis/capabilities', route => route.fulfill({json:{mode:'live',external_models:true,provider:'Example',text_model:'text',vision_model:'vision'}}));
  page.once('dialog', dialog => dialog.dismiss());
  await page.locator('#onboard-file-input').setInputFiles({name:'private.txt',mimeType:'text/plain',buffer:Buffer.from('Do not upload this after cancellation.')});
  await expect(page.locator('#onboard-privacy')).toContainText('sent to Example');
  await expect(page.locator('#onboard-upload-status')).toContainText('Upload cancelled');
  expect(uploads).toBe(0);
});

test('a changed custom provider host requires the updated disclosure before upload', async ({page}) => {
  let checks = 0;
  await page.route('**/rpg/noesis/capabilities', route => route.fulfill({json:{mode:'live',available:true,external_models:true,
    provider:'custom',provider_host:checks++ ? 'second.example' : 'first.example',text_model:'text',vision_model:'vision'}}));
  await open(page);
  await expect(page.locator('#onboard-privacy')).toContainText('first.example');
  let uploads = 0;
  page.on('request', r => { if (r.method() === 'POST' && new URL(r.url()).pathname === '/rpg/noesis/ingest') uploads++; });
  page.once('dialog', dialog => dialog.dismiss());
  await page.locator('#onboard-file-input').setInputFiles({name:'private.txt',mimeType:'text/plain',buffer:Buffer.from('Not sent after cancellation.')});
  await expect(page.locator('#onboard-privacy')).toContainText('second.example');
  await expect(page.locator('#onboard-upload-status')).toContainText('Upload cancelled');
  expect(uploads).toBe(0);
});

test('an unsupported tool-call response shows the specific failure and releases pending import', async ({page}) => {
  await open(page);
  await page.route('**/rpg/noesis/ingest', route => route.fulfill({json:{job_id:'unsupported-model',campaign_id:'unpublished',delete_token:'one-time-receipt',
    status:'failed',percent:30,message:'Course import failed',omissions:[{label:'Chapter 1',reason:'missing_tool_call'}]}}));
  await page.locator('#onboard-file-input').setInputFiles({name:'lesson.txt',mimeType:'text/plain',buffer:Buffer.from('Small authored input.')});
  await expect(page.locator('#onboard-ingest-panel')).toContainText('Model did not return the required tool call');
  await expect(page.locator('#onboard-ingest-panel')).not.toContainText('one-time-receipt');
  expect(await page.evaluate(() => localStorage.getItem('noesis.pending_import'))).toBeNull();
  expect(await page.evaluate(() => localStorage.getItem('noesis.delete.job.unsupported-model'))).toBeNull();
  await expect(page.locator('#onboard-file-input')).toBeEnabled();
});
