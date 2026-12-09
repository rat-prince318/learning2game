import {test,expect} from '@playwright/test';

test('the prince breaks blade contact, pushes the general back and holds his ground after a reload',async({page})=>{
  // Read actual painted sprite landmarks so an animation that only moves an
  // invisible actor, or that a fast click skips, fails this check.
  await page.addInitScript(()=>{
    const draw=CanvasRenderingContext2D.prototype.drawImage;
    CanvasRenderingContext2D.prototype.drawImage=function(image,...args){
      const key=image.src?.split('/').pop();
      if(this.canvas.classList.contains('chronicle-stage-canvas')&&key){
        if(key==='dragonhall.webp')window.tableau={};
        if(window.tableau){
          const [x,y,w,h]=args.slice(-4),m=this.getTransform();
          const point=(u,v)=>{const p=new DOMPoint(x+w*u,y+h*v).matrixTransform(m);return [p.x,p.y];};
          if(key==='actor-dragon-hurt.webp')window.tableau.neck=point(.222,.794);
          if(key==='hero-cut.webp')window.tableau.blade=point(469/470,61/313);
          if(key==='dragon-general.webp')window.tableau.general=point(.5,1);
          if(key==='actor-prince-shield.webp')window.tableau.guard=point(.5,1);
          if(key==='actor-prince-run.webp')window.tableau.runner=point(.5,1);
        }
      }
      return draw.call(this,image,...args);
    };
  });
  await page.goto('/rpg/chronicle.html?lang=zh&rehearsal=after-dragon');
  const speech=page.locator('#story-panel .speech p'),next=page.locator('#story-panel .primary');
  await expect(speech).toContainText('烟尘');
  await expect.poll(()=>page.evaluate(()=>Boolean(window.tableau?.blade&&window.tableau?.neck))).toBe(true);
  const gap=await page.evaluate(()=>Math.hypot(...window.tableau.blade.map((p,i)=>p-window.tableau.neck[i])));
  expect(gap).toBeLessThan(4);
  await page.clock.install();
  await page.clock.pauseAt(await page.evaluate(()=>new Date(Date.now()+160).toISOString()));
  await page.evaluate(()=>{
    const button=()=>document.querySelector('#story-panel .primary');
    for(let i=0;i<35;i++){
      if(document.querySelector('#story-panel .speech p').textContent.includes('护住父王'))break;
      button().click();
    }
  });
  await expect(speech).toContainText('护住父王');
  await next.evaluate(b=>{b.click();b.click();b.click();});
  await page.clock.runFor(400);
  await expect(speech).toContainText('护住父王');
  expect(await page.evaluate(()=>Boolean(window.tableau.blade&&window.tableau.runner))).toBe(true);
  await page.clock.runFor(900);
  await expect(speech).toContainText('你是他儿子');
  const guarded=()=>page.evaluate(()=>{const {general,guard,neck,blade}=window.tableau||{};
    return Boolean(!blade&&general&&guard&&neck&&general[0]+60<guard[0]&&guard[0]<neck[0]);
  });
  await expect.poll(guarded).toBe(true);
  await page.reload();await expect(speech).toContainText('你是他儿子');await page.clock.runFor(600);
  await expect.poll(guarded).toBe(true);
});
