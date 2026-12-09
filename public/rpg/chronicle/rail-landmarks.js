import * as T from '../noesis/vendor/three.module.min.js';
import {offset,noise} from './rail-path.js';

// Movable scenery uses local coordinates: +X is right, +Y is up, -Z is forward.
const beam=new T.BoxGeometry(1,1,1), drum=new T.CylinderGeometry(1,1,1,18),ring=new T.TorusGeometry(1,.09,6,28);
const spike=new T.ConeGeometry(1,1,5),facet=new T.OctahedronGeometry(1),plane=new T.PlaneGeometry(1,1);
const paint=(c,glow=0)=>new T.MeshStandardMaterial({color:c,emissive:glow,roughness:.64,metalness:.25,flatShading:true,side:T.DoubleSide});
const wood=paint(0x79523b),iron=paint(0x4f5b65),copper=paint(0xb36a3d),rock=paint(0x5d5963);
const quartz=paint(0x6bc9d3,0x16495b),ice=paint(0xbededc,0x396875),glass=paint(0xd8ada0,0x413544);
const bronze=paint(0x997033),moss=paint(0x638465),salt=paint(0x9ba291),jade=paint(0x317a72);
const flow=paint(0x84d9ed,0x397d94),fire=paint(0xfeab59,0xff4e17),sky=paint(0xffe4aa,0xc59549);
function mesh(g,geo,material,x,y,z,w,h,d,tilt=0){
  const o=new T.Mesh(geo,material);o.position.set(x,y,z);o.scale.set(w,h,d);o.rotation.z=tilt;g.add(o);return o;
}
function beamBetween(g,m,a,b,size,depth=size){
  const p=new T.Vector3(...a),q=new T.Vector3(...b),v=q.clone().sub(p);
  const piece=mesh(g,beam,m,0,0,0,size,v.length(),depth);piece.position.copy(p.lerp(q,.5));
  piece.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),v.normalize());return piece;
}
function wheel(group,x,y,z,r){
  const g=new T.Group();group.add(g);g.position.set(x,y,z);
  mesh(g,ring,copper,0,0,0,r,r,r*.85);mesh(g,ring,iron,0,0,.42,r*.79,r*.79,r*.8);
  for(let i=0;i<8;i++){
    const a=i*Math.PI/4;beamBetween(g,bronze,[0,0,0],[r*Math.cos(a),r*Math.sin(a),0],.23,.4);
  }
  const axle=mesh(g,drum,iron,0,0,0,.7,2.2,.7);axle.rotation.x=Math.PI/2;
  return g;
}
function cluster(g,x,y,z,h,m,seed){
  for(let j=0;j<4;j++)mesh(g,facet,m,x+(noise(j,seed)-.5)*2,y+h*(.26+noise(j,seed+1)*.18),z+noise(j,seed+2)*2,.8+j*.13,h*(.55+noise(j,seed)*.38),.8+j*.12,(noise(j,seed+3)-.5)*.65);
}
export function landmarkSet(group,fr,index){
  const root=new T.Group();group.add(root);root.position.fromArray(fr.p);
  const z=new T.Vector3(...fr.f);z.y=0;z.normalize().negate();root.rotation.y=Math.atan2(z.x,z.z);
  const rotors=[],cascades=[],glows=[];
  if(index===0){
    // The old winding house straddles the entry to an extraction shaft.
    for(const side of [-1,1]){
      const x=side*11,z=-16;
      for(const dz of [-3,3]){
        beamBetween(root,iron,[x-3,-10,z+dz],[x-1.5,12,z+dz],.45);
        beamBetween(root,iron,[x+3,-10,z+dz],[x+1.5,12,z+dz],.45);
        beamBetween(root,copper,[x-2,1,z+dz],[x+2,8,z+dz],.33);
      }
      mesh(root,beam,iron,x,10,z,4.8,.6,6.4);
      rotors.push(wheel(root,x,10.7,z+2.8,3.7));
      for(const dx of [-1.5,1.5])beamBetween(root,iron,[x+dx,10,z+2.8],[x+dx,-18,z+2.8],.085);
      for(let j=0;j<4;j++)mesh(root,beam,copper,x,-4+j*1.25,z+1.9,3.7,.12,2.4);
    }
  }else if(index===1){
    for(let i=0;i<13;i++){
      const side=i%2?1:-1;cluster(root,side*(10+noise(i,8)*12),-4+noise(i,13)*3,-7-i*1.6,4+noise(i,6)*9,i%3===0?ice:quartz,i);
    }
    for(let k=0;k<11;k++){
      const x=13+k*.68,y=2.1+Math.sin(k*.63)*.7,z=-22-Math.cos(k*.33)*2.7;
      cascades.push(mesh(root,plane,k%3?flow:ice,x,y,z,.4+noise(k)*.5,15+noise(k,9)*4,1));
    }
  }else if(index===2){
    for(const [x,z,r] of [[-12,-17,4.2],[16,-11,3.15],[-22,-28,4.8]]){
      mesh(root,drum,iron,x,1,z,r,11,r);
      mesh(root,drum,copper,x,6.9,z,r*.55,4.3,r*.55);
      for(const y of [-2,1,4]) mesh(root,drum,copper,x,y,z,r*1.03,.34,r*1.03);
      glows.push(mesh(root,plane,fire,x,.5,z+r+.05,r*1.15,2.9,1));
      for(const dx of [-1,0,1])mesh(root,beam,iron,x+dx*r*.32,.5,z+r+.15,.16,3.15,.19);
      for(let j=0;j<4;j++)mesh(root,beam,iron,x-r-1,j*1.65-1,z,2.3,.15,1.4);
    }
    for(let i=0;i<8;i++)beamBetween(root,i%2?fire:copper,[-24+i*6,-14,-24+Math.sin(i)*3],[-18+i*6,-14,-24+Math.sin(i+1)*3],2.2,.26);
  }else if(index===3){
    for(let s of [-1,1]){
      const x=s*20;
      for(const z of [-3,-20,-38]){
        mesh(root,beam,rock,x,-4,z,2.0,29,2.2);mesh(root,beam,copper,x,10.3,z,2.9,.6,2.8);
      }
      for(let k=0;k<16;k++){
        const z=-3-k*2.2,y=10-5.8*Math.abs(Math.sin(Math.PI*k/8));
        const endY=10-5.8*Math.abs(Math.sin(Math.PI*(k+1)/8));
        beamBetween(root,bronze,[x,y,z],[x,endY,z-2.2],.18);
        beamBetween(root,iron,[x,y,z],[x,-2.8,z],.09);
      }
      mesh(root,beam,wood,x,-3,-20,3.8,.38,38);
      for(let j=0;j<6;j++)mesh(root,spike,rock,x+s*(4+j),-10-j%2,-7-j*4,2.5,14,3,.28*s);
    }
  }else{
    for(let tier=0;tier<3;tier++){
      const z=-12-tier*9,span=8+tier*2.8;
      for(const s of [-1,1]){
        mesh(root,beam,salt,s*span,4.8,z,1.65,15,2.8,s*.06);
        mesh(root,beam,jade,s*span,9.7,z,2.7,.65,3.4);
        mesh(root,beam,moss,s*(span-1),11.6,z,3,.65,2.9);
      }
      mesh(root,beam,salt,0,13.1,z,span*2+5,1.45,3.4);
      mesh(root,beam,bronze,0,14.1,z,span*2+7,.55,3.9);
    }
    for(let k=0;k<11;k++)mesh(root,facet,k%2?sky:glass,-13+k*2.6,17+noise(k,8)*2,-33,.42,1.8,.5);
  }
  return time=>{
    rotors.forEach((r,i)=>{r.rotation.z=time*(i?.34:-.31);});
    cascades.forEach((c,i)=>{c.position.y=2.1+Math.sin(time*3.7+i*.63)*.7;});
    if(glows.length)fire.emissiveIntensity=.78+.22*Math.sin(time*7)+.12*Math.sin(time*11.3);
  };
}
