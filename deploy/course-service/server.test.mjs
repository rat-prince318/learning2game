import assert from 'node:assert/strict';
import {once} from 'node:events';
import {test} from 'node:test';
import {courseServer} from './server.mjs';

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

async function fixture(t, send, now) {
  const server = courseServer({key: 'test-only', send, now});
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => server.close());
  const url = 'http://127.0.0.1:' + server.address().port + '/v1/lessons';
  return (body, origin = 'https://tywh202.github.io', method = 'POST') => fetch(url, {
    method, headers: {origin, 'Content-Type': 'application/json'},
    body: body && JSON.stringify(body),
  });
}

function modelResponse(items = lessons) {
  const content = JSON.stringify({lessons: items});
  return Response.json({choices: [{message: {content}}]});
}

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
