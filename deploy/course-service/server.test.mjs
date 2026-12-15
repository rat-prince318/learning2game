import assert from 'node:assert/strict';
import {once} from 'node:events';
import {test} from 'node:test';
import {courseServer} from './server.mjs';
import {selectExcerpts, verifyLessons} from '../pages/course-import.js';
import {describeFigures} from '../pages/course-vision.js';

const file = {size: 10_485_760, extension: 'txt'};
const excerpts = ['A stack removes the last element inserted.', 'A queue removes the first element inserted.'];
const payload = {files: [file], language: 'en', excerpts};
const lessons = excerpts.map((quote, source) => ({
  term: source ? 'Queue' : 'Stack', definition: quote, quote, source,
  example: source ? 'Line at a shop' : 'Undo history',
  questions: [{
    prompt: source ? 'Which rule fits a queue?' : 'Which rule fits a stack?',
    options: ['Last in first out', 'First in first out', 'Random selection', 'Smallest value'],
    answer: source, hint: 'Compare removal order.', explanation: quote,
  }],
}));

async function fixture(t, send, now, path = '/v1/lessons') {
  const server = courseServer({key: 'test-only', send, now});
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => server.close());
  const url = 'http://127.0.0.1:' + server.address().port + path;
  return (body, origin = 'https://tywh202.github.io', method = 'POST') => fetch(url, {
    method, headers: {origin, 'Content-Type': 'application/json'},
    body: body && JSON.stringify(body),
  });
}

function modelResponse(items = lessons) {
  const content = JSON.stringify({lessons: items});
  return Response.json({choices: [{message: {content}}]});
}

test('retain diagram sources in long handouts and drop questions with missing givens', () => {
  const images = Array.from({length: 6}, (_, i) => ({text: 'Group A: 271 mm. Group B: 594 mm.', ref: 'image ' + i, visual: true}));
  const selected = selectExcerpts([...Array(100).fill({text: 'Outline of the experiment.'}), ...images]);
  assert.equal(selected.length, 36);
  assert.deepEqual(selected.slice(0, 6), images);
  const rows = structuredClone(lessons);
  rows[0].quote = rows[1].quote = 'Group A: 271 mm.';
  rows[0].questions[0].prompt = 'A组高271毫米，B组高594毫米。B组比A组高多少毫米？';
  rows[1].questions[0].prompt = 'A组高271毫米，B组高594毫米。两组相差多少毫米？';
  for (const prompt of ['图中哪组平均高度最高？', 'B组比A组高多少？', '三组分别为190、271、594毫米，B组比A组高多少毫米？',
    'According to the chart, which group is taller?']) {
    const extra = {...rows[0].questions[0], prompt};
    rows[0].questions[1] = extra;
    const valid = verifyLessons({lessons: rows}, selected, true);
    assert.equal(valid[0].questions.length, 1);
    assert.equal(valid[0].source_ref, 'image 0');
  }
});

test('enforce single file, Windows size boundary, origin, request and excerpt limits before billing', async t => {
  let calls = 0;
  const post = await fixture(t, async () => { calls++; return modelResponse(); });
  assert.equal((await post(null, undefined, 'OPTIONS')).status, 204);
  assert.equal((await post(payload, 'https://example.org')).status, 403);
  assert.equal((await post({...payload, model: 'other'})).status, 400);
  for (const files of [[], [file, file], [{...file, size: 0}], [{...file, size: -1}], [{...file, extension: 'exe'}]]) {
    assert.equal((await post({...payload, files})).status, 400);
  }
  assert.equal((await post({...payload, files: [{...file, size: file.size + 1}]})).status, 413);
  assert.equal((await post({...payload, excerpts: ['z'.repeat(112_000)]})).status, 413);
  for (const texts of [[], [''], ['z'.repeat(481)], Array(37).fill('an excerpt')]) {
    assert.equal((await post({...payload, excerpts: texts})).status, 400);
  }
  assert.equal(calls, 0);
  assert.equal((await post(payload)).status, 200);
  assert.equal(calls, 1);
});

test('fixed model receives only text and returns supported questions with verified quotes', async t => {
  const service = await fixture(t, async (url, options) => {
    assert.equal(url, 'https://api.deepseek.com/chat/completions');
    assert.equal(options.redirect, 'error');
    assert.equal(options.headers.Authorization, 'Bearer test-only');
    const request = JSON.parse(options.body);
    assert.equal(request.model, 'deepseek-flash');
    assert.deepEqual(JSON.parse(request.messages[1].content), excerpts.map((text, source) => ({source, text})));
    const items = structuredClone(lessons);
    items[0].questions.unshift({...items[0].questions[0], explanation: 'Not only a test'});
    items[1].questions.push(items[0].questions[1]);
    items.push({...items[0], term: 'Other', quote: 'Invented quotation'});
    return modelResponse(items);
  });
  const result = await service(payload);
  assert.equal(result.status, 200);
  assert.deepEqual(await result.json(), {model: 'deepseek-flash', lessons});
});

test('limit per-instance usage and hide provider errors', async t => {
  let time = 0, calls = 0;
  const post = await fixture(t, async () => { calls++; return new Response('private details', {status: 401}); }, () => time);
  for (let i = 0; i < 20; i++) {
    const result = await post(payload);
    assert.equal(result.status, 502);
    assert.deepEqual(await result.json(), {});
  }
  assert.equal((await post(payload)).status, 429);
  assert.equal(calls, 20);
  time += 600_001;
  assert.equal((await post(payload)).status, 502);
});

// One blank pixel, encoded with canvas.toDataURL('image/jpeg').
const jpeg = 'data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAMCAgICAgMCAgIDAwMDBAYEBAQEBAgGBgUGCQgKCgkICQkKDA8MCgsOCwkJDRENDg8QEBEQCgwSExIQEw8QEBD/2wBDAQMDAwQDBAgEBAgQCwkLEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBD/wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAn/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAP/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/AJVAA//Z';
const figure = {data: jpeg, context: 'Compare the chart labels.'};
const pdf = {...file, extension: 'pdf'};
const visual = {files: [pdf], language: 'zh', figures: [figure]};
const requestVision = (t, send) => fixture(t, send, undefined, '/v1/vision');
const answer = (index, text) => ({index, text});
const packet = figures => Response.json({choices: [{message: {content: JSON.stringify({figures})}}]});

test('vision rejects malformed or excessive input without calling the provider', async t => {
  let calls = 0;
  const post = await requestVision(t, async () => { calls++; return packet([]); });
  assert.equal((await post(null, undefined, 'OPTIONS')).status, 204);
  assert.equal((await post(visual, 'https://example.org')).status, 403);
  assert.equal((await post({...visual, model: 'other'})).status, 400);
  assert.equal((await post({...visual, files: [{...pdf, size: pdf.size + 1}]})).status, 413);
  assert.equal((await post({...visual, figures: ['x'.repeat(1_470_000)]})).status, 413);
  for (const files of [[], [pdf, pdf], [file], [{...pdf, size: 0}]]) {
    assert.equal((await post({...visual, files})).status, 400);
  }
  for (const figures of [[], [null], Array(7).fill(figure), [{...figure, ref: 'page'}],
      [{...figure, context: 'x'.repeat(401)}], [{...figure, data: 'https://example.org/photo.jpg'}],
      [{...figure, data: jpeg + 'AAAA'.repeat(60_000)}], [{...figure, data: jpeg.slice(0, -4)}],
      [{...figure, data: 'data:image/jpeg;base64,/9j/AA=='}]]) {
    assert.equal((await post({...visual, figures})).status, 400);
  }
  assert.equal(calls, 0);
});

test('vision pairs image blocks and context, retains image order and shares the lesson rate limit', async t => {
  let origin;
  const post = await requestVision(t, async (url, options) => {
    assert.equal(url, 'https://api.deepseek.com/chat/completions');
    assert.equal(options.headers.Authorization, 'Bearer test-only');
    const request = JSON.parse(options.body);
    assert.equal(request.model, 'deepseek-flash');
    assert.equal(request.thinking.type, 'disabled');
    assert.equal(request.messages[1].content.length, 12);
    const [label, picture] = request.messages[1].content;
    assert.deepEqual(JSON.parse(label.text), {index: 0, context: figure.context});
    assert.deepEqual(picture, {type: 'image_url', image_url: {url: jpeg}});
    return packet([answer(3, 'B 594'), answer(0, 'A 271'), answer(2, '<script>'), answer(5, 'x'.repeat(901))]);
  });
  for (let i = 0; i < 20; i++) {
    const result = await post({...visual, figures: Array(6).fill(figure)});
    assert.equal(result.status, 200);
    assert.deepEqual(await result.json(), {model: 'deepseek-flash', descriptions: ['A 271', '', '', 'B 594', '', '']});
    origin = new URL(result.url).origin;
  }
  const result = await fetch(origin + '/v1/lessons', {method: 'POST', body: JSON.stringify(payload),
    headers: {Origin: 'https://tywh202.github.io', 'Content-Type': 'application/json'}});
  assert.equal(result.status, 429);
});

test('visual output rejects ambiguous references and never returns upstream details', async t => {
  const replies = [packet([answer(7, 'x')]), packet([answer(0, 'x'), answer(0, 'y')]),
    new Response('sensitive', {status: 401}), new Response('sensitive', {status: 429})];
  const post = await requestVision(t, async () => replies.shift());
  for (const code of [422, 422, 502, 429]) {
    const result = await post({...visual, figures: [figure, figure]});
    assert.equal(result.status, code);
    assert.deepEqual(await result.json(), {});
  }
});

test('course browser sends only selected images and context, using each protocol and no user key in sponsored mode', async t => {
  const controller = new AbortController();
  const personal = {key: 'test-personal', model: 'example', base: 'https://example.org/v1'};
  const content = JSON.stringify({figures: [answer(0, 'A 271')]});
  const outbound = [];
  t.mock.method(globalThis, 'fetch', async (endpoint, options) => {
    const body = JSON.parse(options.body);
    outbound.push({endpoint, headers: options.headers, body});
    assert.equal(options.redirect, 'error');
    assert.equal(options.credentials, 'omit');
    assert.ok(!options.body.includes('private-name'));
    if (body.figures) return Response.json({descriptions: ['A 271']});
    if (body.contents) return Response.json({candidates: [{content: {parts: [{text: content}]}}]});
    if (body.system) return Response.json({content: [{type: 'text', text: content}]});
    return Response.json({choices: [{message: {content}}]});
  });
  for (const protocol of ['openai', 'gemini', 'anthropic', null]) {
    const result = await describeFigures([{...figure, ref: 'private-name', score: 1}],
      protocol && {...personal, protocol}, 'en', controller.signal, {...pdf, name: 'private-name'});
    assert.deepEqual(result, ['A 271']);
  }
  const [openai, gemini, anthropic, sponsored] = outbound;
  assert.equal(openai.endpoint, 'https://example.org/v1/chat/completions');
  assert.equal(openai.headers.Authorization, 'Bearer test-personal');
  assert.equal(openai.body.messages[1].content[1].image_url.url, jpeg);
  assert.equal(gemini.endpoint, 'https://example.org/v1/models/example:generateContent');
  assert.equal(gemini.headers['x-goog-api-key'], 'test-personal');
  assert.deepEqual(gemini.body.contents[0].parts[1].inlineData, {mimeType: 'image/jpeg', data: jpeg.split(',')[1]});
  assert.equal(anthropic.endpoint, 'https://example.org/v1/messages');
  assert.equal(anthropic.headers['x-api-key'], 'test-personal');
  assert.deepEqual(anthropic.body.messages[0].content[1].source,
    {type: 'base64', media_type: 'image/jpeg', data: jpeg.split(',')[1]});
  assert.equal(new URL(sponsored.endpoint).pathname, '/v1/vision');
  assert.deepEqual(sponsored.headers, {'Content-Type': 'application/json'});
  assert.deepEqual(sponsored.body, {...visual, language: 'en'});
});

test('vision errors support cancellation and local OCR fallback without exposing secrets', async t => {
  const personal = {key: 'test-personal', model: 'example', base: 'https://example.org/v1', protocol: 'openai'};
  let code;
  const mock = t.mock.method(globalThis, 'fetch', async () => new Response('test-personal', {status: code}));
  for (const [status, expected] of [[400, 'unsupported'], [401, 'auth'], [429, 'rate'], [504, 'timeout'], [200, 'bad_response']]) {
    code = status;
    await assert.rejects(describeFigures([figure], personal, 'en'), e =>
      e.code === expected && !e.message.includes(personal.key));
  }
  const calls = mock.mock.callCount();
  await assert.rejects(describeFigures([figure], {...personal, base: 'http://example.org'}, 'en'), {code: 'invalid'});
  await assert.rejects(describeFigures([figure], personal, 'en', AbortSignal.abort()), {code: 'aborted'});
  await assert.rejects(describeFigures([figure], null, 'zh', undefined, {...pdf, size: pdf.size + 1}), {code: 'invalid'});
  assert.equal(mock.mock.callCount(), calls);
});
