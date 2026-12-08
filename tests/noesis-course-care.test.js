import { test } from 'node:test';
import assert from 'node:assert/strict';
import { rememberToken, deletionToken, forgetToken, bindImportToken, privacyHTML,
  courseMetadataHTML, sourceReferencesHTML, riftOriginLabel } from '../public/rpg/noesis/course-care.js';

test('import receipt becomes a campaign deletion credential and the job credential is removed', () => {
  rememberToken('job', 'j-test', 'receipt-secret');
  bindImportToken('j-test', 'c-test');
  assert.equal(deletionToken('job', 'j-test'), '');
  assert.equal(deletionToken('campaign', 'c-test'), 'receipt-secret');
  assert.equal(deletionToken('campaign', 'other-course'), '');
  forgetToken('campaign', 'c-test');
  assert.equal(deletionToken('campaign', 'c-test'), '');
});

test('processing disclosure follows actual capability and never promises offline for unavailable service', () => {
  assert.match(privacyHTML({mode:'offline',external_models:false}, 'en'), /no external models/);
  assert.match(privacyHTML({mode:'live',external_models:true,provider:'Example'}, 'en'), /sent to Example/);
  assert.match(privacyHTML({mode:'unavailable',external_models:false}, 'en'), /unavailable/);
  assert.doesNotMatch(privacyHTML(null, 'en'), /no external models/);
});

test('legacy and starter items never claim observed mistakes', () => {
  assert.equal(riftOriginLabel('starter','en'), 'Starter practice');
  assert.equal(riftOriginLabel(undefined,'en'), 'Legacy review item');
  assert.equal(riftOriginLabel('incorrect','en'), 'Recorded mistake');
  assert.match(courseMetadataHTML({}, 'en'), /Legacy content/);
});

test('source notices and tool labels cannot inject HTML or disclose a receipt', () => {
  const html = courseMetadataHTML({
    review_status:'passed', delete_token:'never-display',
    authoring_profile:{id:'review'},
    warnings:['<img src=x onerror=alert(1)>'],
    omissions:[{reason:'<script>unsafe()</script>'}],
    tool_calls:[{name:'<svg>',origin:'model',status:'ok'}],
    learning_statistics:{total_answers:3,correct_answers:2},
  }, 'en');
  assert.doesNotMatch(html, /<img|<script|<svg|never-display/);
  assert.match(html, /&lt;script&gt;/);
  assert.match(html, /3 recorded answers, 2 correct/);
  assert.match(html, /including repeated attempts/);
  assert.match(html, /Model call/);
});

test('omissions retain location and all reasons, while image quotes identify visual interpretation', () => {
  const html = courseMetadataHTML({omissions:[{label:'lesson.pdf, page 2',reason:'question_review_failed',reason_codes:['question_review_failed','profile_mismatch']}]}, 'zh');
  assert.match(html, /lesson.pdf, page 2/);
  assert.match(html, /独立作答/);
  assert.match(html, /学习目标/);
  const quotes = sourceReferencesHTML([{kind:'image',source_id:'s1-i1',quote:'<arrow> A to B'}], [{source_id:'s1-i1',label:'diagram.png'}], 'en');
  assert.match(quotes, /Visual interpretation/);
  assert.match(quotes, /diagram.png/);
  assert.match(quotes, /&lt;arrow&gt;/);
  assert.doesNotMatch(quotes, /<arrow>/);
});
