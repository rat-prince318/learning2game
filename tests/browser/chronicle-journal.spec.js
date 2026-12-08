import {expect,test} from '@playwright/test';

test('the built-in journal stays empty and works in a narrow English menu',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  const requests=[];
  page.on('request',r=>{if(/\/story-activity|\/jobs\/|\/materials$/.test(r.url()))requests.push(r.url());});
  await page.goto('/rpg/chronicle.html?lang=en');
  const opener=page.getByRole('button',{name:/Tool journal/});
  await opener.click();
  const desk=page.getByRole('dialog',{name:'Tool journal'});
  await expect(desk).toBeVisible();
  await expect(desk.locator('#desk-empty-copy')).toContainText('built-in course');
  await expect(desk.locator('.activity-node')).toHaveCount(0);
  await expect(desk.getByRole('button',{name:'Close',exact:true})).toBeFocused();
  await desk.getByRole('button',{name:'Build notes and questions'}).click();
  await expect(desk.locator('#desk-progress')).toHaveText('Choose course files first.');
  expect(await desk.evaluate(e=>e.scrollWidth<=e.clientWidth)).toBeTruthy();
  await page.keyboard.press('Escape');
  await expect(desk).toBeHidden();
  await expect(opener).toBeFocused();
  expect(requests).toEqual([]);
});

test('reopening a course journal reads only its session and recovers from a failed request',async({page})=>{
  let attempts=0;
  await page.route('**/rpg/expeditions/existing-course/story-activity',async r=>{
    if(++attempts===1){await r.fulfill({status:503,body:''});return;}
    await r.fulfill({json:{jobs:[
      {job_id:'recorded-job',status:'completed',mode:'live',activity_events:[
        {seq:1,span_id:'read-one',kind:'tool',tool:'read_course_material',stage:'material',mode:'live',origin:'host',state:'succeeded',duration_ms:315,summary:{pages:3}}
      ]}
    ]}});
  });
  await page.goto('/rpg/chronicle.html?session=existing-course&lang=zh');
  await page.locator('#chronicle-workbench').click();
  await expect(page.locator('#desk-load-again')).toBeVisible();
  await expect(page.locator('#chronicle-activity .activity-node')).toHaveCount(0);
  await page.locator('#desk-load-again').click();
  const rows=page.locator('#chronicle-activity .activity-node');
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText('读取学习资料');
  await expect(rows.first().locator('.activity-result')).toContainText('页或节 3');
  await rows.first().locator('.activity-node-details>summary').click();
  await expect(rows.first().locator('code')).toHaveText('read_course_material');
  await page.keyboard.press('Escape');
  await page.locator('#chronicle-workbench').click();
  expect(attempts).toBe(2);
  await expect(rows).toHaveCount(1);
});

test('a finished build survives refresh before use and follows its tab, language and session',async({page,context})=>{
  const payloads={
    '/materials':{material_id:'source-api',job_id:'read-job'},
    '/jobs/read-job':{job_id:'read-job',status:'completed',result:{}},
    '/rpg/expedition-outline':{volumes:[{plan_request:{}}],concept_count:4},
    '/rpg/plans':{job_id:'plan-job'},
    '/jobs/plan-job':{job_id:'plan-job',status:'awaiting_confirmation',result:{plan_id:'accepted-plan'}},
    '/rpg/games':{job_id:'write-job'},
    '/jobs/write-job':{job_id:'write-job',status:'completed',result:{game_id:'ready-game'}},
    '/rpg/expeditions':{session_id:'prepared-session'},
  };
  await page.route(url=>Object.hasOwn(payloads,url.pathname),r=>r.fulfill({json:payloads[new URL(r.request().url()).pathname]}));
  const lookedUp=[];
  await page.route('**/rpg/expeditions/*/story-activity',r=>{
    lookedUp.push(new URL(r.request().url()).pathname.split('/')[3]);
    return r.fulfill({json:{jobs:[]}});
  });
  await page.goto('/rpg/chronicle.html?lang=zh');
  await page.locator('#chronicle-upload').click();
  await page.locator('#chronicle-files').setInputFiles({name:'历史讲义.txt',mimeType:'text/plain',buffer:Buffer.from('历史讲义')});
  await page.locator('#chronicle-generate').click();
  await expect(page.locator('#chronicle-use-course')).toHaveAttribute('href',/session=prepared-session/);
  await page.reload();
  await page.locator('#chronicle-workbench').click();
  await expect(page.locator('#desk-course-name')).toHaveText('上次编制的课程');
  await expect(page.locator('#chronicle-use-course')).toHaveAttribute('href',/session=prepared-session/);
  await expect.poll(()=>lookedUp.length).toBe(2);
  const saved=await page.evaluate(()=>sessionStorage.getItem('l2g.chronicle.last-course.zh'));
  expect(JSON.parse(saved)).toEqual({id:'prepared-session',from:null});
  await page.goto('/rpg/chronicle.html?lang=zh&session=another-session&menu=1');
  await page.locator('#chronicle-workbench').click();
  await expect.poll(()=>lookedUp.at(-1)).toBe('another-session');
  await expect(page.locator('#chronicle-use-course')).toBeHidden();
  await page.goto('/rpg/chronicle.html?lang=en');
  await page.locator('#chronicle-workbench').click();
  await expect(page.locator('#desk-empty-copy')).toContainText('built-in course');
  await expect(page.locator('#chronicle-use-course')).toBeHidden();
  const otherTab=await context.newPage();
  await otherTab.goto('/rpg/chronicle.html?lang=zh');
  await otherTab.locator('#chronicle-workbench').click();
  await expect(otherTab.locator('#desk-empty-copy')).toContainText('内置课程');
  await expect(otherTab.locator('#chronicle-use-course')).toBeHidden();
  await otherTab.close();
});
