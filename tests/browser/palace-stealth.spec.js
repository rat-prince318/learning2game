import {test,expect} from '@playwright/test';
import {followPalace} from '../palace-route.mjs';
import {CHECKS,ENTRY,EXIT} from '../../public/rpg/chronicle/palace-layout.js';
import {readFileSync} from 'node:fs';
import {parseStory} from '../../public/rpg/chronicle/script.js';

test('the lantern festival draws the distinct townspeople, stalls and moving fish lantern procession',async({page})=>{
  await page.addInitScript(()=>{
    window.streetFrames={};
    const draw=CanvasRenderingContext2D.prototype.drawImage;
    CanvasRenderingContext2D.prototype.drawImage=function(img,...args){
      const file=img.src?.split('/').pop();
      if(this.canvas.classList.contains('chronicle-stage-canvas')&&file&&/^(actor-fair-|prop-)/.test(file)){
        const log=window.streetFrames[file]??=new Set();
        if(log.size<120)log.add(Math.round(this.getTransform().e));
      }
      return draw.call(this,img,...args);
    };
  });
  await page.goto('/rpg/chronicle.html?rehearsal=festival');
  await expect(page.locator('.chronicle-stage-interact')).toContainText('煎饼');
  await expect.poll(()=>page.evaluate(()=>Object.keys(window.streetFrames).filter(n=>n.startsWith('actor-fair-')).length)).toBeGreaterThanOrEqual(15);
  await expect.poll(()=>page.evaluate(()=>window.streetFrames['actor-fair-lantern.webp']?.size||0)).toBeGreaterThan(4);
  const stamps=await page.evaluate(()=>Object.keys(window.streetFrames));
  for(const n of ['prop-griddle','prop-dates','prop-chestnutpan','actor-fair-ribbon','actor-fair-ivory','actor-fair-indigo'])expect(stamps).toContain(n+'.webp');
});

test('unlocking the archive chest puts its map in the pack, including an earlier save',async({page})=>{
  const slot='edugame.lantern.chronicle.1.history';
  const chapters=parseStory(readFileSync(new URL('../../public/rpg/chronicle/script.zh.md',import.meta.url),'utf8'));
  const bank=JSON.parse(readFileSync(new URL('../../public/rpg/chronicle/history.zh.json',import.meta.url),'utf8')).questions;
  await page.goto('/rpg/chronicle.html');
  await page.evaluate(({slot,at})=>localStorage.setItem(slot,JSON.stringify({
    v:1,chapter:5,at,seed:77,draw:0,choices:{},items:{power:0,ward:0,heal:0},seenNotes:[],encountered:[],answers:{}
  })),{slot,at:chapters[4].events.findIndex(e=>e.key==='archive')});
  await page.reload();await page.getByRole('button',{name:'继续旅程'}).click();
  await expect(page.locator('.chron-trial .question')).toBeVisible();
  await page.keyboard.press('e');await expect(page.getByRole('button',{name:'苍龙境边关通道图'})).toHaveCount(0);
  await page.locator('#reader .reader-head button').click();
  const actual=await page.locator('.chron-trial .question').innerText();
  const answer=bank.find(item=>item.prompt===actual).answer;
  await page.locator('.chron-trial .choices button').nth(answer).click();
  await page.locator('.chron-trial .primary').click();
  await page.keyboard.press('e');await page.getByRole('button',{name:'苍龙境边关通道图'}).click();
  await expect(page.getByRole('img',{name:'边关通道图的宫道局部'})).toBeVisible();
  await page.evaluate(slot=>{const s=JSON.parse(localStorage.getItem(slot));delete s.archiveMap;localStorage.setItem(slot,JSON.stringify(s));},slot);
  await page.reload();await page.getByRole('button',{name:'继续旅程'}).click();
  await expect(page.locator('#story-panel')).toBeVisible();await page.keyboard.press('e');
  await expect(page.getByRole('button',{name:'苍龙境边关通道图'})).toBeVisible();
});

test('the copyists’ map, collision, three sentries, reloading and the actual palace door',async({page})=>{
  test.setTimeout(170000);
  await page.route('**/__palace__',r=>r.fulfill({contentType:'text/html',body:'<meta name="viewport" content="width=device-width"><link rel="stylesheet" href="/rpg/chronicle/stage.css"><style>html,body,main{width:100%;height:100%;padding:0;margin:0}</style><main></main>'}));
  await page.setViewportSize({width:940,height:600});
  const pageErrors=[];page.on('pageerror',e=>pageErrors.push(e.message));
  await page.clock.install();await page.goto('/__palace__');
  const key='chronicle.maze.fixture';
  const mount=()=>page.evaluate(async(key)=>{
    const {mountStage}=await import('/rpg/chronicle/stage.js');
    const current=()=>JSON.parse(localStorage.getItem(key)||'{}');
    window.catches??=[];
    const state=mountStage(document.querySelector('main'),{chapter:8,scene:'宫道·龙警察盘问',lang:'en',target:'墨麟',
      patrolSave:current().patrolMap,onPatrolSave(value){localStorage.setItem(key,JSON.stringify({patrolMap:value}));},
      onInteract(name,result){window.catches.push({name,...result,pos:current().patrolMap.pos});state.setPaused(true);}
    });
    state.setPaused(false);window.next=i=>{state.moveTarget(i);state.setPaused(false);};
  },key);
  await mount();await page.clock.runFor(96);
  const state=()=>page.evaluate(k=>JSON.parse(localStorage.getItem(k)).patrolMap,key);
  await page.keyboard.press('m');await expect(page.getByRole('dialog')).toBeVisible();await expect(page.getByRole('dialog')).toContainText('palace entrance');
  const initialChart=await page.locator('.palace-plan canvas').evaluate(n=>n.toDataURL());
  await page.keyboard.down('d');await page.clock.runFor(390);await page.keyboard.up('d');await page.clock.runFor(80);
  expect(await page.locator('.palace-plan canvas').evaluate(n=>n.toDataURL())).not.toBe(initialChart);
  await page.keyboard.press('Escape');
  await page.keyboard.down('a');await page.clock.runFor(1200);await page.keyboard.up('a');
  // West boundary blocks walking. The archive map can be reopened by touch.
  const west=await state();expect(west.pos[0]).toBeLessThan(ENTRY[0]);expect(west.pos[0]).toBeGreaterThan(1);
  await page.locator('.palace-map-toggle').click();await page.getByRole('button',{name:/Close/}).click();
  for(let i=0;i<4;i++){
    for(let step=0;step<36;step++){
      if((await page.evaluate(()=>window.catches.length))>i)break;
      await followPalace(page,key);
      if(i===0&&step===1){
        await page.keyboard.press('m');
        const before=(await state()).pos;
        await page.reload();await mount();await page.clock.runFor(80);
        expect((await state()).pos).toEqual(before);
      }
    }
    const seen=await page.evaluate(()=>window.catches);
    expect(seen.length,JSON.stringify(await state())).toBe(i+1);
    expect(seen[i].patrol).toBe(i);
    if(i<3){expect(seen[i].pos[0]).toBeLessThan(CHECKS[i][0]+1);await page.evaluate(i=>window.next(i),i+1);}
    else expect(Math.hypot(seen[i].pos[0]-EXIT[0],seen[i].pos[1]-EXIT[1])).toBeLessThan(1);
  }
  expect((await page.evaluate(()=>window.catches)).map(c=>c.name)).toEqual(['龙警察甲','提灯巡卫','白角斥候','宫门']);
  expect(pageErrors).toEqual([]);
});
