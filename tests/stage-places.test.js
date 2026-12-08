import test from 'node:test';
import assert from 'node:assert/strict';
import {insideFloor,nearestFloor,placeFor,walkRoute} from '../public/rpg/chronicle/stage-places.js';

const scenes=[
  [1,'村口·晒谷场','village'],[1,'沧澜王宫·大殿','palace'],[1,'王宫内库·镇国宝剑','vault'],
  [2,'白汐港驿站','harbor'],[2,'礁石滩·海战','reef'],[2,'山脊·陆路','ridge'],
  [3,'铁匠铺','smith'],[3,'矿道深处','mine'],[4,'田埂边','terrace'],[4,'林间遭遇战','forest'],
  [5,'复写馆内','archive'],[6,'半山腰·雪雾中','snow'],[6,'垭口下·避风石窝','snow'],
  [7,'城门·守卫龙','gate'],[7,'灯城街道','festival'],[7,'灯谜摊前','festival'],
  [7,'酒馆·月牙炉','tavern'],[7,'场景五：墨麟','tavern'],[8,'内殿·灰冠','dragonhall'],[8,'一剑之前','dragonhall'],
];
test('each scene has a reachable encounter on its own floor',()=>{
  for(const [number,title,id] of scenes){
    const map=placeFor(number,title);
    assert.equal(map.name,id,title);
    const start=nearestFloor(map.floor,...map.spawn);
    const end=nearestFloor(map.floor,...map.focus);
    const route=walkRoute(map.floor,start,end);
    assert.ok(route.length,title);assert.deepEqual(route.at(-1),end);
    let prev=start;
    for(const dest of route) {
      for(let i=0;i<=32;i++){
        const x=prev[0]+(dest[0]-prev[0])*i/32,y=prev[1]+(dest[1]-prev[1])*i/32;
        assert.ok(insideFloor(map.floor,x,y),title);
      }
      prev=dest;
    }
  }
});

test('a player at the edge can follow the switchback to the next encounter',()=>{
  const {floor}=placeFor(2,'山脊·陆路');
  const start=[11.35,82.44], goal=[69,49];
  assert.ok(insideFloor(floor,...start));
  assert.deepEqual(walkRoute(floor,start,goal).at(-1),goal);
});
