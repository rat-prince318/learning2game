import {test,expect} from '@playwright/test';
import {parseStory} from '../../public/rpg/chronicle/script.js';
import {readFileSync} from 'node:fs';

const source=readFileSync(new URL('../../public/rpg/chronicle/script.zh.md',import.meta.url),'utf8');
const cueKeys=new Set(['title','cart','b-dragon-2','b-dragon-3']);
for(const chapter of parseStory(source)){
  cueKeys.add('in'+chapter.number);
  if(chapter.number<8)cueKeys.add('out'+chapter.number);
  for(const e of chapter.events){
    if(e.kind==='scene')cueKeys.add('s'+e.line);
    if(e.kind==='trial')cueKeys.add('b-'+e.key);
  }
}

test('every story scene and battle maps to a different credited recording served locally',async({request})=>{
  const manifest=await request.get('/rpg/chronicle/music/tracks.json');
  expect(manifest.ok()).toBeTruthy();
  const tracks=await manifest.json();
  expect(Object.keys(tracks).sort()).toEqual([...cueKeys].sort());
  const identifiers=new Set();
  for(const [cue,track] of Object.entries(tracks)){
    expect(identifiers.has(track.isrc),track.title).toBe(false);identifiers.add(track.isrc);
    expect(track.seconds).toBeGreaterThan(35);
    const head=await request.head('/rpg/chronicle/music/'+cue+'.mp3');
    expect(head.ok(),cue).toBeTruthy();
    expect(Number(head.headers()['content-length']),cue).toBeGreaterThan(200000);
  }
});

test('title and opening play decoded music, changing languages preserves the name, and credits open',async({page})=>{
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/rpg/chronicle.html?lang=zh');
  await page.getByLabel('将军姓名').click();
  await page.getByLabel('将军姓名').fill('阿衡');
  await expect(page.locator('html')).toHaveAttribute('data-score','title',{timeout:15000});
  await page.getByRole('button',{name:'English'}).click();
  await expect(page.getByLabel('General’s name')).toHaveValue('阿衡');
  await page.getByRole('button',{name:'Music credits'}).click();
  await expect(page.locator('#reader li a')).toHaveCount(cueKeys.size);
  await page.getByRole('button',{name:'Close',exact:true}).click();
  await page.getByRole('button',{name:'Begin journey'}).click();
  await expect(page.locator('html')).toHaveAttribute('data-score','in1',{timeout:15000});
  await expect(page.locator('#story-panel')).toBeVisible();
  expect(await page.evaluate(()=>JSON.parse(localStorage.getItem('edugame.lantern.chronicle.1.history')).heroName)).toBe('阿衡');
  expect(errors).toEqual([]);
});
