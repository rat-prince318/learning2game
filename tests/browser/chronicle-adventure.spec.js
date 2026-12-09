import {test, expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {followPalace} from '../palace-route.mjs';

const samples = Object.fromEntries(['zh','en'].map(lang => {
  const course = JSON.parse(readFileSync(new URL('../../public/rpg/chronicle/history.'+lang+'.json',import.meta.url)));
  return [lang, new Map(course.questions.map(q=>[q.prompt, q]))];
}));
const slot = 'edugame.lantern.chronicle.1.history';

async function inspect(page) {
  return page.evaluate(key=>{
    const get = s=>document.querySelector(s);
    const s=JSON.parse(localStorage.getItem(key)||'null');
    const shown=id=>get(id)&&!get(id).hidden;
    return {s, curtain:shown('#curtain'), speech:shown('#story-panel'), walk:shown('#objective'),
      trial:shown('#trial-panel')&&Boolean(get('.chron-trial')), choice:shown('#choice-panel'),
      mine:get('.mine-run')?.dataset.phase, dragon:get('.dr-arena')?.dataset.phase,
      error:get('.toast-error')?.textContent, quest:get('#objective')?.textContent};
  },slot);
}
async function click(page,selector) {
  await page.locator(selector).click({force:true, timeout:3500});
}
async function closeHistoryBook(page) {
  await page.clock.runFor(600);
  while(await page.locator('.history-finale').getAttribute('data-phase')==='reading'){
    await click(page,'.hf-controls button:last-child');
  }
  await page.clock.runFor(9500);
  await expect(page.locator('.hf-actions')).toBeVisible();
}
async function solve(page, prompt, buttons, bank) {
  const text=(await page.locator(prompt).innerText()).trim();
  const q=bank.get(text);
  expect(q, 'Missing built-in question: '+text).toBeTruthy();
  await page.locator(buttons).nth(q.answer).click({force:true});
}
async function playTo(page,{route, ending, lang, stop, history}) {
  const bank=samples[lang];
  for(let step=0;step<580;step++) {
    const v=await inspect(page);
    expect(v.error).toBeFalsy();
    if(v.s && stop(v.s))return v.s;
    if(v.s)history.chapters.add(v.s.chapter);
    if(v.curtain || !v.s){await page.clock.fastForward(1600);continue;}
    if(v.s.done)throw Error('Unexpected ending '+JSON.stringify(v.s.choices));
    if(v.speech){await click(page,'#story-panel .quiet');continue;}
    if(v.choice){
      const choices=page.locator('#choice-panel .button-row button');
      const first=await choices.first().innerText();
      await choices.nth(/礁|reef/i.test(first)?(route==='sea'?0:1):(ending==='home'?0:1)).click({force:true});
      continue;
    }
    if(v.walk&&!v.trial){
      if(await page.locator('.palace-field').count()){
        // A moving sentry can start a fight between two browser events.
        if(await page.locator('.palace-map-toggle').isVisible())await followPalace(page,slot);
        else await page.clock.runFor(64);
        continue;
      }
      const target=page.locator('.chronicle-stage-interact');
      await page.clock.runFor(64);
      if(!history.walked){
        // Walk the General to the first villager with the real movement and interaction keys.
        await page.keyboard.down('d');await page.keyboard.down('w');await page.clock.runFor(960);
        await page.keyboard.up('w');await page.clock.runFor(910);await page.keyboard.up('d');
        await expect(target).toHaveText(/^F/);
        // The aunt should actually cross the yard during her entrance cue.
        // Observe the canvas' sprite placement without modifying game state.
        const movement=await page.evaluateHandle(()=>{
          const ctx=document.querySelector('.chronicle-stage-canvas').getContext('2d');
          const draw=ctx.drawImage.bind(ctx), positions=new Set();
          ctx.drawImage=function(image,...args){
            if(image.src?.endsWith('/actor-aunt.webp') && args.length===8){
              positions.add(Math.round(ctx.getTransform().e));
            }
            return draw(image,...args);
          };
          return ()=>{ctx.drawImage=draw;return [...positions];};
        });
        await page.keyboard.press('f');
        await expect(page.locator('#story-panel')).toBeVisible();
        await page.clock.runFor(750);
        const xs=await movement.evaluate(read=>read());
        await movement.dispose();
        expect(Math.max(...xs)-Math.min(...xs)).toBeGreaterThan(4);
        history.walked=true;
      }else {
        await target.click({force:true});await page.clock.runFor(2800);
      }
      continue;
    }
    if(v.trial){
      const trial=page.locator('.chron-trial'), key=v.s.pending?.data?.key;
      history.trials.add(key);
      if(await trial.getAttribute('data-striking')==='true'){await page.clock.runFor(1200);continue;}
      if(await trial.locator('.trial-result').count()){
        await expect(trial.locator('.trial-result')).toHaveAttribute('data-outcome','correct');
        await click(page,'.chron-trial .primary');
      }else {
        if(!history.notebook){
          const before=await trial.locator('.question').innerText();
          await click(page,'.trial-notes');
          await expect(page.locator('#reader details[open] cite')).toBeVisible();
          await click(page,'#reader .reader-head button');
          await expect(trial.locator('.question')).toHaveText(before);
          history.notebook=true;
        }
        await solve(page,'.chron-trial .question','.trial-option',bank);
      }
      continue;
    }
    if(v.mine){
      if(v.mine==='wasted')throw Error('Unexpected mine loss');
      if(v.mine==='question'){await solve(page,'.mine-prompt','.mine-choice',bank);history.forks++;}
      else if(v.mine==='hazard'){
        const ref=await page.locator('.mine-claim > span').innerText();
        const checkpoint=v.s.pending.data;
        const card=[...bank.values()].find(q=>q.id===checkpoint.deck[checkpoint.index===1?5:6]);
        expect(card?.options).toContain(ref);
        const judgment=card.options[card.answer]===ref;
        await click(page,'.mine-choice[data-choice="'+(judgment?0:1)+'"]');
        const {s}=await inspect(page);
        expect(s.answers[card.id]).toMatchObject({affirmed:judgment,correct:true,choice:card.options.indexOf(ref)});
      }else if(v.mine==='qte'){
        const side=await page.locator('.mine-run').getAttribute('data-direction');
        await page.keyboard.press(side==='left'?'ArrowLeft':'ArrowRight');
        history.detours.push(side);
      }else await page.clock.runFor(2000);
      continue;
    }
    if(v.dragon) {
      const arena=page.locator('.dr-arena');
      if(v.dragon==='windup')await page.clock.fastForward(1800);
      else if(v.dragon==='question'){
        if(history.strikes===0 && history.lang==='zh'){
          const potion=arena.locator('[data-item=power]');
          await expect(potion).toBeEnabled();await potion.click();
        }
        history.moves.add(await arena.getAttribute('data-attack'));
        await solve(page,'.dr-challenge[data-slot=current] .dr-prompt','.dr-challenge[data-slot=current] .dr-option',bank);
        history.strikes++;
      }else if(v.dragon==='result'){
        await page.clock.runFor(1900);
      }else if(v.dragon==='won'){
        await expect(arena).toHaveAttribute('data-king-hp','0');
        await click(page,'[data-dr-action=win]');
      }else throw Error('Dragon duel ended in '+v.dragon);
      continue;
    }
    await page.clock.runFor(100);
  }
  throw Error('Adventure stalled: '+JSON.stringify(await inspect(page)));
}
for(const [lang,route] of [['zh','sea'],['en','land']]){
  test('Lantern Road from the title via the '+route+' route',async({page})=>{
    test.setTimeout(360000);
    await page.setViewportSize({width:840,height:560});
    await page.emulateMedia({reducedMotion:'reduce'});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('response',r=>{
      if(r.status()>=400 && new URL(r.url()).pathname.includes('/rpg/chronicle/'))errors.push(r.status()+' '+r.url());
    });
    await page.addInitScript(()=>localStorage.setItem('edugame.lantern.chronicle.music','false'));
    await page.clock.install();
    await page.goto('/rpg/chronicle.html?lang='+lang);
    await click(page,'#cover-actions .primary');
    const history={lang,chapters:new Set(),trials:new Set(),moves:new Set(),walked:false,notebook:false,forks:0,detours:[],strikes:0};
    const alternate=route==='land';
    const run={lang,route,ending:'home',history,stop:s=>alternate?s.chapter===3:s.done};
    let state=await playTo(page,run);
    expect(state.choices.route).toBe(route);expect(history.walked && history.notebook).toBe(true);
    expect(history.trials.has(alternate?'ridge':'reef')).toBe(true);
    expect(history.trials.has(alternate?'reef':'ridge')).toBe(false);
    if(alternate){expect(state.waveRewards).toEqual(['ridge:0','ridge:1','ridge:2']);expect(errors).toEqual([]);return;}
    expect(state.waveRewards.length).toBe(12);
    expect(new Set(state.waveRewards).size).toBe(12);
    expect([...history.chapters]).toEqual([1,2,3,4,5,6,7,8]);
    expect(history.trials).toEqual(new Set(['sword','reef','mine','bracelet','grove','archive','snow','riddle','patrol']));
    expect(history.forks).toBe(5);expect([...history.detours].sort()).toEqual(['left','right']);expect(history.strikes).toBe(lang==='zh'?19:20);
    expect(history.moves).toEqual(new Set(['fire','dive','shade']));
    expect(state.choices.ending).toBe('home');
    await expect(page.locator('.hf-painting h2')).toHaveText('兄妹归乡');
    await closeHistoryBook(page);
    await page.getByRole('button',{name:'查看另一结局'}).click();
    state=await playTo(page,{...run,ending:'stay'});
    expect(state.choices.ending).toBe('stay');
    await expect(page.locator('.hf-painting h2')).toHaveText('赤翎留在苍龙境');
    await closeHistoryBook(page);
    await page.reload();
    await click(page,'#cover-actions .primary');
    await expect(page.locator('.hf-actions')).toBeVisible();
    await expect(page.locator('.hf-painting h2')).toHaveText('赤翎留在苍龙境');
    expect(errors).toEqual([]);
  });
}
