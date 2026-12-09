import test from 'node:test';
import assert from 'node:assert/strict';
import {newFight,nextTurn,resolveAnswer,restored,openOverlap,upgradeFight,syncFightClock,kingWounds,KING_HP,tick,useItem,WINDUP_MS} from '../public/rpg/chronicle/dragon-rules.js';

const full = {power:3, ward:3, heal:3};
test('only missed questions return until the whole short study deck is mastered',()=>{
  const s=newFight(3,full,0),missed=s.q;
  for(let turn=0;turn<3;turn++){
    const time=turn*7000+WINDUP_MS;
    tick(s,time);resolveAnswer(s,turn!==0,0,time);tick(s,time+5000);
    assert.ok(nextTurn(s,3,time+5100));
  }
  assert.equal(s.q,missed);
  assert.equal(s.hits,2);
});
function fresh(attack) {
  const state=newFight(6,full,0);
  tick(state,WINDUP_MS);state.attack=attack;return state;
}
test('a shuffle bag gives each move and question a turn and spans reloads',()=>{
  const s=newFight(6,full,0),seen=[],moves=[];
  for(let i=0;i<6;i++){
    seen.push(s.q);moves.push(s.attack);tick(s,i*4000+1600);assert.ok(resolveAnswer(s,true,0,i*4000+1600));
    assert.ok(restored(JSON.parse(JSON.stringify(s)),6));assert.ok(nextTurn(s,6,(i+1)*4000));
  }
  assert.equal(new Set(seen).size,6);assert.equal(new Set(moves.slice(0,3)).size,3);
  assert.equal(new Set(moves.slice(3)).size,3);assert.notEqual(moves[2],moves[3]);
});
test('a failed fire dodge burns once each second for five seconds through a refresh',()=>{
  let s=fresh('fire');resolveAnswer(s,false,1,2000);
  tick(s,2999);assert.equal(s.hp,100);tick(s,3000);assert.equal(s.hp,95);
  s=JSON.parse(JSON.stringify(s));tick(s,6000);assert.equal(s.burn,1);assert.equal(s.hp,80);
  assert.ok(nextTurn(s,6,6999));tick(s,7000);assert.equal(s.burn,0);assert.equal(s.hp,75);
  assert.equal(s.phase,'windup');
});
test('a power draught affects only the next successful counter',()=>{
  const s=fresh('dive');s.hp=60;assert.ok(useItem(s,'power'));assert.equal(useItem(s,'power'),false);
  resolveAnswer(s,false,0,1600);assert.equal(s.hp,26);assert.equal(s.power,true);
  nextTurn(s,6,2700);tick(s,4300);resolveAnswer(s,true,1,4300);
  assert.equal(s.outcome.strike,10);assert.equal(s.hits,1);assert.equal(s.kingHp,90);assert.equal(s.hp,26);
  assert.equal(s.power,false);assert.equal(s.items.power,2);
  nextTurn(s,6,5400);tick(s,7000);s.attack='shade';resolveAnswer(s,false,2,7000);
  assert.equal(s.hp,14);
  nextTurn(s,6,8100);tick(s,9700);resolveAnswer(s,true,0,9700);assert.equal(s.outcome.strike,5);
});
test('a ward halves one dive or phantom hit, and survives an intervening dodge',()=>{
  for(const [attack,damage] of [['dive',17],['shade',6]]){
    const s=fresh(attack);assert.ok(useItem(s,'ward'));assert.equal(useItem(s,'ward'),false);
    resolveAnswer(s,true,0,2000);assert.equal(s.ward,true);
    nextTurn(s,6,3000);tick(s,4600);s.attack=attack;resolveAnswer(s,false,1,4600);
    assert.equal(s.outcome.damage,damage);assert.equal(s.hp,100-damage);assert.equal(s.ward,false);
    nextTurn(s,6,5600);tick(s,7200);s.attack=attack;resolveAnswer(s,false,1,7200);
    assert.equal(s.outcome.damage,damage*2);
  }
});
test('a ward lit before a fire hit halves every tick without shortening the burn',()=>{
  const s=fresh('fire');useItem(s,'ward');resolveAnswer(s,false,3,2000);
  assert.equal(s.ward,false);assert.equal(s.burn,5);assert.equal(s.outcome.damage,12.5);
  tick(s,3000);assert.equal(s.hp,97.5);
  assert.equal(useItem(s,'ward'),false);assert.equal(s.items.ward,2);
  tick(s,6999);assert.equal(s.burn,1);assert.ok(nextTurn(s,6,6999));
  tick(s,7000);assert.equal(s.hp,87.5);assert.equal(s.burn,0);
  assert.ok(useItem(s,'ward'));assert.equal(s.phase,'windup');
});
test('a ward used mid-burn only halves future ticks, including after a reload',()=>{
  let s=fresh('fire');resolveAnswer(s,false,3,2000);tick(s,4000);
  assert.equal(s.hp,90);assert.ok(useItem(s,'ward'));assert.equal(s.burn,3);
  assert.equal(s.outcome.damage,17.5);assert.equal(s.readyAt,3000);
  s=JSON.parse(JSON.stringify(s));assert.ok(restored(s,6));assert.equal(useItem(s,'ward'),false);
  tick(s,6000);assert.equal(s.hp,85);assert.equal(s.burn,1);tick(s,7000);assert.equal(s.hp,82.5);
  assert.equal(s.items.ward,2);
});
test('a healing tonic restores fifteen vitality up to the maximum and is saved on use',()=>{
  const s=fresh('shade');assert.equal(useItem(s,'heal'),false);s.hp=78.5;
  assert.ok(useItem(s,'heal'));assert.equal(s.hp,93.5);assert.equal(s.items.heal,2);
  assert.ok(useItem(s,'heal'));assert.equal(s.hp,100);assert.equal(useItem(s,'heal'),false);assert.equal(s.items.heal,1);
});
test('dive is a heavy hit, phantom cuts lightly, and defeat survives refresh',()=>{
  const dive=fresh('dive');resolveAnswer(dive,false,3);assert.equal(dive.hp,66);
  const shade=fresh('shade');resolveAnswer(shade,false,3);assert.equal(shade.hp,88);
  const loss=fresh('dive');loss.hp=9;resolveAnswer(loss,false,2);assert.equal(loss.phase,'lost');
  assert.ok(restored(JSON.parse(JSON.stringify(loss)),6));assert.equal(useItem(loss,'heal'),false);
});
test('the fixed health pool reaches zero in twenty ordinary counters or ten empowered counters',()=>{
  for(const enhanced of [false,true]){
    const s=newFight(1,{...full,power:20},0);const count=enhanced?10:20;
    for(let i=0;i<count;i++){
      const n=i*4000+WINDUP_MS;tick(s,n);if(enhanced)useItem(s,'power');
      assert.ok(resolveAnswer(s,true,1,n));assert.equal(resolveAnswer(s,true,1,n),false);
      assert.equal(s.kingHp,Math.max(0,KING_HP-(i+1)*(enhanced?10:5)));
      if(i<count-1)assert.ok(nextTurn(s,1,(i+1)*4000));
    }
    assert.equal(s.phase,'won');assert.equal(s.hits,count);assert.equal(nextTurn(s,1,100000),false);
  }
});
test('a real second question opens with three seconds left, settles first, and cannot be credited twice',()=>{
  let s=newFight(5,full,0);tick(s,WINDUP_MS);
  assert.equal(openOverlap(s,5,s.deadline-3001),false);
  assert.ok(openOverlap(s,5,s.deadline-3000));assert.ok(s.incoming.deadline>s.deadline);
  assert.notEqual(s.q,s.incoming.q);assert.notEqual(s.round,s.incoming.round);
  const second=s.incoming.round,first=s.round,t=s.deadline-2700;
  assert.ok(resolveAnswer(s,true,0,t,second));assert.equal(s.kingHp,95);assert.equal(s.phase,'question');
  s=JSON.parse(JSON.stringify(s));assert.ok(restored(s,5));
  syncFightClock(s,5000);assert.equal(resolveAnswer(s,true,0,t+5000,second),false);
  assert.ok(resolveAnswer(s,true,0,t+5100,first));assert.equal(s.kingHp,90);
  assert.ok(nextTurn(s,5,t+6800));assert.equal(s.round,second);assert.equal(s.kingHp,90);
  assert.ok(nextTurn(s,5,t+7000));assert.equal(s.round,3);
});
test('an incoming grade can finish after promotion, recurring fire ticks do not stop the next question',()=>{
  let s=newFight(5,full,0);s.attack='fire';tick(s,WINDUP_MS);
  const at=s.deadline-3000;assert.ok(openOverlap(s,5,at));
  const id=s.incoming.round;s.incoming.pending={nonce:'request-b',choice:0,at};
  resolveAnswer(s,false,2,at+200);assert.equal(s.burn,5);
  tick(s,at+1900);assert.equal(s.hp,95);
  assert.ok(nextTurn(s,5,at+1900));assert.equal(s.phase,'question');assert.equal(s.pending.nonce,'request-b');
  s=JSON.parse(JSON.stringify(s));tick(s,at+3300);assert.equal(s.hp,85);assert.ok(resolveAnswer(s,true,0,at+3400,id));
  assert.equal(s.burn,2);tick(s,at+5200);assert.equal(s.hp,75);assert.equal(s.hits,1);
});
test('two fire attacks retain separate tick schedules and a charm only modifies damage yet to land',()=>{
  const s=newFight(5,full,0);s.attack='fire';tick(s,WINDUP_MS);
  const at=s.deadline-3000;openOverlap(s,5,at);s.incoming.attack='fire';
  resolveAnswer(s,false,1,at);resolveAnswer(s,false,1,at+500,s.incoming.round);
  tick(s,at+1000);assert.equal(s.hp,95);useItem(s,'ward');tick(s,at+5500);
  assert.equal(s.hp,72.5);assert.equal(s.burn,0);assert.equal(s.burns.length,0);
});
test('a legacy burn and limping dragon retain their actual health and remaining duration',()=>{
  const s=fresh('fire');resolveAnswer(s,false,0,2000);s.v=1;
  delete s.burns;delete s.incoming;delete s.sequence;s.kingHp=3;
  upgradeFight(s);assert.ok(nextTurn(s,6,4000));tick(s,5600);resolveAnswer(s,true,0,5601);
  assert.equal(s.kingHp,0);assert.equal(s.phase,'won');assert.equal(s.burn,0);
});

test('the last unmastered card still gets a different overlapping card across the deck boundary',()=>{
  const s=newFight(2,full,0);tick(s,WINDUP_MS);resolveAnswer(s,true,0,2000);
  nextTurn(s,2,4000);tick(s,5600);assert.ok(openOverlap(s,2,s.deadline-3000));
  assert.notEqual(s.incoming.q,s.q);assert.ok(s.incoming.studyCycle>s.studyCycle);
  const second=s.incoming.q;resolveAnswer(s,true,0,s.deadline-1500,s.incoming.round);
  resolveAnswer(s,true,0,s.deadline-1000);nextTurn(s,2,s.deadline+1200);nextTurn(s,2,s.deadline+3200);
  assert.ok(s.mastered.includes(second));assert.notEqual(s.q,second);
});

test('cumulative injuries track remaining king HP across empowered counters and a restored fight',()=>{
  for (const [hp,wounds] of [[100,0],[81,0],[80,1],[61,1],[60,2],[41,2],[40,3],[21,3],[20,4],[0,4]]) {
    assert.equal(kingWounds(hp),wounds);
  }
  const s=fresh('dive');
  s.kingHp=65;useItem(s,'power');resolveAnswer(s,true,0,2200);
  assert.equal(s.kingHp,55);
  assert.equal(kingWounds(upgradeFight(JSON.parse(JSON.stringify(s))).kingHp),2);
  assert.equal(kingWounds(newFight(2,full,3500).kingHp),0);
});
