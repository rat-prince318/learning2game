import * as T from '../noesis/vendor/three.module.min.js';
import {makeBlackDragon} from './mine-black-dragon.js';
import {offset,clamp,ease,mix,noise} from './rail-path.js';

export function dragonPass(scene,lowDetail){
  const dragon=makeBlackDragon({lowDetail});dragon.root.scale.setScalar(1.18);scene.add(dragon.root);
  const rim=new T.DirectionalLight(0x99ddff,2.3);scene.add(rim,rim.target);
  const geo=new T.IcosahedronGeometry(1,0);
  const debris=new T.InstancedMesh(geo,new T.MeshStandardMaterial({color:0xc7996d,roughness:.9,flatShading:true}),42);
  debris.frustumCulled=false;scene.add(debris);
  const flare=new T.PointLight(0xff883b,0,14);scene.add(flare);
  const chip=new T.Object3D(),q=new T.Vector3(),p=new T.Vector3(),direction=new T.Vector3(),up=new T.Vector3(0,1,0);
  function watch(t,side){
    return [side*(5.6+2.4*Math.sin(t*.92)),4.9+1.05*Math.sin(t*.81),-7.5+2.5*Math.cos(t*.83)];
  }
  function position(s,time){
    const flank=-s.side,age=s.strikeAge;
    if(age==null){
      const orbit=watch(time,flank),intro=1-ease(s.elapsed/1.05);
      return [orbit[0]+flank*intro*12,orbit[1]+intro*4.6,orbit[2]+intro*6.0];
    }
    const start=watch(time-age,flank);
    if(age<.76){
      const u=ease(age/.76);return [mix(start[0],flank*.25,u),mix(start[1],.55,u),mix(start[2],.15,u)];
    }
    const u=clamp((age-.76)/2.1);
    return [-flank*(.2+u*21),.55+u*(u*15-3),.15+12*u];
  }
  function frame(s,fr){
    const age=s.strikeAge,seen=(s.crossing||s.phase==='divert')&&s.phase!=='wasted';
    dragon.root.visible=seen&&(age==null||age<3.0);debris.visible=seen&&age>=.76&&age<2.8;flare.intensity=0;
    rim.visible=dragon.root.visible;
    if(dragon.root.visible){
      const a=position(s,s.clock),l=offset(fr,...a);
      dragon.root.position.fromArray(l);rim.target.position.copy(dragon.root.position);rim.position.fromArray(offset(fr,a[0]-s.side*7,a[1]+6,a[2]+2));
      // In the lead-in the dragon banks across the line in a three-quarter view;
      // its lowered head reaches the truss just before the first section shears.
      const flank=-s.side;
      const dive=age==null?0:Math.sin(Math.PI*clamp(age/1.36));
      const aim=[-flank*(.72+.20*Math.cos(s.clock*.9)),age==null?-.13:mix(-.54,.32,ease((age-.73)/.64)),age==null?-.55:mix(-.55,.70,ease(age/.42))];
      direction.fromArray(offset(fr,...aim)).sub(q.fromArray(fr.p)).normalize();
      dragon.root.up.copy(up);dragon.root.lookAt(p.copy(dragon.root.position).sub(direction));
      dragon.root.rotateZ(flank*(age==null?.22*Math.sin(s.clock*.9):.34*dive));
      dragon.pose(s.clock,{dive,impact:age==null?0:Math.max(0,1-Math.abs(age-.78)*4.2)});
    }
    if(debris.visible){
      const t=age-.76;
      for(let i=0;i<debris.count;i++){
        const x=(noise(i,2)-.5)*14*t,y=(1.3+noise(i,7)*8)*t-5.5*t*t,z=(noise(i,22)-.5)*11*t;
        chip.position.fromArray(offset(fr,x,y,z));chip.rotation.set(i+t*(1+i%5),t*(i%7-3),t*(1.5+i%4));
        const r=.04+.1*noise(i,18);chip.scale.set(r*2,r,r*(1+i%5));chip.updateMatrix();debris.setMatrixAt(i,chip.matrix);
      }
      debris.instanceMatrix.needsUpdate=true;flare.position.fromArray(offset(fr,0,1.3,0));flare.intensity=Math.max(0,1-t/.45)*78;
    }
  }
  return {frame,hide(){dragon.root.visible=false;debris.visible=false;rim.visible=false;flare.intensity=0;},dispose(){
    scene.remove(dragon.root,debris,flare,rim,rim.target);rim.dispose();dragon.dispose();debris.dispose();geo.dispose();debris.material.dispose();flare.dispose();
  }};
}
