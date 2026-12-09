import {test,expect} from '@playwright/test';

async function mount(page,opts={}){
  await page.route('**/__dragon_test__',r=>r.fulfill({contentType:'text/html',body:'<meta name="viewport" content="width=device-width,initial-scale=1"><main id="arena"></main>'}));
  await page.goto('/__dragon_test__');
  await page.clock.install();
  await page.evaluate(async opts=>{
    const {mountDragon}=await import('/rpg/chronicle/dragon.js');
    const {newFight}=await import('/rpg/chronicle/dragon-rules.js');
    const questions=Array.from({length:20},(_,i)=>({id:'q'+i,prompt:'Question '+i+': solve $x+2=4$.',options:['2','8','6','9'],answer:0,note:'n',explanation:'Subtract 2.'}));
    const items={ward:3,power:3,heal:3};
    const s=newFight(questions.length,items,Date.now());s.attack=opts.attack||'fire';s.hits=opts.hits||0;s.kingHp=100-s.hits*5;
    window.wins=0;window.checks=0;
    window.requests=[];
    const grade=opts.remote?async(q,choice,nonce)=>{window.checks++;return new Promise((resolve,reject)=>{
      const reply=()=>resolve({correct:choice===0,explanation:'Subtract 2.',answer:0});window.offline=reject;window.reply=reply;
      window.requests.push({nonce,reply,reject});
    });}:undefined;
    window.remount=state=>mountDragon(document.getElementById('arena'),{questions,lang:opts.lang||'en',heroName:'Chang',resume:state,items:state.items,
      notes:[{id:'n',title:'Arithmetic',body:'Subtract the same quantity on both sides.',source:'Workbook, p. 1'}],grade,onSave:state=>window.saved=state,onWin:report=>{window.wins++;window.report=report;}});
    window.stopDuel=window.remount(s);
  },opts);
  await page.waitForFunction(()=>document.querySelector('.dr-arena')?.dataset.phase==='windup');
}
const phase=(page,value)=>expect(page.locator('.dr-arena')).toHaveAttribute('data-phase',value);
const step=(page,ms)=>page.clock.runFor(ms);
const choice=(page,i,slot='current')=>page.locator('[data-slot='+slot+'] .dr-option').nth(i).click({force:true});

test('the court times answers, reveals the next tell, and starts another attack automatically',async({page})=>{
  await mount(page);await step(page,1600);await phase(page,'question');
  await expect(page.locator('[data-slot=current] .dr-dial')).toHaveAttribute('role','timer');
  await expect(page.locator('.dr-hero')).toContainText('HP');await expect(page.locator('.dr-hero')).toContainText('Chang');
  await page.getByRole('button',{name:'Field notes'}).click();
  await expect(page.getByText('Workbook, p. 1')).toBeVisible();
  const untilDeadline=await page.evaluate(()=>Math.max(0,window.saved.deadline-Date.now()));
  await page.clock.fastForward(untilDeadline+80);await phase(page,'result');
  await expect(page.locator('.dr-manual')).toBeHidden();
  await expect(page.locator('[data-slot=current]')).toContainText('Too late');
  await expect(page.locator('[data-dr-action=next]')).toHaveCount(0);
  const next=await page.evaluate(()=>window.saved.queuedAttack);
  await page.clock.fastForward(5300);
  await expect(page.locator('.dr-arena')).toHaveAttribute('data-phase',/^(windup|question)$/);await expect(page.locator('.dr-arena')).toHaveAttribute('data-attack',next);
  await expect(page.locator('.dr-hero')).toContainText('75 / 100');
  await page.getByRole('button',{name:/Bandage/}).click();
  await expect(page.locator('.dr-hero')).toContainText('90 / 100');
});

test('grading waits for the submitted answer through a network interruption, then the duel advances',async({page})=>{
  await mount(page,{remote:true,lang:'zh',attack:'shade'});await step(page,1650);await choice(page,0);await page.waitForFunction(()=>window.checks===1);
  await page.clock.fastForward(30000);await phase(page,'question');await expect(page.locator('.dr-hero')).toContainText('100 / 100');
  await page.evaluate(()=>window.offline(Error('Offline')));
  await page.getByRole('button',{name:'重新判定'}).click();await page.evaluate(()=>window.reply());
  await phase(page,'result');await expect(page.locator('.dr-arena')).toHaveAttribute('data-hits','1');
  expect(await page.evaluate(()=>window.checks)).toBe(2);await page.clock.fastForward(1900);await phase(page,'windup');
});

test('correct counters open the cracked floor and then the rift, and the twentieth ordinary counter ends the battle',async({page})=>{
  await mount(page,{hits:6,attack:'dive'});await step(page,1600);
  for(let n=7;n<=20;n++){
    await choice(page,0);await expect(page.locator('.dr-arena')).toHaveAttribute('data-hits',String(n));
    await expect(page.locator('.dr-arena')).toHaveAttribute('data-tier',n>=14?'3':'2');
    if(n<20){await page.clock.fastForward(1800);await page.clock.fastForward(1620);await phase(page,'question');}
  }
  await phase(page,'won');await page.getByRole('button',{name:'Approach Graycrown'}).click();expect(await page.evaluate(()=>window.wins)).toBe(1);
});

test('a heavy dive stuns, a charm mitigates the next hit, and portrait layout keeps the question usable',async({page})=>{
  await page.setViewportSize({width:390,height:844});await page.emulateMedia({reducedMotion:'reduce'});
  await mount(page,{lang:'zh',attack:'dive'});await step(page,1600);await page.getByRole('button',{name:/护身符/}).click();await choice(page,1);
  await phase(page,'result');await expect(page.locator('.dr-hero')).toContainText('83 / 100');
  expect(await page.evaluate(()=>window.saved.stunnedUntil>window.saved.started)).toBe(true);
  expect(await page.locator('[data-slot=current]').evaluate(n=>n.scrollWidth<=n.clientWidth+1)).toBe(true);
});


test('both telegraphs expose independent answers, timers and retry IDs even through a restore',async({page})=>{
  await mount(page,{remote:true,attack:'fire'});await step(page,1650);await page.clock.fastForward(10900);
  await expect(page.locator('.dr-arena')).toHaveAttribute('data-overlap','true');
  const second=page.locator('[data-slot=incoming]'),first=page.locator('[data-slot=current]');
  await expect(second.locator('.dr-dial')).toBeVisible();
  expect(await first.locator('.dr-prompt').innerText()).not.toBe(await second.locator('.dr-prompt').innerText());
  await choice(page,0,'incoming');await choice(page,0);
  await page.waitForFunction(()=>window.requests.length===2);
  await page.evaluate(()=>{const previous=structuredClone(window.saved);window.stopDuel();window.stopDuel=window.remount(previous);});
  await first.locator('[data-dr-action=retry]').click();await second.locator('[data-dr-action=retry]').click();
  await page.waitForFunction(()=>window.requests.length===4);
  expect(await page.evaluate(()=>window.requests.map(x=>x.nonce))).toEqual(await page.evaluate(()=>{
    const [a,b]=window.requests;return [a.nonce,b.nonce,b.nonce,a.nonce];
  }));
  await page.evaluate(()=>window.requests[3].reply());
  await expect(page.locator('.dr-arena')).toHaveAttribute('data-king-hp','95');
  await expect(first).toHaveAttribute('data-phase','question');await expect(second).toHaveAttribute('data-phase','result');
  await page.evaluate(()=>{window.requests[0].reply();window.requests[1].reply();window.requests[2].reply();});
  await expect(page.locator('.dr-arena')).toHaveAttribute('data-king-hp','90');
});
test('while the general burns, a new move can be answered and a bandage or a ward can be used',async({page})=>{
  await mount(page,{attack:'fire'});await step(page,1650);await choice(page,1);
  await page.clock.fastForward(1750);await phase(page,'windup');
  await page.clock.fastForward(1620);await phase(page,'question');
  await expect(page.locator('.dr-arena')).toHaveAttribute('data-burn','2');
  await page.locator('[data-item=ward]').click();
  await expect(page.locator('.dr-arena')).toHaveAttribute('data-ward','true');
  await choice(page,0);await expect(page.locator('.dr-arena')).toHaveAttribute('data-hits','1');
  await page.clock.fastForward(1800);await expect(page.locator('.dr-hero')).toContainText('80 / 100');
  await page.locator('[data-item=heal]').click();await expect(page.locator('.dr-hero')).toContainText('95 / 100');
});
test('power draught can end the duel before twenty counters and identifies the final hit by health',async({page})=>{
  await mount(page,{hits:17});await step(page,1600);
  for(const hp of [5,0]){if(hp)await page.locator('[data-item=power]').click();await choice(page,0);
    await expect(page.locator('.dr-arena')).toHaveAttribute('data-king-hp',String(hp));
    if(hp){await page.clock.fastForward(1800);await page.clock.fastForward(1620);}
  }
  await phase(page,'won');await expect(page.locator('.dr-arena')).toHaveAttribute('data-hits','19');
  await page.getByRole('button',{name:'Approach Graycrown'}).click();
  expect(await page.evaluate(()=>window.report)).toEqual({used:19});
});

test('the two mobile cards leave the general visible and keyboard shortcuts target separate attacks',async({page})=>{
  await page.setViewportSize({width:390,height:844});await mount(page,{attack:'shade'});await step(page,1650);await page.clock.fastForward(10900);
  const cards=await page.locator('[data-slot]').evaluateAll(ns=>ns.map(n=>{const r=n.getBoundingClientRect();return {top:r.top,bottom:r.bottom};}));
  const canvas=await page.locator('canvas').boundingBox();
  expect(cards[0].top).toBeGreaterThan(cards[1].bottom);
  expect(cards[1].top).toBeGreaterThan(canvas.y+canvas.height*.85);
  await page.keyboard.press('Shift+1');await expect(page.locator('[data-slot=incoming]')).toHaveAttribute('data-phase','result');
  await expect(page.locator('[data-slot=current]')).toHaveAttribute('data-phase','question');
  await page.keyboard.press('1');await expect(page.locator('.dr-arena')).toHaveAttribute('data-king-hp','90');
});

test('a restored king keeps the torn silhouette while diving and the HUD follows actual damage',async({page})=>{
  await mount(page,{hits:11,attack:'dive'});
  const arena=page.locator('.dr-arena');
  await expect(arena).toHaveAttribute('data-wound','2');
  await step(page,1600);
  await page.locator('[data-item=power]').click();
  await choice(page,0);
  await expect(arena).toHaveAttribute('data-king-hp','35');
  await expect(page.locator('.dr-king')).toContainText('Broken chest scales');
  const shapes=await page.evaluate(async()=>{
    const {kingSprites}=await import('/rpg/chronicle/dragon-damage.js');
    const art={};
    for(const key of ['torso','wing-left','wing-right','coil','bank','strike','land']){
      const im=new Image();im.src='/rpg/chronicle/dragon-art/'+key+'.webp';await im.decode();art[key]=im;
    }
    const sprite=kingSprites(art);
    const wounds=new Image();wounds.src='/rpg/chronicle/dragon-art/battle-wounds.webp';await wounds.decode();
    const countPixels=src=>{
      const canvas=document.createElement('canvas');canvas.width=src.width;canvas.height=src.height;
      const ctx=canvas.getContext('2d');ctx.drawImage(src,0,0);
      const rgba=ctx.getImageData(0,0,canvas.width,canvas.height).data;
      let opaque=0,blood=0;
      for(let i=0;i<rgba.length;i+=4){
        const r=rgba[i],g=rgba[i+1],b=rgba[i+2],a=rgba[i+3];
        if(a>128)opaque++;
        if(a>160&&r>46&&g<82&&r>g*1.6&&r>b*1.23)blood++;
      }
      return {opaque,blood};
    };
    return Object.keys(art).map(key=>{
      const samples=[0,1,2,3,4].map(n=>countPixels(sprite(key,n)));
      return {key,areaLost:samples[0].opaque-samples[4].opaque,blood:samples.map(s=>s.blood)};
    });
  });
  for(const {key,areaLost,blood} of shapes){
    expect(areaLost,key+' should lose parts of its silhouette').toBeGreaterThan(25);
    if(!key.startsWith('wing-')){
      for(let stage=1;stage<=4;stage++){
        expect(blood[stage],key+' should retain and accumulate wounds at '+stage).toBeGreaterThan(blood[stage-1]+100);
      }
    }
  }
});
