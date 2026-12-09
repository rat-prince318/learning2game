import {expect,test} from '@playwright/test';

test('the final notebook includes unread notes, marked answers and a retryable, cached revision plan', async ({page}) => {
  let requests = 0;
  await page.route('**/rpg/chronicle/study-review', async route => {
    requests++;
    const data = route.request().postDataJSON();
    expect(data.answers).toEqual([{question:'q', choice:0, affirmed:false, ever_correct:true, ever_missed:true}]);
    expect(data.collected).toEqual(['one']);
    if(requests===1) return route.fulfill({status:503,json:{error:{message:'review_model_unavailable'}}});
    await route.fulfill({json:{model:'test-tutor',steps:[{note_id:'one',practice:'Label both dates.',self_check:'Compare inscriptions.'}]}});
  });
  await page.goto('/rpg/chronicle.html?lang=en');
  await page.evaluate(async () => {
    const {openStudySummary} = await import('/rpg/chronicle/study-summary.js');
    const course = {
      notes:[{id:'one',title:'Inscriptions',body:'Compare the dates.',source:'Page 4'},
        {id:'two',title:'Weights',body:'Read the units.',source:'Page 7'}],
      questions:[{id:'q',note:'one',prompt:'Which date?',options:['First','Second'],answer:1}],
    };
    const state = {seenNotes:['one'],answers:{q:{choice:0,affirmed:false,correct:true,missed:true,latestCorrect:true,explanation:'The first date was incorrect.'}}};
    window.showReview = () => openStudySummary(document.querySelector('#reader'),{course,state,lang:'en',save(){}});
    window.showReview();
  });
  const reader=page.locator('#reader');
  await reader.getByRole('button',{name:'Try again'}).click();
  await expect(reader.getByText('Label both dates.')).toBeVisible();
  await reader.getByRole('button',{name:'Inscriptions'}).click();
  await expect(reader.getByText('Page 4')).toBeVisible();
  await expect(reader.getByText('Uncollected')).toBeVisible();
  await reader.getByRole('button',{name:'Answers',exact:true}).click();
  await reader.locator('summary:visible').click();
  await expect(reader.getByText('Proposed answer: First')).toBeVisible();
  await expect(reader.getByText('My judgment: False')).toBeVisible();
  await reader.getByRole('button',{name:'Close',exact:true}).click();
  await page.evaluate(()=>window.showReview());
  await expect(reader.getByText('Label both dates.')).toBeVisible();
  expect(requests).toBe(2);
});
