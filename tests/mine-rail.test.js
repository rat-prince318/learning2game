import test from 'node:test';
import assert from 'node:assert/strict';
import {frameAt,spine,withBypass,crossingAt,routeWith,forkAt,GAUGE,WHEEL_RADIUS,wheelPoints} from '../public/rpg/chronicle/rail-path.js';
import {makeVault,releaseCart} from '../public/rpg/chronicle/rail-physics.js';
const distance=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
test('four switch exits stay distinct after the junction, also on the next fork',()=>{
  const f=forkAt(1),prior=[{lane:2,count:4}];
  const paths=[0,1,2,3].map(lane=>routeWith(prior,1,lane,4));
  for(const path of paths){
    assert.deepEqual(spine(f-.2,path),spine(f-.2,prior));
    assert.deepEqual(spine(f,path),spine(f,prior));
    assert.deepEqual(path[0],prior[0]);
  }
  for(const s of [f+6,f+18,f+48,forkAt(2)-2]){
    const rails=paths.map(p=>spine(s,p));
    assert.ok(rails.every((p,i)=>!i||p[0]>rails[i-1][0]+(s>f+40?25:.95)));
  }
});
test('both bogies keep four contact points on the rails through grades and turns',()=>{
  for(let k=0;k<5;k++)for(let i=0;i<4;i++){
    const path=Array.from({length:k},()=>({lane:2,count:4})).concat({lane:i,count:4});
    for(let d=forkAt(k)-8;d<forkAt(k)+50;d+=.75){
      for(const [left,right] of wheelPoints(d,path)){
        assert.ok(Math.abs(distance(left.contact,right.contact)-GAUGE)<1e-8);
        assert.ok(Math.abs(distance(left.center,left.contact)-WHEEL_RADIUS)<1e-8);
        assert.ok(Math.abs(distance(right.center,right.contact)-WHEEL_RADIUS)<1e-8);
        assert.ok(Math.abs(left.f.reduce((n,v,j)=>n+v*left.right[j],0))<1e-8);
      }
    }
  }
});
test('the vault lands on the seat, the missed turn conserves launch motion under gravity, and the lake catches the rider',()=>{
  const vault=makeVault();const up=vault(.26),rest=vault(1.15);
  assert.ok(up[1]>1.35 && rest[1]<1.2 && rest[1]>.9);
  const params={origin:[0,12,0],forward:[0,0,-1],rotation:[0,0,0,1],velocity:13};
  const fall=releaseCart({...params,water:false});fall.sample(.40);
  assert.ok(fall.cart.position.z< -4.8);assert.ok(fall.hero.position.y>fall.cart.position.y);
  const delta=fall.cart.velocity.y;fall.sample(.8);
  assert.ok(fall.cart.velocity.y<delta-3.65);assert.ok(fall.cart.position.y<10);
  const lake=releaseCart({...params,water:true});
  const landing=lake.sample(4);assert.ok(landing.impact&&landing.heroImpact);
  assert.ok(Math.abs(lake.hero.position.y)<1.2);
});


test('each escape branch meets the switch at grade and stays distinct through the following junction',()=>{
  for(const index of [1,3]){
    const approach=Array.from({length:index},()=>({lane:1,count:4})),d=crossingAt(index);
    for(const side of [-1,1]){
      const escape=withBypass(approach,index,side);
      assert.deepEqual(spine(d,approach),spine(d,escape));
      assert.ok(distance(spine(d+.2,approach),spine(d+.2,escape))<.01);
      assert.ok((spine(d+35,escape)[0]-spine(d+35,approach)[0])*side>16);
      assert.ok(spine(d+35,escape)[1]-spine(d+35,approach)[1]>2.9);
      assert.equal(approach[index-1].bypass,undefined);
    }
  }
});
