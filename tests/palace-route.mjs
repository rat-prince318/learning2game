import {route, CHECKS, COLS, EXIT} from '../public/rpg/chronicle/palace-layout.js';

// Use the same old map a player looks at. Walk to a visible waypoint by
// clicking the field; let the player camera, step physics and watchers run.
export async function followPalace(page,slot){
  await page.keyboard.press('m');
  if(await page.locator('.palace-plan[open]').isVisible())await page.keyboard.press('Escape');
  await page.clock.runFor(32);
  const s=await page.evaluate(key=>JSON.parse(localStorage.getItem(key)||'null')?.patrolMap,slot);
  if(!s)throw Error('No palace position in this save');
  const check=CHECKS[s.phase],destination=check?[check[0]+.48,check[1]+.5]:EXIT;
  const steps=route(s.pos,destination,check?check[0]:COLS-2);
  if(!steps.length)throw Error('No path on the archive map: '+JSON.stringify(s));
  const b=await page.locator('.palace-field').boundingBox();
  const zoom=Math.min(2.5,Math.max(.88,Math.min(b.width/540,b.height/385),b.height/(19*42)));
  const ox=Math.min(Math.max(0,s.pos[0]*42-b.width/(2*zoom)),Math.max(0,49*42-b.width/zoom));
  const oy=Math.min(Math.max(0,s.pos[1]*42-b.height/(2*zoom)),Math.max(0,19*42-b.height/zoom));
  const inside=steps.slice(0,5).map(([x,y])=>[(x*42-ox)*zoom,(y*42-oy)*zoom]).filter(([x,y])=>x>8&&x<b.width-8&&y>110&&y<b.height-65);
  if(inside.length){
    const [x,y]=inside.at(-1);await page.locator('.palace-field').click({position:{x,y},force:true});
  }else{
    const [x,y]=steps[0],dx=x-s.pos[0],dy=y-s.pos[1],k=Math.abs(dx)>Math.abs(dy)?(dx>0?'d':'a'):(dy>0?'s':'w');
    await page.keyboard.down(k);await page.clock.runFor(220);await page.keyboard.up(k);
  }
  await page.clock.runFor(1700);
}
