import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {parseStory, eligible, restoreStoryOrder} from '../public/rpg/chronicle/script.js';
import {cleanName,addressGeneral} from '../public/rpg/chronicle/general-name.js';
import {direction, names} from '../public/rpg/chronicle/direction.js';

const asset = name => readFileSync(new URL('../public/rpg/chronicle/' + name, import.meta.url),'utf8');
const manuscript = asset('script.zh.md');
const chapters = parseStory(manuscript);
test('each authored speech has its speaker, an English counterpart, and its original Chinese text',()=>{
  const lines=manuscript.split(/\r?\n/);
  assert.equal(chapters.length,8);
  for (const ch of chapters) {
    const english=JSON.parse(asset('en-'+ch.number+'.json'));
    const speeches=ch.events.filter(e=>e.kind==='line');
    assert.deepEqual(Object.keys(english).map(Number),speeches.map(e=>e.line));
    for (const e of speeches) {
      assert.ok(english[e.line]?.trim());
      assert.ok(!e.speaker || names[e.speaker]);
      assert.ok(lines.slice(e.line-1,e.line-1+e.text.split('\n').length).join('\n').includes(e.text));
      assert.doesNotMatch(e.text,/此处留给策划|下一轮继续|系统提示/);
    }
    for (const e of ch.events.filter(e=>e.kind==='scene')) assert.ok(direction(ch.number,e.title));
  }
});
test('the reef and the ridge meet at the yard and both endings continue past the final choice',()=>{
  const route=(n,choices)=>chapters[n-1].events.filter(e=>eligible(e,choices));
  assert.deepEqual(route(2,{route:'sea'}).filter(e=>e.kind==='trial').map(e=>e.key),['reef']);
  assert.deepEqual(route(2,{route:'land'}).filter(e=>e.kind==='trial').map(e=>e.key),['ridge']);
  assert.equal(route(3,{}).filter(e=>e.kind==='ride').length,1);
  assert.equal(route(7,{}).filter(e=>e.kind==='gift').length,1);
  for (const ending of ['home','stay']) {
    const events=route(8,{ending});
    assert.ok(events.some(e=>e.key==='dragon'&&e.count===20));
    assert.ok(events.at(-1).branch===ending && events.at(-1).kind==='line');
  }
});


test('the chosen name follows introductions and family dialogue in both languages',()=>{
  const name=cleanName('  沈衡  ');
  assert.equal(name,'沈衡');
  assert.equal(Array.from(cleanName('龍'.repeat(27))).length,20);
  for(const ch of chapters){
    const en=JSON.parse(asset('en-'+ch.number+'.json'));
    for(const event of ch.events.filter(e=>e.kind==='line')){
      assert.equal(addressGeneral(event,event.text,'','zh'),event.text);
      if([77,102,131,157,760,773,778,790,818,843,849,854,1715,1734,1746,1752,1877,1902].includes(event.line)){
        assert.ok(addressGeneral(event,event.text,name,'zh').includes(name),'ZH line '+event.line);
        assert.ok(addressGeneral(event,en[event.line],'Rowan','en').includes('Rowan'),'EN line '+event.line);
      }
      if(!event.speaker||[301,686,765,1485].includes(event.line)){
        assert.equal(addressGeneral(event,event.text,name,'zh'),event.text);
        assert.equal(addressGeneral(event,en[event.line],'Rowan','en'),en[event.line]);
      }
    }
  }
});

test('an earlier palace save follows its speech when Chiling’s request moves before the choice',()=>{
  const court=chapters[7],index=line=>court.events.findIndex(e=>e.line===line);
  for(const [oldAt,line] of [
    [149,1874],[150,1877],[151,1935],[152,1941],[170,1989],
    [171,1993],[172,1877],[181,1902],[190,1927],[191,1996],[217,2064],
  ]){
    const old={v:1,chapter:8,at:oldAt,choices:oldAt>=171?{ending:'stay'}:{}};
    const upgraded=restoreStoryOrder(old,court);
    assert.equal(upgraded.at,index(line),'legacy event '+oldAt);
    assert.equal(restoreStoryOrder(upgraded,court).at,index(line));
  }
  assert.equal(restoreStoryOrder({chapter:8,at:218,done:true},court).at,court.events.length);
});
