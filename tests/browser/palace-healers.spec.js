import {test,expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {parseStory} from '../../public/rpg/chronicle/script.js';

const chapter=parseStory(readFileSync(new URL('../../public/rpg/chronicle/script.zh.md',import.meta.url),'utf8'))[7];
const slot='edugame.lantern.chronicle.1.history.after-dragon';

test('the general fetches the physicians, and the king stays bandaged in the hall and speaking portrait after a reload',async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.addInitScript(()=>{
    const original=CanvasRenderingContext2D.prototype.drawImage;
    window.stageCast=[];
    CanvasRenderingContext2D.prototype.drawImage=function(image,...args){
      if(this.canvas.classList.contains('chronicle-stage-canvas')&&image instanceof HTMLImageElement){
        const name=image.src.split('/').at(-1);
        if(name==='dragonhall.webp'&&args.length===4)window.stageCast=[];
        if(name.startsWith('actor-'))window.stageCast.push(name);
      }
      return original.call(this,image,...args);
    };
  });
  await page.goto('/rpg/chronicle.html?lang=zh&rehearsal=after-dragon');
  await expect(page.locator('#story-panel .speech p')).toBeVisible();
  const start=chapter.events.findIndex(e=>e.line===1798);
  await page.evaluate(({slot,start})=>{
    const save=JSON.parse(localStorage.getItem(slot));save.at=start;save.storyOrder=2;
    localStorage.setItem(slot,JSON.stringify(save));
  },{slot,start});
  await page.reload();
  const cast=name=>page.evaluate(name=>window.stageCast.filter(s=>s===name).length,name);
  const next=()=>page.locator('#story-panel .primary').click();
  const portrait=()=>page.locator('#story-panel .portrait').evaluate(e=>e.style.backgroundImage);
  await expect.poll(()=>cast('actor-dragon-hurt.webp')).toBe(1);
  await expect.poll(()=>cast('actor-physician.webp')).toBe(0);
  await next(); // The general exits through the gallery.
  await expect.poll(()=>cast('actor-general.webp')).toBe(0);
  await expect.poll(()=>cast('actor-prince-rest.webp')).toBe(1);
  await next(); await next(); await next();
  await expect.poll(portrait).toContain('actor-dragon-hurt.webp');
  await next();await next(); // He leads three healers back to his sister.
  for(const name of ['physician','physician-linen','physician-splint'])await expect.poll(()=>cast('actor-'+name+'.webp')).toBe(1);
  await expect.poll(()=>cast('actor-general.webp')).toBe(1);
  await next(); // The physicians position the splint before closing the chest dressing.
  await expect.poll(()=>cast('actor-dragon-hurt.webp')).toBe(1);
  await next();
  await expect.poll(()=>cast('actor-dragon-treated.webp')).toBe(1);
  await page.reload();
  await expect.poll(()=>cast('actor-dragon-treated.webp')).toBe(1);
  for(const name of ['physician','physician-linen','physician-splint'])await expect.poll(()=>cast('actor-'+name+'.webp')).toBe(1);
  for(let i=0;i<14;i++){
    if(await page.locator('#story-panel .speaker').textContent()==='灰冠')break;
    await next();
  }
  await expect.poll(portrait).toContain('actor-dragon-treated.webp');
  await expect.poll(()=>cast('actor-dragon-treated.webp')).toBe(1);
});
