import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../public/rpg/noesis/vendor/three.module.min.js';
import {lakeSet} from '../public/rpg/chronicle/rail-scenery.js';
import {ease,mix} from '../public/rpg/chronicle/rail-path.js';
import {releaseCart} from '../public/rpg/chronicle/rail-physics.js';

test('the lake portal, launch, rider and tracking shot clear the actual shore rocks',()=>{
  const {group}=lakeSet(null,null),rocks=[];
  group.updateMatrixWorld(true);
  group.traverse(mesh=>{
    if(!mesh.visible || !mesh.isInstancedMesh || mesh.geometry.type!=='IcosahedronGeometry')return;
    const vertices=mesh.geometry.getAttribute('position'),transform=new T.Matrix4(),point=new T.Vector3();
    for(let i=0;i<mesh.count;i++){
      mesh.getMatrixAt(i,transform);
      transform.premultiply(mesh.matrixWorld);
      const bounds=new T.Box3();
      for(let j=0;j<vertices.count;j++)bounds.expandByPoint(point.fromBufferAttribute(vertices,j).applyMatrix4(transform));
      rocks.push(bounds);
    }
  });
  assert.ok(rocks.length>80);
  const track=new T.Box3(new T.Vector3(-1.6,11.95,-3),new T.Vector3(1.6,14.6,12));
  assert.ok(rocks.every(box=>!box.intersectsBox(track)),'an outlet rock overlaps the rail and passenger clearance');
  const release=.56;
  const sim=releaseCart({origin:[0,12,-2.65],forward:[0,.19,-.982],rotation:[0,0,0,1],water:true,velocity:12.3});
  for(let frame=0;frame<=260;frame++){
    const t=frame/60,cart=new T.Vector3(),rider=new T.Vector3();
    if(t<release){
      cart.set(0,12,mix(4.2,-2.65,t/release));rider.copy(cart).add(new T.Vector3(0,1.035,.21));
    }else{
      sim.sample(t-release);cart.copy(sim.cart.position);rider.copy(sim.hero.position);
    }
    const landing=ease((t-1.85)/1.3);
    const eye=new T.Vector3(mix(9.2+2*t,6.9,landing),mix(12.4-1.65*Math.min(3,t),3.15,landing),2-8*t);
    const focus=cart.clone().lerp(rider,.7+.29*ease((t-2.05)/1.0));focus.y+=.5;
    const ray=new T.Ray(eye,focus.clone().sub(eye).normalize());
    for(const box of rocks){
      assert.ok(box.distanceToPoint(cart)>1.45 && box.distanceToPoint(rider)>.95,`rock in launch path at frame ${frame}`);
      const hit=ray.intersectBox(box,new T.Vector3());
      assert.ok(!hit || eye.distanceTo(hit)>eye.distanceTo(focus),`rock blocks the tracking shot at frame ${frame}`);
    }
  }
});
