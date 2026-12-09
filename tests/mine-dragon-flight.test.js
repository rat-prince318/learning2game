import assert from 'node:assert/strict';
import {after,before,test} from 'node:test';
import * as T from '../public/rpg/noesis/vendor/three.module.min.js';
import {DRAGON_CONTACT_DELAY,GAUGE,offset} from '../public/rpg/chronicle/rail-path.js';
import {strikeFrame,flightAt,poseDragon} from '../public/rpg/chronicle/rail-dragon-flight.js';
import {makeBlackDragon} from '../public/rpg/chronicle/mine-black-dragon.js';
import {makeRailWorld,disposeWorld} from '../public/rpg/chronicle/rail-world.js';

const originalDocument=globalThis.document;
before(()=>{
  const noop=()=>{};
  const context={fillText:noop,fillRect:noop,strokeRect:noop,beginPath:noop,moveTo:noop,
    quadraticCurveTo:noop,stroke:noop,arc:noop,fill:noop,putImageData:noop,
    createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)})};
  globalThis.document={createElement:()=>({getContext:()=>context})};
});
after(()=>{if(originalDocument===undefined)delete globalThis.document;else globalThis.document=originalDocument;});

test('judgment and lever share a moving dive, with a continuous contact and departure tangent',()=>{
  const fr=strikeFrame(1,[{lane:2,count:4}]);
  for(const side of [-1,1]){
    let last=flightAt(fr,side,-1);
    for(let i=-99;i<=100;i++){
      const next=flightAt(fr,side,i/100);
      assert.ok(next.tip.distanceTo(last.tip)>.065,'The horn must keep moving through the slow shot');
      last=next;
    }
    const contact=flightAt(fr,side,1),following=flightAt(fr,side,1,.0001);
    assert.ok(contact.tip.distanceTo(following.tip)<.001);
    assert.ok(contact.rotation.angleTo(following.rotation)<.001);
    const departure=flightAt(fr,side,1,1.65);
    assert.ok(departure.tip.distanceTo(contact.tip)>22);
  }
});

const unit=new T.Box3(new T.Vector3(-.501,-.501,-.501),new T.Vector3(.501,.501,.501));
const instance=new T.Matrix4(),frame=new T.Matrix4(),relative=new T.Matrix4(),bb=new T.Box3(),tri=new T.Triangle();
function touchesSolid(part,solid){
  relative.copy(solid).invert().multiply(part.mesh.matrixWorld);
  const points=part.mesh.geometry.attributes.position,idx=part.mesh.geometry.index.array;
  const v=Array.from({length:points.count},(_,j)=>new T.Vector3().fromBufferAttribute(points,j).applyMatrix4(relative));
  for(let j=0;j<idx.length;j+=3){
    tri.set(v[idx[j]],v[idx[j+1]],v[idx[j+2]]);
    if(unit.intersectsTriangle(tri))return true;
  }
  return false;
}
function railContacts(world,dragon){
  dragon.root.updateMatrixWorld(true);world.updateMatrixWorld(true);
  const envelope=new T.Box3(),parts=[];
  dragon.root.traverse(mesh=>{
    if(!mesh.isMesh)return;
    mesh.geometry.computeBoundingBox();
    const box=mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld);
    parts.push({mesh,box});envelope.union(box);
  });
  const hits=new Set();
  world.traverse(mesh=>{
    if(!mesh.isInstancedMesh||mesh.geometry.type!=='BoxGeometry')return;
    const moving=mesh.parent.name==='Falling bridge span';
    if(!mesh.userData.railHardware&&!moving)return;
    for(let i=0;i<mesh.count;i++){
      mesh.getMatrixAt(i,instance);frame.multiplyMatrices(mesh.matrixWorld,instance);
      bb.copy(unit).applyMatrix4(frame);
      if(!bb.intersectsBox(envelope))continue;
      for(const part of parts){
        if(bb.intersectsBox(part.box)&&touchesSolid(part,frame)){
          hits.add((moving?'moving':'intact')+'/'+part.mesh.parent.name+'/'+mesh.material.color.getHexString());
        }
      }
    }
  });
  return [...hits];
}
test('the animated nasal horn hits the first moving rail while the complete dragon clears the intact turnout',()=>{
  const dragon=makeBlackDragon({lowDetail:true});dragon.root.scale.setScalar(1.18);
  const texture=new T.Texture(),tip=new T.Vector3();
  try{
    for(const index of [1,3])for(const side of [-1,1]){
      const history=Array.from({length:index},(_,i)=>({lane:i%2,count:4}));
      if(index===3)history[0].bypass=-1;
      const fr=strikeFrame(index,history),aim=new T.Vector3(...offset(fr,-side*GAUGE/2));
      const world=makeRailWorld({index,side,history,count:4,broken:null,stoneTexture:texture,vistas:texture});
      try{
        for(let i=-22;i<=64;i++){
          const progress=Math.min(1,i/22),after=Math.max(0,i-22)*.048;
          world.userData.collapse(progress<1?null:DRAGON_CONTACT_DELAY+after);
          poseDragon(dragon,flightAt(fr,side,progress,after));
          const contacts=railContacts(world,dragon);
          if(progress<1)assert.deepEqual(contacts,[],'Contact before the strike');
          else if(after===0){
            assert.ok(dragon.ramTip.getWorldPosition(tip).distanceTo(aim)<1e-5);
            assert.deepEqual(contacts,['moving/Crowned skull/99a9b0']);
          }else assert.equal(contacts.some(s=>s.startsWith('intact/')),false,'Exit crossed the intact bridge');
        }
      }finally{disposeWorld(world);}
    }
  }finally{dragon.dispose();texture.dispose();}
});
