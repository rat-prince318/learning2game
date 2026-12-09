import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import * as T from '../public/rpg/noesis/vendor/three.module.min.js';
import { frameAt, offset, routeWith, withBypass, forkAt, crossingAt, hasCrossing, ease, GAUGE, DRAGON_CONTACT_DELAY } from '../public/rpg/chronicle/rail-path.js';
import { makeRailWorld, disposeWorld } from '../public/rpg/chronicle/rail-world.js';
import { fallCameraPosition } from '../public/rpg/chronicle/rail-fall-camera.js';
import { releaseCart } from '../public/rpg/chronicle/rail-physics.js';

// A canvas is needed to draw signal letters and small material textures. Only
// the geometry and world transforms are used by the clearance checks.
const oldDocument=globalThis.document;
before(()=>{
  const noop=()=>{};
  const context={
    fillText:noop,fillRect:noop,strokeRect:noop,beginPath:noop,moveTo:noop,
    quadraticCurveTo:noop,stroke:noop,arc:noop,fill:noop,putImageData:noop,
    createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
  };
  globalThis.document={createElement:()=>({getContext:()=>context})};
});
after(()=>{if(oldDocument===undefined)delete globalThis.document;else globalThis.document=oldDocument;});

const V=a=>new T.Vector3(...a);
const texture=new T.Texture();
const tempMatrix=new T.Matrix4(), triangle=new T.Triangle(), relative=new T.Matrix4();
const worldBox=new T.Box3(),verticesByGeometry=new WeakMap();
const car=new T.Box3(V([-1.05,.08,-.36]),V([1.05,2.9,.36]));
const aboveFloor=new T.Box3(V([-.85,.501,-.32]),V([.85,1.50,.32]));
const eye=new T.Box3(V([-.16,-.16,-.16]),V([.16,.16,.16]));
const bucketSize=3;

// Build a spatial index from the actual generated meshes, including nested
// groups and individual stone instances. No obstacle list or clearance
// predicate from the scenery generator is shared with this test.
function indexWorld(world,includeHardware=false) {
  const bins=new Map();
  world.updateMatrixWorld(true);
  world.traverseVisible(mesh=>{
    if(!mesh.isMesh || (!includeHardware&&mesh.userData.railHardware))return;
    const geometry=mesh.geometry;
    geometry.computeBoundingBox();
    let points=verticesByGeometry.get(geometry);
    if(!points){
      const p=geometry.attributes.position;
      points=Array.from({length:p.count},(_,i)=>new T.Vector3().fromBufferAttribute(p,i));
      verticesByGeometry.set(geometry,points);
    }
    const instances=mesh.isInstancedMesh?mesh.count:1;
    for(let i=0;i<instances;i++){
      const matrix=mesh.matrixWorld.clone();
      if(mesh.isInstancedMesh){mesh.getMatrixAt(i,tempMatrix);matrix.multiply(tempMatrix);}
      const box=geometry.boundingBox.clone().applyMatrix4(matrix);
      const entry={matrix,box,points,indices:geometry.index?.array,
        name:mesh.name || mesh.userData.railLabel || geometry.type+' '+mesh.material.color?.getHexString()};
      for(let z=Math.floor(box.min.z/bucketSize);z<=Math.floor(box.max.z/bucketSize);z++){
        if(!bins.has(z))bins.set(z,[]);
        bins.get(z).push(entry);
      }
    }
  });
  return bins;
}

function firstCollision(bins, transform, envelope) {
  worldBox.copy(envelope).applyMatrix4(transform);
  const inverse=transform.clone().invert(), seen=new Set();
  for(let z=Math.floor(worldBox.min.z/bucketSize);z<=Math.floor(worldBox.max.z/bucketSize);z++){
    for(const row of bins.get(z)||[]){
      if(seen.has(row)||!row.box.intersectsBox(worldBox))continue;
      seen.add(row);
      relative.multiplyMatrices(inverse,row.matrix);
      const {points,indices}=row, count=indices?.length??points.length;
      for(let j=0;j<count;j+=3){
        triangle.a.copy(points[indices?indices[j]:j]).applyMatrix4(relative);
        triangle.b.copy(points[indices?indices[j+1]:j+1]).applyMatrix4(relative);
        triangle.c.copy(points[indices?indices[j+2]:j+2]).applyMatrix4(relative);
        if(envelope.intersectsTriangle(triangle))return row.name;
      }
    }
  }
  return null;
}

function carTransform(fr) {
  return new T.Matrix4().makeBasis(V(fr.right),V(fr.up),V(fr.f).negate()).setPosition(V(fr.p));
}

function check(bins,transform,envelope,description) {
  const hit=firstCollision(bins,transform,envelope);
  assert.equal(hit,null,`${description} intersects ${hit}`);
}

function sweep(bins,path,start,end,name,envelope=car) {
  // Adjacent 0.72 m deep probes overlap at the 0.45 m sampling interval.
  for(let d=start;d<end+.43;d+=.45){
    const at=Math.min(d,end);
    check(bins,carTransform(frameAt(at,path)),envelope,`${name} ${at.toFixed(2)} m`);
  }
}

function cameraAt(bins,pos,name){
  check(bins,new T.Matrix4().makeTranslation(...pos.toArray()),eye,name);
}

function cameraPasses(bins,index,side,before){
  if(index===0){
    for(let t=0;t<=3.02;t+=.09){
      const push=ease((t-1.82)/1.2),f=frameAt(6.4+1.6*push,[]);
      const orbit=.43*Math.sin(t*.7);
      const camera=V(offset(f,-3.54-orbit,2.20+orbit*.2,3.90-.4*t)).lerp(V(offset(f,0,1.58,.06)),push);
      cameraAt(bins,camera,'boarding camera');
    }
  }
  if(!hasCrossing(index))return;
  const split=crossingAt(index);
  // The answer clock changes the cart's initial position for the QTE.
  for(const start of [split-17,split-12]){
    let d=start;
    for(let t=0;t<2.06;t+=.045){
      const f=frameAt(d,before),outside=ease(Math.sin(Math.PI*t/2.06));
      const camera=V(offset(f,0,1.72,-.21)).lerp(V(offset(f,-side*3.6,2.6,-4.1)),outside);
      cameraAt(bins,camera,'switch camera at '+d.toFixed(2)+' m');
      d+=(5+20*ease(t/1.25))*.045;
    }
  }
}

function fallCamera(bins,path,edge,bypassSide=0){
  for(let t=0;t<=2.4;t+=.035){
    cameraAt(bins,V(fallCameraPosition(path,edge,t,bypassSide)),'fall camera at '+t.toFixed(2)+' s');
  }
}

// Inspect the two actual steel heads of every rendered span. Checking only
// the curve would also pass if the mesh had never been built in the gap.
function railHeads(world){
  const bins=new Map(),inst=new T.Matrix4(),final=new T.Matrix4(),nearest=new T.Vector3();
  world.updateMatrixWorld(true);
  world.traverseVisible(mesh=>{
    if(!mesh.isInstancedMesh || mesh.material?.color?.getHex()!==0x99a9b0)return;
    for(let i=0;i<mesh.count;i++){
      mesh.getMatrixAt(i,inst);final.multiplyMatrices(mesh.matrixWorld,inst);
      const a=V([0,0,-.5]).applyMatrix4(final),b=V([0,0,.5]).applyMatrix4(final),seg=new T.Line3(a,b);
      const lo=Math.floor((Math.min(a.z,b.z)-.12)/3),hi=Math.floor((Math.max(a.z,b.z)+.12)/3);
      for(let n=lo;n<=hi;n++){if(!bins.has(n))bins.set(n,[]);bins.get(n).push(seg);}
    }
  });
  return point=>(bins.get(Math.floor(point.z/3))??[]).some(seg=>seg.closestPointToPoint(point,true,nearest).distanceToSquared(point)<.075**2);
}

test('the main and escape rails stay complete until impact, and only the main span is torn out',()=>{
  for(const index of [1,3])for(const side of [-1,1])for(const crossingFailure of [false,true]){
    const history=Array.from({length:index},(_,i)=>({lane:i%2?3:0,count:4}));
    const direct=withBypass(history,index,0),spur=withBypass(history,index,side),split=crossingAt(index);
    const world=makeRailWorld({index,history,count:4,side,broken:null,crossingFailure,stoneTexture:texture,vistas:texture});
    try{
      const checkLine=(heads,path,from,to,present,label)=>{
        for(let d=from;d<=to;d+=.37)for(const hand of [-1,1]){
          const p=V(offset(frameAt(d,path),hand*GAUGE/2,-.042));
          assert.equal(heads(p),present,`${label}, section ${index+1}, side ${side}, at ${d.toFixed(2)} m`);
        }
      };
      world.userData.collapse(DRAGON_CONTACT_DELAY-.001);
      const ready=railHeads(world);
      checkLine(ready,direct,split-22,split+65.8,true,'intact main track to the far bore');
      checkLine(ready,spur,split-5,split+53,true,'intact escape track');
      world.userData.collapse(3.0);
      const broken=railHeads(world);
      checkLine(broken,spur,split-5,split+53,true,'escape route after impact');
      checkLine(broken,direct,split+7.5,split+18,false,'broken central span');
      checkLine(broken,direct,split+20,split+65.8,true,'surviving far abutment');
    }finally{disposeWorld(world);}
  }
});

test('the last timber gallery has a continuous floor between the two walls below the rails',()=>{
  for(const lane of [0,2,3]){
    const index=4,path=[{lane:1,count:4,bypass:-1},{lane:2,count:4},{lane:2,count:4,bypass:1},{lane,count:4}];
    const world=makeRailWorld({index,history:path,count:4,side:1,broken:null,stoneTexture:texture,vistas:texture});
    try{
      const floor=world.getObjectByName('Continuous tunnel floor');floor.updateWorldMatrix(true,false);
      const ray=new T.Raycaster();
      for(let d=523;d<578;d+=.85)for(const x of [-5,-3.5,-2,-.69,0,.69,2,3.5,5]){
        const fr=frameAt(d,path);ray.set(V(offset(fr,x,.24)),V(fr.up).negate());
        const hit=ray.intersectObject(floor,false)[0];
        assert.ok(hit&&hit.distance<2.25,`open ground at ${d.toFixed(1)} m, cross section ${x}, lane ${lane}`);
      }
    }finally{disposeWorld(world);}
  }
});

test('the canyon banks have no inverted overhangs in either dragon encounter',()=>{
  for(const index of [1,3]){
    const history=Array.from({length:index},(_,i)=>({count:4,lane:i%2?3:0}));
    const world=makeRailWorld({index,history,count:4,side:index===1?-1:1,stoneTexture:texture,vistas:texture});
    try{
      const mesh=world.getObjectByName('Switch ravine and abutments'),g=mesh.geometry;
      const positions=g.attributes.position,faces=g.index?.array;
      for(let i=0;i<(faces?.length??positions.count);i+=3){
        const [a,b,c]=[i,i+1,i+2].map(j=>new T.Vector3().fromBufferAttribute(positions,faces?faces[j]:j));
        assert.ok(b.sub(a).cross(c.sub(a)).y>0,`canyon terrain folding over itself in section ${index+1}`);
      }
    }finally{disposeWorld(world);}
  }
});

test('the four moving dragon-struck spans clear the falling wagon and rider',()=>{
  const wagon=new T.Box3(V([-.70,.42,-.82]),V([.70,1,.82]));
  const rider=new T.Box3(V([-.22,-.40,-.16]),V([.22,.77,.16]));
  const unit=V([1,1,1]),matrix=new T.Matrix4();
  for(const index of [1,3])for(const side of [-1,1]){
    const history=Array.from({length:index},(_,i)=>({lane:i%2?0:3,count:4}));
    const direct=withBypass(history,index,0),edge=frameAt(crossingAt(index)+5,direct);
    const rotation=new T.Quaternion().setFromRotationMatrix(carTransform(edge)).toArray();
    const world=makeRailWorld({index,history,count:4,side,broken:null,crossingFailure:true,stoneTexture:texture,vistas:texture});
    try {
      const spans=world.children.filter(mesh=>mesh.name==='Falling bridge span');
      assert.equal(spans.length,4);
      // A wrong answer can launch the impact immediately. A mistimed switch
      // lets the bridge fall further before either character leaves the lip.
      for(const alreadyFalling of [0,.34,1.08,2.8]){
        const sim=releaseCart({origin:edge.p,forward:edge.f,rotation,water:false,velocity:15});
        for(let tick=0;tick<=46;tick++){
          const t=tick/30;sim.sample(t);world.userData.collapse(.90+t+alreadyFalling);
          for(const span of spans){
            const bins=indexWorld(span,true);
            for(const [body,bounds] of [[sim.cart,wagon],[sim.hero,rider]]){
              matrix.compose(V([body.position.x,body.position.y,body.position.z]),new T.Quaternion().copy(body.quaternion),unit);
              check(bins,matrix,bounds,`moving bridge in section ${index+1}, side ${side}, fall ${t.toFixed(2)}s`);
            }
          }
        }
      }
    } finally {disposeWorld(world);}
  }
});

for(const count of [4,5,6]){
  test('every mine branch clears the car and cinematic cameras with '+count+' exits',()=>{
    for(let index=0;index<5;index++)for(const side of hasCrossing(index)?[-1,1]:[1]){
      const history=Array.from({length:index},(_,j)=>{
        const previousCount=[6,4,5][(j+count)%3];
        return {count:previousCount,lane:j%2===0?previousCount-1:0,
          ...(hasCrossing(j+1)&&j+1<index?{bypass:j===0?side:-side}:{})};
      });
      const fork=forkAt(index),path=hasCrossing(index)?withBypass(history,index,side):history;
      // Load exactly where the previous set hands off to this one on screen.
      const start=index===0?6.4:forkAt(index-1)+44;
      const world=makeRailWorld({index,history,count,broken:null,side,stoneTexture:texture,vistas:texture});
      try {
        world.userData.animate?.(2.47);
        const bins=indexWorld(world),withRails=indexWorld(world,true),label=`section ${index+1}, bypass ${side}`;
        sweep(bins,path,start,fork,label+' approach');
        for(let lane=0;lane<count;lane++){
          const exit=routeWith(path,index,lane,count);
          sweep(bins,exit,fork,fork+(index===4?29:44),label+', lane '+lane);
          // At a shared switch the other rails may touch a wheel flange, but
          // neither their steel sections nor their trestles may enter the cab.
          sweep(withRails,exit,fork-1,fork+29,label+' neighbouring track',aboveFloor);
        }
        cameraPasses(bins,index,side,path);
        if(hasCrossing(index)){
          world.userData.collapse(4);
          const collapsed=indexWorld(world),split=crossingAt(index);
          sweep(collapsed,path,split-5,split+34,label+' collapsed bypass');
          fallCamera(indexWorld(world,true),history,split+5,side);
        }
      } finally {disposeWorld(world);}
      for(let lane=0;lane<count;lane++){
        const brokenWorld=makeRailWorld({index,history,count,broken:lane,side,stoneTexture:texture,vistas:texture});
        try {
          const exit=routeWith(path,index,lane,count);
          sweep(indexWorld(brokenWorld),exit,fork-4,fork+10,'broken track');
          fallCamera(indexWorld(brokenWorld,true),exit,fork+10);
        } finally {disposeWorld(brokenWorld);}
      }
    }
  });
}
