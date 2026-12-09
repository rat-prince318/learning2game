import {test,expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {parseStory} from '../../public/rpg/chronicle/script.js';

const events=parseStory(readFileSync(new URL('../../public/rpg/chronicle/script.zh.md',import.meta.url),'utf8'))[7].events;
const english=JSON.parse(readFileSync(new URL('../../public/rpg/chronicle/en-8.json',import.meta.url),'utf8'));
const normalized=s=>s.replace(/\s+/gu,'');

for(const [lang,branch,width,height] of [['zh','home',1360,880],['en','stay',390,844]]){
  test(lang+' epilogue shows the original passages, closes the cover and offers all three actions',async({page})=>{
    await page.setViewportSize({width,height});
    await page.clock.install();await page.goto('/rpg/chronicle.html?lang='+lang+'&preview='+(branch==='home'?'book':'book-stay'));
    const book=page.locator('.history-finale'),phase=await book.getAttribute('data-phase');
    expect(phase).toBe('arrival');await page.clock.runFor(3650);
    const atlas=page.getByRole('img',{name:lang==='en'?/Atlas of nine realms/:/九国疆域图/});
    await expect(atlas.locator('.hf-realm')).toHaveCount(9);
    const valley=atlas.locator('.hf-valley');
    await expect(valley).toHaveText(lang==='en'?'Dragon Realm':'苍龙境');
    const legible=await atlas.evaluate(el=>{
      const bounds=el.getBoundingClientRect();
      const labels=[...el.children].map(label=>label.getBoundingClientRect());
      return labels.every((r,i)=>r.left>=bounds.left&&r.right<=bounds.right&&r.top>=bounds.top&&r.bottom<=bounds.bottom&&
        labels.slice(i+1).every(s=>r.right<=s.left||s.right<=r.left||r.bottom<=s.top||s.bottom<=r.top));
    });
    expect(legible).toBe(true);
    const read=page.locator('.hf-passage'),control=page.locator('.hf-controls button').first();
    await control.click();const first=await read.innerText();await page.clock.runFor(25000);
    expect(await read.innerText()).toBe(first);
    const passages=[];
    for(let i=0;i<100&&await book.getAttribute('data-phase')==='reading';i++){
      passages.push(await read.textContent());
      expect(await read.evaluate(el=>el.scrollHeight<=el.clientHeight+1)).toBe(true);
      await page.locator('.hf-controls button').last().click();
    }
    const source=events.filter(e=>e.epilogue&&e.branch===branch).map(e=>lang==='en'?english[e.line]:e.text);
    expect(normalized(passages.join(''))).toBe(normalized(source.join('')));
    await expect(book).toHaveAttribute('data-phase','rest');
    await page.clock.runFor(4900);await expect(book).toHaveAttribute('data-phase','rest');
    await page.clock.runFor(150);await expect(book).toHaveAttribute('data-phase','closing');
    await page.clock.runFor(2450);await expect(book).toHaveAttribute('data-phase','cover');
    await page.clock.runFor(3550);await expect(book).toHaveAttribute('data-phase','actions');
    expect(await page.locator('.hf-actions button').count()).toBe(3);
    const actions=page.locator('.hf-actions button');
    await actions.nth(2).click();await expect(page.locator('#reader')).toBeVisible();
    await page.keyboard.press('Escape');
    await actions.first().click();await expect(page.locator('#reader input')).toBeVisible();
    await page.locator('#reader button').last().click();
    await expect(page.locator('#curtain')).toBeVisible();await expect(book).toHaveCount(0);
    await page.clock.runFor(4100);await expect(page.locator('#chapter-label')).toContainText(lang==='en'?'Chapter 1':'第一章');
  });
}
