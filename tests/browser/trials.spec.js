import {test,expect} from '@playwright/test';

async function setup(page) {
  await page.route('**/__trials__',route=>route.fulfill({contentType:'text/html',body:
    '<meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/rpg/chronicle/book.css"><main id="trial-panel"></main>'}));
  await page.goto('/__trials__');
  await page.evaluate(async()=>{
    const {mountTrial} = await import('/rpg/chronicle/trials.js');
    const questions = Array.from({length:3},(_,i)=>({id:'q'+i,note:'n'+i,prompt:'Question '+i+': $2^2$?',options:['$4$','$2$'],answer:0,explanation:'Two squared is four.'}));
    window.mount = (key,count,progress,remote=false)=>{
      window.closeTrial?.();
      window.outcomes = []; window.notesOpened = []; window.cues = []; window.checks = [];
      window.closeTrial = mountTrial(document.querySelector('main'),{
        key,count,progress,questions,lang:'en',
        notes:questions.map(q=>({id:q.note})),
        grade:remote ? (q,i)=>new Promise((resolve,reject)=>{
          window.checks.push([q.id,i]); window.resolveCheck=()=>resolve({correct:i===0,explanation:q.explanation}); window.failCheck=reject;
        }) : undefined,
        onSave:s=>window.last=s,onWin:()=>window.outcomes.push('won'),onPauseWalk:i=>window.outcomes.push(i),
        onNotes:n=>window.notesOpened.push(n),onCue:c=>window.cues.push(c),
      });
    };
  });
}

test('all ten encounters keep the course order, mapped notes and single completion',async({page})=>{
  test.setTimeout(120000);
  await page.emulateMedia({reducedMotion:'reduce'});await setup(page);
  const registry={sword:3,reef:3,ridge:3,mine:2,bracelet:1,grove:2,archive:1,snow:2,riddle:1,patrol:3};
  for(const [key,count] of Object.entries(registry)){
    await page.evaluate(([k,n])=>window.mount(k,n),[key,count]);
    const combat=await page.locator('.sk-hud').count()>0;
    const each=combat?2:1;
    for(let shot=0;shot<count*each;shot++){
      const index=shot%3;
      await expect(page.locator('.question')).toContainText('Question '+index);
      await expect(page.locator('.question .katex')).toBeVisible();
      await page.getByRole('button',{name:'Open notebook'}).click();
      expect(await page.evaluate(()=>window.notesOpened.at(-1))).toBe('n'+index);
      await page.locator('.trial-option').first().click();
      await expect(page.getByRole('status')).toContainText('Two squared is four.');
      if(combat&&shot%each===0)expect(await page.locator('.foe meter').evaluate(m=>m.value)).toBeGreaterThan(0);
      await page.locator('button.primary').evaluate(b=>{b.click();b.click();});
      const outcomes=await page.evaluate(()=>window.outcomes);
      if(shot===count*each-1)expect(outcomes).toEqual(['won']);
      else if((key==='ridge'||key==='patrol')&&shot%each===each-1){
        expect(outcomes).toEqual([Math.floor(shot/each)+1]);
        await page.evaluate(([k,n])=>window.mount(k,n,window.last),[key,count]);
      }else expect(outcomes).toEqual([]);
    }
  }
});

test('sword retry, guard, charge, persisted HP and recovery on a small screen',async({page})=>{
  await page.setViewportSize({width:360,height:740});
  await page.emulateMedia({reducedMotion:'reduce'});await setup(page);
  await page.evaluate(()=>window.mount('sword',3));
  await page.locator('.trial-option').last().click();
  await page.getByRole('button',{name:'Retry question'}).click();
  await expect(page.locator('.question')).toContainText('Question 0');
  await page.evaluate(()=>window.mount('snow',2));
  await page.getByRole('button',{name:'Guard',exact:true}).click();
  for(const hp of [90,67,44,21,0]){
    await page.locator('.trial-option').last().click();
    await expect(page.getByRole('status')).toContainText('Hit taken');
    expect(await page.evaluate(()=>window.last.hp)).toBe(hp);
    await page.evaluate(()=>window.mount('snow',2,window.last));
    await expect(page.locator('.hero meter')).toHaveAttribute('value',String(hp));
    await page.locator('button.primary').click();
    await expect(page.locator('.question')).toContainText('Question 0');
  }
  await expect(page.locator('.hero meter')).toHaveAttribute('value','100');
  await page.getByRole('button',{name:'Guard',exact:true}).click();
  await page.locator('.trial-option').first().click();
  await page.getByRole('button',{name:'Next exchange'}).click();
  await page.getByRole('button',{name:'Sundering slash'}).click();
  await page.locator('.trial-option').first().click();
  await expect(page.getByRole('status')).toContainText('Two squared is four.');
  await expect(page.locator('.foe meter')).toHaveAttribute('value','0');
  expect(await page.evaluate(()=>window.last.charge)).toBe(0);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(360);
});

test('double submission, connection loss, checkpoint retry and stale callbacks',async({page})=>{
  await setup(page);
  await page.evaluate(()=>window.mount('archive',1,null,true));
  await page.locator('.trial-option').first().evaluate(b=>{b.click();b.click();});
  await expect(page.getByRole('status')).toHaveText('Checking your answer…');
  expect(await page.evaluate(()=>window.checks)).toEqual([['q0',0]]);
  await page.evaluate(()=>window.failCheck());
  await expect(page.getByRole('button',{name:'Retry answer check'})).toBeFocused();
  await page.evaluate(()=>window.mount('archive',1,window.last,true));
  await page.getByRole('button',{name:'Retry answer check'}).click();
  await page.evaluate(()=>{
    const resolve=window.resolveCheck;
    window.mount('archive',1,window.last,true);
    resolve();
  });
  await expect(page.getByRole('button',{name:'Retry answer check'})).toBeVisible();
  expect(await page.evaluate(()=>window.outcomes)).toEqual([]);
  await page.getByRole('button',{name:'Retry answer check'}).click();
  await page.evaluate(()=>window.resolveCheck());
  await page.getByRole('button',{name:'Take the map'}).click();
  expect(await page.evaluate(()=>window.outcomes)).toEqual(['won']);
});

test('a delayed course grade can be retried without losing HP or rewarding the same wave twice',async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'});await setup(page);
  await page.evaluate(()=>window.mount('reef',1,null,true));
  await page.locator('.trial-option').first().evaluate(b=>{b.click();b.click();});
  expect(await page.evaluate(()=>window.checks)).toEqual([['q0',0]]);
  await page.evaluate(()=>window.failCheck());
  await page.getByRole('button',{name:'Retry grading'}).click();
  await page.evaluate(()=>window.resolveCheck());
  await page.getByRole('button',{name:'Next exchange'}).click();
  await expect(page.locator('.hero meter')).toHaveAttribute('value','100');
  await expect(page.locator('.foe meter')).toHaveAttribute('value','13');
  await page.locator('.trial-option').first().click();
  await page.evaluate(()=>window.resolveCheck());
  await page.getByRole('button',{name:'Sheathe sword'}).evaluate(b=>{b.click();b.click();});
  expect(await page.evaluate(()=>window.outcomes)).toEqual(['won']);
});
