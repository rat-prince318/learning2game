import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {parseStory} from '../public/rpg/chronicle/script.js';

const read = file => readFileSync(new URL('../public/rpg/chronicle/' + file, import.meta.url), 'utf8');

test('spoken addresses flow into the rest of the sentence in both languages', () => {
  for (const chapter of parseStory(read('script.zh.md'))) {
    const english = JSON.parse(read('en-' + chapter.number + '.json'));
    for (const line of chapter.events.filter(event => event.speaker)) {
      const location = 'chapter ' + chapter.number + ', ' + line.speaker + ', line ' + line.line;
      assert.doesNotMatch(line.text, /[。？！]，|，[。？！]/u, location);
      // An introduction such as “墨麟。” is a complete answer; the failure is
      // separating a direct address from the words that the speaker says to them.
      assert.doesNotMatch(line.text, /(?:^|）)(?:小丫头|哥|大哥|墨麟|龙王|陛下|翎儿|将军)。[你我请跟听多臣]/u, location);
      assert.doesNotMatch(english[line.line], /(?:^|\) )(?:Your Majesty|General|Brother|Molin|Chiling|Aunt Liu|Jia)\. (?:Please|I |My |Stand |Slow |If |Thank |When |Let)/, location);
    }
  }
});
