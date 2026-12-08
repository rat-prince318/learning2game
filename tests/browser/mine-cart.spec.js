import {test,expect} from '@playwright/test';

async function mount(page, options={}) {
  await page.route('**/__mine_test__',route=>route.fulfill({contentType:'text/html',body:'<meta name="viewport" content="width=device-width,initial-scale=1"><style>*{box-sizing:border-box}html,body,#mine{height:100%;width:100%;margin:0}</style><main id="mine"></main>'}));
  await page.goto('/__mine_test__');
  await page.evaluate(async({resume,remote})=>{
    const {mountMinecart}=await import('/rpg/chronicle/minecart.js');
    const tasks=new Map();let time=1000,id=0;
    window.requestAnimationFrame=fn=>{tasks.set(++id,fn);return id;};
    window.cancelAnimationFrame=i=>tasks.delete(i);
    window.advance=ms=>{
      const end=time+ms;
      while(time<end){time=Math.min(end,time+100);const work=[...tasks.values()];tasks.clear();for(const fn of work)fn(time);}
    };
    const questions=Array.from({length:5},(_,i)=>({id:'q'+i,prompt:'第 '+(i+1)+' 题：下列哪一个表达式等于 $2^2$？',options:['$2+2$','3','5','6'],answer:0,explanation:'两个二相加得四。'}));
    window.gradeCount=0;window.wins=0;window.exits=0;
    const grade=remote ? async(q,i)=>{window.gradeCount++;await new Promise((res,rej)=>{window.reply=res;window.interrupt=()=>rej(Error('offline'));});return {correct:i===0,explanation:q.explanation};}:undefined;
    window.disposeMine=mountMinecart(document.querySelector('#mine'),{lang:'zh',questions,resume,grade,onWin(){window.wins++;},onExit(){window.exits++;},onSave(s){window.latest=s;}});
  },options);
}
const resumeAtFork={version:1,index:0,deck:['q0','q1','q2','q3','q4'],phase:'question',remaining:15};
const phase=page=>page.locator('.mine-run').getAttribute('data-phase');
async function advance(page,n){await page.evaluate(n=>window.advance(n),n);}

test('five switches, boarding, cliff, same question after revive, lake landing, exit once',async({page})=>{
  const errors=[];page.on('pageerror',err=>errors.push(err.message));
  await mount(page);
  expect(await phase(page)).toBe('boarding');
  await advance(page,12000);
  expect(await phase(page)).toBe('question');
  const first=await page.locator('.mine-prompt').textContent();
  await expect(page.locator('.mine-prompt .katex')).toBeVisible();
  await page.locator('[data-choice="1"]').click();
  expect(await phase(page)).toBe('fall');
  await advance(page,2500);
  await expect(page.getByRole('heading',{name:'WASTED'})).toBeVisible();
  await page.getByRole('button',{name:'复活，回到岔道',exact:true}).click();
  await expect(page.locator('.mine-prompt')).toHaveText(first);
  const seen=[];
  for(let i=0;i<5;i++){
    expect(await phase(page)).toBe('question');seen.push(await page.locator('.mine-prompt').textContent());
    await page.locator('[data-choice="0"]').click();
    expect(await phase(page)).toBe('boost');
    await advance(page,i===4?2200:10000);
  }
  expect(new Set(seen).size).toBe(5);
  expect(await phase(page)).toBe('launch');
  expect(await page.evaluate(()=>window.wins)).toBe(0);
  await advance(page,6000);
  expect(await page.evaluate(()=>window.wins)).toBe(1);
  await page.evaluate(()=>window.disposeMine());
  await expect(page.locator('.mine-run')).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('15 seconds, a paused clock, original selection during network retry and a checkpoint',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.emulateMedia({reducedMotion:'reduce'});
  await mount(page,{remote:true,resume:resumeAtFork});
  await expect(page.getByRole('button',{name:'镜头 平稳'})).toBeVisible();
  await advance(page,4500);
  await page.getByRole('button',{name:'暂停'}).click();
  const count=await page.locator('.mine-seconds').innerText();
  await advance(page,20000);
  expect(await page.locator('.mine-seconds').innerText()).toBe(count);
  await page.getByRole('button',{name:'继续行车'}).click();
  await page.locator('[data-choice="0"]').click();
  await advance(page,18000);
  expect(await phase(page)).toBe('question');
  await page.evaluate(()=>window.interrupt());
  await page.getByRole('button',{name:'重新校验'}).click();
  await page.evaluate(()=>window.reply());
  expect(await phase(page)).toBe('boost');
  expect(await page.evaluate(()=>window.gradeCount)).toBe(2);
  const checkpoint=await page.evaluate(()=>window.latest);
  expect(checkpoint.index).toBe(1);
  await mount(page,{remote:false,resume:{...checkpoint,phase:'question',remaining:15}});
  await advance(page,14900);
  expect(await phase(page)).toBe('question');
  await advance(page,300);
  expect(await phase(page)).toBe('fall');
  await advance(page,2500);
  await page.getByRole('button',{name:'复活，回到岔道',exact:true}).click();
  expect(await page.locator('.mine-qhead').innerText()).toContain('2 / 5');
});
