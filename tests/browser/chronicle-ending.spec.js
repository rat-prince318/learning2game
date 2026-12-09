import {test,expect} from '@playwright/test';

test('the short path to the decision still lets Chiling speak',async({page})=>{
  await page.goto('/rpg/chronicle.html?lang=zh&preview=ending');
  const speech=page.locator('#story-panel .speech p');
  await page.getByRole('button',{name:'听赤翎的打算'}).click();
  await expect(speech).toHaveText('哥，我想留下。');
  await page.getByRole('button',{name:'听她的理由'}).click();
  await expect(speech).toContainText('两边通商');
  await expect(page.locator('#choice-panel')).toBeHidden();
  await page.getByRole('button',{name:'跳过本段'}).click();
  await expect(page.locator('#choice-panel')).toBeVisible();
});

for (const lang of ['zh','en']) {
  for(const ending of ['home','stay']){
    test('Chiling speaks for herself before the '+lang+' '+ending+' ending',async({page})=>{
      const en=lang==='en';
      await page.goto('/rpg/chronicle.html?lang='+lang+'&preview=ending');
      const text=page.locator('#story-panel .speech p'),choice=page.locator('#choice-panel');
      await expect(text).toBeVisible();
      const spoken=[];
      for(let step=0;step<30 && !(await choice.isVisible());step++){
        spoken.push(await text.innerText());
        await page.locator('#story-panel .primary').click();
      }
      const script=spoken.join('\n');
      expect(script).toContain(en?'I want to stay':'我想留在苍龙境');
      expect(script).toContain(en?'friends here':'这里有朋友');
      expect(script).toContain(en?'trade and visit':'两边通商');
      expect(spoken.at(-1)).toBe(en?'I have.':'想好了。');
      await expect(choice.locator('h2')).toHaveText(en?'How do you answer Chiling?':'你怎么回答赤翎？');
      const branch=ending==='home'
        ? (en?['Ask her to come to the capital first','would you come to the capital','tell the king what I saw']:['请她先陪我回京','愿意先陪我回一趟京城吗','我自己去讲'])
        : (en?['Support her decision to stay','regret it','whole army']:['支持她留下','受了委屈','你就带兵来接我']);
      await choice.getByRole('button',{name:branch[0]}).click();
      await expect(text).toContainText(branch[1]);
      await page.locator('#story-panel .primary').click();
      await expect(text).toContainText(branch[2]);
    });
  }
}
