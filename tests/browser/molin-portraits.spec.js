import {test,expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {parseStory} from '../../public/rpg/chronicle/script.js';
import {molinExpression} from '../../public/rpg/chronicle/molin-portraits.js';

const chapters=parseStory(readFileSync(new URL('../../public/rpg/chronicle/script.zh.md',import.meta.url),'utf8'));
const slot='edugame.lantern.chronicle.1.history';

test('Molin changes form and expression at the beats in the manuscript',()=>{
  const actual={};
  for(const chapter of chapters){
    for(const event of chapter.events.filter(e=>e.speaker==='墨麟')){
      const section=chapter.number+'/'+event.section;
      (actual[section]??=[]).push(molinExpression(chapter,event));
    }
  }
  expect(actual).toEqual({
    '7/墨麟':['startled',...Array(7).fill('uneasy'),...Array(12).fill('steady')],
    '8/宫道·龙警察盘问':['uneasy','uneasy'],
    '8/宫殿门前':['steady','steady','pleading'],
    '8/墨麟':['shielding','shielding','shielding','shielding','weeping','weeping'],
    '8/救治':['shaken','shaken'],
    '8/带妹妹回家':['farewell','farewell'],
    '8/允许妹妹留下':['joy','joy'],
  });
});

for(const lang of ['zh','en']){
  test('Molin’s portraits at the palace doors and in the throne room ('+lang+')',async({page},info)=>{
    const chapter=chapters[7];
    for(const [text,mood,frame] of [
      ['你进去跟龙王说清楚','steady','100% 0%'],
      ['（嘴唇动了动，眼眶有点红','pleading','0% 50%'],
      ['我是苍龙境太子','shielding','0% 100%'],
      ['父王，你到底','weeping','50% 100%'],
    ]){
      const at=chapter.events.findIndex(e=>e.speaker==='墨麟' && e.text.startsWith(text));
      await page.goto('/rpg/chronicle.html?lang='+lang);
      await page.evaluate(({slot,at})=>localStorage.setItem(slot,JSON.stringify({
        v:1,chapter:8,at,seed:790,choices:{},items:{power:1,ward:1,heal:1},encountered:[],seenNotes:[],answers:{},draw:0,
      })),{slot,at});
      await page.reload();
      await page.getByRole('button',{name:lang==='en'?'Continue journey':'继续旅程'}).click();
      const face=page.locator('#story-panel .portrait');
      await expect(face).toHaveAttribute('data-expression',mood);
      await expect(face).toHaveCSS('background-position',frame);
      await expect(page.locator('#story-panel .speaker')).toHaveText(lang==='en'?'Molin':'墨麟');
      await face.evaluate(async el=>{
        const url=getComputedStyle(el).backgroundImage.slice(5,-2),image=new Image();
        image.src=url;await image.decode();
        if(image.naturalWidth!==image.naturalHeight||image.naturalWidth<600)throw Error('Molin portrait plate failed to load');
      });
      if(mood==='steady'||mood==='weeping')await page.screenshot({path:info.outputPath('molin-'+mood+'-'+lang+'.jpg')});
    }
  });
}
