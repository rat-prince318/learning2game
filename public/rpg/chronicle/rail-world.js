import * as T from '../noesis/vendor/three.module.min.js';
import {frameAt,offset,routeWith,forkAt,laneCount,GAUGE,noise,clamp,spine,hasCrossing,crossingAt,withBypass} from './rail-path.js';
import {landmarkSet} from './rail-landmarks.js';
import {finish} from './rail-surface.js';

const V=a=>new T.Vector3(...a), up=new T.Vector3(0,1,0);
const cube=new T.BoxGeometry(1,1,1), stone=new T.IcosahedronGeometry(1,1), diamond=new T.OctahedronGeometry(1,0);
const colors=[0xe4aa6c,0x67c8b2,0xe17b66,0x96acdf,0xbed687];
const signalPaint=[0xf4bd6c,0x65c7de,0x9ed17c,0xde99c2,0xaacde1,0xc0c1c7];
const make=(color,metalness=0,roughness=.8)=>new T.MeshStandardMaterial({color,metalness,roughness});
const tracks={rail:make(0x99a9b0,.75,.29),web:make(0x4a5054,.58,.49),tie:make(0x785039),beam:make(0x875c43),
  dark:make(0x383e44,.5),brass:make(0xba8453,.64,.47),rock:make(0x475461),mineral:make(0x75aeae,.3,.31),
  soil:make(0x464347),ore:make(0x8b6e65),rope:make(0x4d3a2e)};
const lamps=new T.MeshBasicMaterial({color:0xffc580});
const glyphTextures=new Map();
export function panorama(group,texture,row,center,radius,height,rotation=0){
  const geo=new T.CylinderGeometry(radius,radius,height,80,1,true);
  const mat=new T.ShaderMaterial({side:T.BackSide,transparent:true,depthWrite:false,
    uniforms:{art:{value:texture},atlas:{value:(2-row)/3},sky:{value:row===2?1:0}},
    vertexShader:'varying vec2 tex;void main(){tex=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:`
      uniform sampler2D art;uniform float atlas;uniform float sky;varying vec2 tex;
      void main(){
        float y=tex.y*(1.+sky*.8);
        vec3 ink=texture2D(art,vec2(tex.x,atlas+.0014+clamp(y,0.,1.)*.3305)).rgb;
        float edge=smoothstep(0.,.15,y)*(1.-smoothstep(.73,1.,y));
        gl_FragColor=vec4(ink,edge*(.76+sky*.24));
        #include <colorspace_fragment>
      }`});
  mat.color=new T.Color(row===2?0x93b1a5:0x345065);
  const mesh=new T.Mesh(geo,mat);mesh.position.fromArray(center);mesh.rotation.y=rotation;mesh.userData.geometry=mesh.userData.material=true;group.add(mesh);
  mesh.renderOrder=-5;
}
const lanternsNow=[];
function lampHalos(group){
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(lanternsNow.flat(),3));
  const m=new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,
    vertexShader:'void main(){vec4 p=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*p;gl_PointSize=clamp(500./max(.1,-p.z),4.,95.);}',
    fragmentShader:'void main(){float r=length(gl_PointCoord-.5)*2.;float a=pow(max(0.,1.-r),3.);gl_FragColor=vec4(1.,.46,.12,a*.58);}'});
  const dots=new T.Points(g,m);dots.userData.geometry=dots.userData.material=true;group.add(dots);
}
function signTexture(letter,color){
  const key=letter+color;if(glyphTextures.has(key))return glyphTextures.get(key);
  const canvas=document.createElement('canvas');canvas.width=canvas.height=128;
  const g=canvas.getContext('2d');g.fillStyle='#172528';g.fillRect(0,0,128,128);
  const hue='#'+color.toString(16).padStart(6,'0');g.strokeStyle=hue;g.lineWidth=6;g.strokeRect(5,5,118,118);
  g.fillStyle=hue;g.font='bold 91px Georgia,serif';g.textAlign='center';g.textBaseline='middle';g.fillText(letter,64,68);
  for(const x of [13,115])for(const y of [13,115]){g.beginPath();g.arc(x,y,2.4,0,Math.PI*2);g.fill();}
  const tex=new T.CanvasTexture(canvas);tex.colorSpace=T.SRGBColorSpace;
  const mat=new T.MeshBasicMaterial({map:tex,side:T.DoubleSide});glyphTextures.set(key,mat);return mat;
}
export function disposeWorld(group){
  group.traverse(o=>{if(o.isInstancedMesh)o.dispose();if(o.userData.geometry)o.geometry?.dispose();
    if(o.userData.material)o.material?.dispose();});group.clear();
}
function batch(group){
  const batches=new Map(),tmp=new T.Object3D(),q=new T.Quaternion(),scale=new T.Vector3();
  const one=(geo,mat,pos,orientation,sizes)=>{
    let entry=batches.get(mat);if(!entry){entry=new Map();batches.set(mat,entry);}
    if(!entry.has(geo))entry.set(geo,[]);
    tmp.position.copy(pos);tmp.quaternion.copy(orientation);tmp.scale.fromArray(sizes);tmp.updateMatrix();entry.get(geo).push(tmp.matrix.clone());
  };
  return {
    box:(pos,sz,m=tracks.beam,rotation=0)=>one(cube,m,V(pos),q.setFromAxisAngle(up,rotation),sz),
    rock:(pos,sz,m=tracks.rock,rotation=0)=>one(stone,m,V(pos),q.setFromEuler(new T.Euler(rotation*.65,rotation,.17)),sz),
    gem:(pos,sz,m=tracks.mineral,rotation=0)=>one(diamond,m,V(pos),q.setFromEuler(new T.Euler(.14,rotation,rotation*.4)),sz),
    beam:(a,b,width,depth,m=tracks.beam)=>{
      const start=V(a),end=V(b);scale.subVectors(end,start);
      const length=scale.length();if(length<1e-5)return;
      const dir=scale.normalize();let right=new T.Vector3().crossVectors(up,dir);
      if(right.lengthSq()<.0001)right.set(1,0,0);else right.normalize();
      const normal=new T.Vector3().crossVectors(dir,right);
      q.setFromRotationMatrix(new T.Matrix4().makeBasis(right,normal,dir));
      one(cube,m,start.lerp(end,.5),q,[width,depth,length+.012]);
    },
    done:()=>{for(const [material,entries] of batches)for(const [geo,rows] of entries){
      const mesh=new T.InstancedMesh(geo,material,rows.length);rows.forEach((row,i)=>mesh.setMatrixAt(i,row));
      mesh.computeBoundingSphere();mesh.userData.structure=true;group.add(mesh);
    }},
  };
}
const ring=[[-1,0],[-1.12,.28],[-1.02,.62],[-.81,.87],[-.38,1.04],[.05,1.11],[.52,.99],[.86,.83],[1.12,.43],[1,0]];
function cavern(group,path,start,end,wide,high,stoneTexture,key) {
  const positions=[],uv=[],tints=[];
  const divisions=Math.max(2,Math.ceil((end-start)/3));
  let old=null;
  for(let i=0;i<=divisions;i++){
    const d=start+(end-start)*i/divisions,fr=frameAt(d,path);
    const wall=ring.map(([x,y],j)=>offset(fr,x*wide*(.90+noise(i+key,j)*.18),y*high+(noise(i+2*key,j)-.5)*.53-.42));
    if(old){
      for(let k=0;k<ring.length-1;k++){
        const q=[old[k],old[k+1],wall[k+1],wall[k]],tc=[[0,0],[wide*.32,0],[wide*.32,1],[0,1]];
        for(const ii of [0,2,1,0,3,2]){
          positions.push(...q[ii]);uv.push(...tc[ii]);
          const shade=.56+noise(i+key,k+ii*.25)*.26;
          tints.push(shade*.90,shade*.99,shade*1.03);
        }
      }
    }
    old=wall;
  }
  const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(positions,3));geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setAttribute('color',new T.Float32BufferAttribute(tints,3));geo.computeVertexNormals();
  const mat=new T.MeshStandardMaterial({color:0xabbaae,map:stoneTexture,vertexColors:true,side:T.DoubleSide,roughness:1});
  const mesh=new T.Mesh(geo,mat);mesh.userData.geometry=mesh.userData.material=true;group.add(mesh);
}
function shaft(group,b,fr,texture,index){
  // A continuous excavated cavern connects the five tunnel mouths. Bands of
  // strata extend below the trestles, so the camera can follow a body into the shaft.
  const pos=[],uv=[],colors=[],rings=[];
  const tiers=[[-57,.23],[-42,.47],[-28,.70],[-10,.94],[2,1],[12,.96],[22,.69],[27,.28],[28,.012]];
  const segs=39;
  const width=[1,.88,1.07,.78,1.17][index],depth=[1,1.14,.83,1.30,.91][index];
  for(const [row,[y,rad]] of tiers.entries()){
    const ring=[];
    for(let i=0;i<=segs;i++){
      const k=i%segs,a=k/segs*Math.PI*2,grain=1+.052*Math.sin(3*a)+.044*noise(k,index+3);
      ring.push(offset(fr,Math.cos(a)*63*rad*grain*width,y*depth+(noise(k,row+88)-.5)*2.3,12+Math.sin(a)*70*rad*grain));
    }rings.push(ring);
  }
  for(let y=0;y<rings.length-1;y++)for(let i=0;i<segs;i++){
    const corners=[rings[y][i],rings[y][i+1],rings[y+1][i+1],rings[y+1][i]];
    for(const j of [0,1,2,0,2,3]){
      pos.push(...corners[j]);uv.push((i+(j===1||j===2?1:0))*1.32,y+(j>=2?1:0));
      const base=.46+noise(i,y)*.25;colors.push(base*.84,base*.99,base*1.02);
    }
  }
  const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));geo.computeVertexNormals();
  const wall=new T.Mesh(geo,new T.MeshStandardMaterial({color:0xaebfbb,map:texture,vertexColors:true,side:T.DoubleSide,roughness:1}));
  wall.userData.material=wall.userData.geometry=true;group.add(wall);
  for(let k=0;k<16;k++){
    const x=-40+k*5.5,z=24+Math.sin(k*1.7)*6;
    b.beam(offset(fr,x,20,z-15),offset(fr,x,10-noise(k,44)*8,z-8),.068,.067,tracks.rope);
    if(k%3===0)lantern(b,offset(fr,x,10-noise(k,44)*8,z-8),1.6);
  }
  // A watercourse and scattered mineral deposits give a readable bottom far below the broken rails.
  for(let k=0;k<23;k++){
    const x=Math.sin(k*.30)*5-3,z=-7+k*1.9;
    b.beam(offset(fr,x,-34,z),offset(fr,Math.sin((k+1)*.30)*5-3,-34,z+1.95),2.4,.13,tracks.mineral);
  }
}
function lay(b,path,start,end,viaduct){
  for(let d=start;d<end-.01;d+=1.25){
    const a=frameAt(d,path),c=frameAt(Math.min(end,d+1.25),path);
    for(const side of [-1,1]){
      const x=side*GAUGE/2;
      b.beam(offset(a,x,-.042),offset(c,x,-.042),.093,.084,tracks.rail);
      b.beam(offset(a,x,-.15),offset(c,x,-.15),.071,.14,tracks.web);
      b.beam(offset(a,x,-.22),offset(c,x,-.22),.16,.046,tracks.web);
    }
  }
  for(let d=Math.ceil(start/.86)*.86;d<end;d+=.86){
    const f=frameAt(d,path);
    b.beam(offset(f,-1.04,-.34),offset(f,1.04,-.34),.23,.16,tracks.tie);
  }
  for(let d=Math.ceil(start/4.30)*4.30;d<end;d+=4.30){
    const f=frameAt(d,path),f2=frameAt(Math.min(d+4.3,end),path);
    for(const side of [-1,1]){
      const x=side*.78;
      b.beam(offset(f,x,-.54),offset(f2,x,-.54),.18,.24,tracks.beam);
      if(viaduct){
        b.beam(offset(f,side*.76,-.45),offset(f,side*1.30,-6.6),.19,.20,tracks.beam);
        b.beam(offset(f,side*.92,-1.4),offset(f2,side*1.14,-4.7),.12,.15,tracks.beam);
      }
    }
  }
}
function lantern(b,pos,scale=1){
  const [x,y,z]=pos,s=scale;
  lanternsNow.push([x,y,z]);
  b.box([x,y,z],[.27*s,.45*s,.27*s],lamps);
  for(const h of [-.28,.28])b.box([x,y+h*s,z],[.41*s,.08*s,.41*s],tracks.dark);
  for(const i of [-1,1])for(const k of [-1,1])b.box([x+.17*i*s,y,z+.17*k*s],[.032*s,.60*s,.032*s],tracks.dark);
}
function truss(b,f,w,h,withLamp=true){
  for(const side of [-1,1]){
    const x=side*w;
    b.beam(offset(f,x,-.53),offset(f,x,h),.30,.29);
    b.beam(offset(f,x,h-1.8),offset(f,x-side*1.18,h-.05),.22,.20);
    b.box(offset(f,x,1.2),[.38,.13,.39],tracks.iron||tracks.dark);
  }
  b.beam(offset(f,-w-.32,h),offset(f,w+.32,h),.38,.38);
  if(withLamp){const p=offset(f,w-.85,h-.78);b.beam(offset(f,w-.85,h),p,.048,.048,tracks.dark);lantern(b,p);}
}
function signal(group,b,fr,label,color,rise=0) {
  const w=2.05,h=3.38+rise;truss(b,fr,w,h,false);
  const pos=offset(fr,0,h-.65);b.beam(offset(fr,0,h),pos,.038,.038,tracks.dark);
  const sign=new T.Mesh(new T.PlaneGeometry(1.11,1.11),signTexture(label,color));sign.userData.geometry=true;sign.position.fromArray(pos);
  sign.lookAt(V(pos).addScaledVector(V(fr.f),-1));sign.userData.railLabel=label;group.add(sign);
  for(const side of [-1,1]){
    const q=offset(fr,side*1.7,1.55);lantern(b,q,.85);
  }
}
function ballast(b,path,start,end,seed){
  for(let d=start;d<end;d+=2.7){
    const f=frameAt(d,path);
    // Dark earth never intersects the wheel flanges or the steel rail heads.
    b.rock(offset(f,0,-1.85),[5.9,1.56,3.45],tracks.soil,noise(d,3)*.08);
    for(const side of [-1,1]){
      const n=noise(d,seed+side),x=side*(2+n*2.5);
      b.rock(offset(f,x,-.47),[.50+n*.75,.35+n,.76+n],tracks.ore,n*3);
      if(n>.72)b.gem(offset(f,x,1.2+n*.85),[.18,.78,.26],tracks.mineral,n*4);
    }
  }
}
export function makeRailWorld({index,history,count,broken,stoneTexture,vistas,side}){
  const group=new T.Group(),b=batch(group),fork=forkAt(index);
  lanternsNow.length=0;
  for(const [k,m] of Object.entries(tracks)){
    if(['rock','ore','soil'].includes(k)){m.map=stoneTexture;m.bumpMap=stoneTexture;m.bumpScale=.16;m.needsUpdate=true;}
    else if(!m.map)finish(m,['beam','tie','rope'].includes(k)?'timber':'steel');
  }
  const start=index===0?-17:forkAt(index-1)+13;
  const prior=history.slice(0,index),crossing=hasCrossing(index),split=crossingAt(index);
  const before=crossing?withBypass(prior,index,side):prior;
  const highway=crossing?withBypass(prior,index,0):before;
  const rockHue=colors[index%5];
  if(crossing){
    // A spur leaves the centre line above the chasm. Its far end stays on its
    // own alignment. Only the main bridge has joints which can be torn apart.
    cavern(group,highway,start,split-30,5.8,7.1,stoneTexture,index*11);
    ballast(b,highway,start,split-29,index);
    lay(b,highway,start,split,false);lay(b,highway,split-27,split,true);
    lay(b,highway,split,split+5.0,true);
    lay(b,highway,split+19.4,split+31.5,true);
    lay(b,before,split,fork,true);
    for(let d=start+2;d<split-28;d+=10)truss(b,frameAt(d,highway),4.2,4.9);
    const backdrop=frameAt(split+6,highway);

    for(const sign of [-1,1]){
      for(let k=0;k<8;k++)b.rock(offset(backdrop,sign*(20+noise(k,index)*5),-9+k*.9,-3+k*3.6),[4.9,8,5.3],tracks.rock,k);
    }
    const divertFrame=frameAt(split+17,before);
    signal(group,b,divertFrame,side<0?'←':'→',0x7ddaca);
    const bridge=[];
    for(let j=0;j<4;j++){
      const lo=split+5+j*3.6,part=new T.Group(),bits=batch(part),pivot=frameAt(lo+1.8,highway).p;
      lay(bits,highway,lo,lo+3.6,true);bits.done();
      for(const child of part.children)child.position.fromArray(pivot).negate();
      part.position.fromArray(pivot);group.add(part);bridge.push({part,pivot,j});
    }
    group.userData.collapse=age=>{
      for(const {part,pivot,j} of bridge){
        const t=clamp((age??0)-.76-j*.055,0,2.7);
        part.position.set(pivot[0]+t*(j-1.4)*1.5,pivot[1]-4.9*t*t,pivot[2]+t*(1.8-j));
        part.rotation.set(t*(.38+j*.23),t*(.25-j*.17),t*(j%2?-.69:.46));
      }
    };
  }else{
    const widths=[5.4,5.5,7.2,4.8,6.1],heights=[6.8,7.2,8.5,5.3,9.7];
    cavern(group,before,start,fork-25,widths[index],heights[index],stoneTexture,index*11+5);
    lay(b,before,start,fork-22,false);ballast(b,before,start,fork-24,index+1);
    for(let d=Math.ceil(start/9)*9;d<fork-25;d+=index===2?13:9)truss(b,frameAt(d,before),widths[index]*.79,heights[index]*.70);
    lay(b,before,fork-22,fork,true);
  }
  const main=frameAt(fork,before);
  const domeGeo=new T.SphereGeometry(1,32,16);
  const domeUV=domeGeo.attributes.uv;
  for(let i=0;i<domeUV.count;i++)domeUV.setXY(i,domeUV.getX(i)*8,domeUV.getY(i)*4);
  const domeMat=new T.MeshBasicMaterial({map:stoneTexture,side:T.BackSide,color:[0x756a61,0x819c98,0x96746a,0x8492a7,0xa0a08b][index],fog:false});
  const dome=new T.Mesh(domeGeo,domeMat);dome.scale.set(137,75,147);
  dome.position.fromArray(spine(fork-36,before));dome.rotation.y=index*.7;
  dome.userData.material=dome.userData.geometry=true;group.add(dome);
  // A single open hall spans both junctions; intersecting closed mine shells
  // would cut through the cart and the dragon on their approach.
  if(!crossing)shaft(group,b,main,stoneTexture,index);
  group.userData.animate=landmarkSet(group,main,index);
  // Distant painted strata wrap around the three-dimensional bridge and riders.
  // They occupy the inner cliff face, leaving the lower shaft and roof meshes visible.
  panorama(group,vistas,1,crossing?spine(fork-23,before):offset(main,0,-6,11),crossing?117:64,crossing?95:58,.50+index*.53);
  for(let i=0;i<(crossing?38:88);i++){
    const a=i*2.39996,band=28+noise(i,34)*28;
    const x=Math.cos(a)*band, z=Math.sin(a)*band*.68+12, y=-9-(i%6)*4;
    if(!crossing || Math.abs(x)>27)b.rock(offset(main,x,y,z),[2+noise(i,3)*5,6+noise(i,2)*7,2+noise(i,6)*5],tracks.rock,a);
    if(i%9===0)b.gem(offset(main,x*.88,y+5,z),[1,3,.9],tracks.mineral,a);
  }
  // The ceiling of the switch chamber is high enough to see all four bores.
  for(let i=0;i<20;i++){
    const x=(i%5-2)*13;const z=Math.floor(i/5)*13;
    if(!crossing)b.rock(offset(main,x,25+noise(i,17)*5,z-12),[7,3.2,8],tracks.rock,i*.14);
  }
  const lanes=laneCount(count);
  for(let lane=0;lane<lanes;lane++){
    const path=routeWith(before,index,lane,count),dead=broken===lane;
    const railEnd=dead?fork+10:fork+60;
    lay(b,path,fork,railEnd,true);
    const gate=frameAt(fork+27,path);
    signal(group,b,frameAt(fork+18,path),lane<count?String.fromCharCode(65+lane):'×',lane<count?signalPaint[lane%signalPaint.length]:0x859396,index===3?5.2:0);
    cavern(group,path,fork+28,fork+61,3.4,4.7,stoneTexture,index*23+lane*6);
    for(let d=fork+30;d<fork+61;d+=8.8)truss(b,frameAt(d,path),2.62,3.85);
    for(const side of [-1,1])for(let j=0;j<6;j++){
      const x=side*(3.7+noise(j,lane)*1.05);
      b.rock(offset(gate,x,-1+j*.70),[1.38,1.30,2.8],tracks.rock,.28*j);
    }
    for(let j=0;j<6;j++)b.rock(offset(gate,(j-2.5)*1.34,5.1),[1.68,1.22,2.62],tracks.rock,.37*j);
    if(dead){
      const brokenFrame=frameAt(railEnd,path);
      for(const side of [-1,1])b.beam(offset(brokenFrame,side*.72,-.04),offset(brokenFrame,side*.86,-.4,1.75),.09,.085,tracks.rail);
    }
  }
  if(index===0){
    const dock=frameAt(8,before);
    for(let i=-9;i<6;i++)b.beam(offset(dock,-1.16,-.04,i*.43),offset(dock,-4.13,-.04,i*.43),.43,.15,tracks.tie);
    for(let i=0;i<4;i++){
      const crate=offset(dock,-3.45,.46+i%2*.40,-2-i*.81);
      b.box(crate,[.84,.9,.78],tracks.tie);
      for(const side of [-1,1])b.box([crate[0]+side*.28,crate[1],crate[2]],[.052,.95,.81],tracks.dark);
      lantern(b,offset(dock,-3.4,2.74,i*4-3),1.22);
    }
    for(const x of [-4.2,-1.22]){
      b.beam(offset(dock,x,.20,-6),offset(dock,x,3.75,-6),.24,.23);
      b.beam(offset(dock,x,2.01,-6),offset(dock,x,3.51,-5),.18,.16);
    }
    b.beam(offset(dock,-4.5,3.61,-6),offset(dock,-.78,3.61,-6),.34,.31);
    for(const x of [-3.1,-2.7])b.beam(offset(dock,x,3.64,-6),offset(dock,x,.98,-6),.036,.036,tracks.rope);
    for(let i=0;i<6;i++)b.rock(offset(dock,3.6+(i%2)*.5,.10+i*.14,i*.78-1),[.83,.91,.82],tracks.ore,i);
  }
  b.done();lampHalos(group);group.userData.rockHue=rockHue;return group;
}
