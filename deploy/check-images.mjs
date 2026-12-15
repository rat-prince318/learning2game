// Playwright + the project Python environment. Synthetic handouts only.
// Normal checks run OCR on-device and intercept every model request.
import {chromium, expect} from '@playwright/test';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';

export async function handouts(browser) {
  const page = await browser.newPage({viewport: {width: 1024, height: 530}});
  await page.setContent('<style>body{margin:44px;font:32px/1.5 Arial,sans-serif;color:#102a4e}b{font-size:38px}' +
    'p{margin:18px 0}i{display:inline-block;height:26px;margin:0 20px;background:#2874bb}</style>' +
    '<b>Plant growth after 12 days</b><p>Mean height in millimeters (mm)</p>' +
    '<p>Control<i style="width:152px"></i>190 mm</p><p>Group A<i style="width:217px"></i>271 mm</p>' +
    '<p>Group B<i style="width:475px"></i>594 mm</p><p>Same soil and water. Only the light intensity varies.</p>');
  const shot = await page.screenshot();
  await page.close();
  const files = execFileSync(process.env.PYTHON || 'python', ['-B', '-c', [
    'import io, pymupdf, sys, base64, json, docx, pptx',
    'from pptx.util import Inches',
    'png = sys.stdin.buffer.read()',
    'txt = "Experiment results: compare the groups in the figure."',
    'result = {}',
    'for mixed in (True, False):',
    '    name = "mixed" if mixed else "scan"',
    '    d = pymupdf.open()',
    '    pg = d.new_page(width=600, height=415)',
    '    if mixed: pg.insert_text((32, 45), txt)',
    '    pg.insert_image(pymupdf.Rect(20, 62, 580, 360), stream=png)',
    '    result[name+".pdf"] = base64.b64encode(d.tobytes(deflate=True)).decode()',
    '    d = docx.Document()',
    '    if mixed: d.add_paragraph(txt)',
    '    d.add_picture(io.BytesIO(png), width=Inches(6))',
    '    out = io.BytesIO()',
    '    d.save(out)',
    '    result[name+".docx"] = base64.b64encode(out.getvalue()).decode()',
    '    d = pptx.Presentation()',
    '    s = d.slides.add_slide(d.slide_layouts[6])',
    '    if mixed: s.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(1)).text=txt',
    '    s.shapes.add_picture(io.BytesIO(png), Inches(1), Inches(2), width=Inches(7))',
    '    out = io.BytesIO()',
    '    d.save(out)',
    '    result[name+".pptx"] = base64.b64encode(out.getvalue()).decode()',
    'print(json.dumps(result))',
  ].join('\n')], {input: shot, maxBuffer: 8 * 1024 ** 2});
  return Object.entries(JSON.parse(files)).map(([name, content]) =>
    ({name, buffer: Buffer.from(content, 'base64'), mimeType: 'application/octet-stream'}));
}

export async function checkImages(home) {
  const browser = await chromium.launch({channel: process.env.BROWSER_CHANNEL || undefined});
  try {
    const files = await handouts(browser);
    const page = await browser.newPage({viewport: {width: 1280, height: 850}});
    page.setDefaultTimeout(120_000);
    const calls = [], errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', async route => {
      const req = route.request();
      if (req.method() === 'POST') {
        calls.push({url: req.url(), body: req.postDataJSON()});
        return route.fulfill({status: 400, json: {}, headers: {'Access-Control-Allow-Origin': '*'}});
      }
      return route.continue();
    });
    await page.goto(new URL('course/', home).href);
    const find = s => page.locator(s);
    const check = (s, text) => expect(find(s)).toContainText(text, {timeout: 120_000});
    await find('#developer-options summary').click();
    await find('#developer-toggle').check();
    await find('#developer-confirm').click();
    for (const file of files) {
      await page.setInputFiles('#file', file);
      await page.waitForFunction(() => !document.getElementById('file').disabled);
      assert.equal(await find('#gallery img').count(), 1, file.name + ' ' + await find('#status').textContent());
      assert.equal(await find('#gallery input').isChecked(), true);
      assert.equal(await find('#preview li').count(), file.name.startsWith('mixed') ? 1 : 0);
      await find('#gallery button').click();
      await check('#figure-ref', file.name);
      await page.keyboard.press('Escape');
      console.log('Passed: extracted', file.name);
    }
    await find('#developer-toggle').uncheck();
    await find('#vision-mode').selectOption('ocr');
    await find('#recognize').click();
    await check('#recognition', 'OCR');
    await check('#preview', '594');
    assert.equal(calls.length, 0);
    await find('#gallery input').uncheck();
    assert.equal(await find('#preview li').count(), 0);
    await find('#gallery input').check();
    await check('#preview', '594');
    console.log('Passed: local OCR without provider access, selection and evidence removal');

    await find('#vision-mode').selectOption('auto');
    await find('#base').fill('https://provider.invalid/v1');
    await find('#key').fill('test-only');
    await find('#recognize').click();
    await check('#recognition', '已转用本机 OCR');
    await check('#preview', '271');
    assert.equal(calls.length, 1);
    assert.equal(calls[0].body.messages[1].content[1].type, 'image_url');
    await find('#start').click();
    await check('#status.error', 'HTTP 400');
    assert.equal(calls.length, 2);
    const text = calls[1].body.messages[1].content;
    assert.match(text, /594/);
    assert.doesNotMatch(text, /data:image|scan.pptx/);
    await find('#language').click();
    await page.setViewportSize({width: 345, height: 824});
    assert.equal(await page.evaluate(() => document.body.scrollWidth <= innerWidth), true);
    await check('#figure-count', 'selected');
    assert.deepEqual(errors, []);
    console.log('Passed: automatic OCR after simulated vision rejection, text-only generation and mobile English layout');
  } finally {
    await browser.close();
  }
}

if (process.argv[1]?.endsWith('check-images.mjs')) {
  await checkImages(process.argv[2] || 'http://127.0.0.1:8429/EduGame-Agent/');
}
