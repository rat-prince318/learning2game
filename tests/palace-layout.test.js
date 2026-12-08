import test from 'node:test';
import assert from 'node:assert/strict';
import {ENTRY,EXIT,CHECKS,TRAPS,ROUNDS,open,fits,route,sees,visible} from '../public/rpg/chronicle/palace-layout.js';
import {patrolSquads} from '../public/rpg/chronicle/stage-patrol.js';
test('three forced checkpoints join distinct walkable courts and all patrol paths fit the actual walls',()=>{
  let start=ENTRY;
  for(let i=0;i<3;i++){
    const [x,y]=CHECKS[i],end=[x+.45,y+.5];
    assert.ok(route(start,end,x).length);
    assert.deepEqual(route(start,EXIT,x),[]);
    start=end;
    for(const points of ROUNDS[i])for(let k=0;k<points.length;k++){
      assert.ok(fits(...points[k]));assert.ok(route(points[k],points[(k+1)%points.length],x).length);
    }
  }
  assert.ok(route(start,EXIT).length);assert.equal(new Set(patrolSquads.flatMap(s=>s.actors.map(a=>a.asset))).size,6);
  for(const [,x,y] of TRAPS)assert.ok(open(x+.5,y+.5));
});
test('cover breaks line of sight, while a nearby exposed player is detected only inside the facing cone',()=>{
  const guard={p:[4.5,9.8],angle:-Math.PI/2,range:5};
  assert.equal(visible([4.5,10.5],[4.5,8.5]),false);
  const openGuard={p:[10.5,10.5],angle:Math.PI/2,range:4};
  assert.equal(sees(openGuard,[10.5,12.5]),true);assert.equal(sees(openGuard,[10.5,8.5]),false);
  assert.equal(sees(guard,[4.5,8.4]),false);
});
