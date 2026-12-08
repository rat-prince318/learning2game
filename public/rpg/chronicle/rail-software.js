import * as T from '../noesis/vendor/three.module.min.js';

// A small z-sorted projection of the same three-dimensional scene for browsers
// that disable WebGL. The rail mesh, axle positions and rigid bodies are shared.
export function softwareRail(canvas){
  const c=canvas.getContext('2d',{alpha:false}), view=new T.Matrix4(),m=new T.Matrix4(),local=new T.Matrix4(),world=new T.Matrix4();
  const normal=new T.Vector3(),cross=new T.Vector3(),l=new T.Vector3(-.35,.78,.35).normalize(),col=new T.Color(),q=new T.Vector3();
  const cache=new Map(),position=new T.Vector3(),scale=new T.Vector3(),faces=[];
  function geometry(g){
    if(cache.has(g))return cache.get(g);
    const p=g.attributes.position, vertices=Array.from({length:p.count},(_,i)=>new T.Vector3().fromBufferAttribute(p,i));
    const faces=[];
    const n=g.index?.count??p.count;
    for(let i=0;i<n;i+=3)faces.push(g.index?[g.index.getX(i),g.index.getX(i+1),g.index.getX(i+2)]:[i,i+1,i+2]);
    const out={vertices,faces};cache.set(g,out);return out;
  }
  function triangles(obj,transform,cam,near,far){
    position.setFromMatrixPosition(transform).applyMatrix4(cam.matrixWorldInverse);const depth=-position.z;
    scale.setFromMatrixScale(transform);
    const r=(obj.geometry.boundingSphere?.radius??3)*Math.max(scale.x,scale.y,scale.z);
    if(depth+r<near||depth-r>far||Math.abs(position.x)>Math.max(3,depth)*cam.aspect*1.5+r||Math.abs(position.y)>Math.max(3,depth)*1.4+r)return;
    const g=geometry(obj.geometry);
    const vp=m.multiplyMatrices(view,transform);
    const points=g.vertices.map(v=>v.clone().applyMatrix4(vp));
    const normalMat=new T.Matrix3().getNormalMatrix(transform);
    for(const [a,b,d] of g.faces){
      const pa=points[a],pb=points[b],pc=points[d];
      if(Math.min(pa.z,pb.z,pc.z)<-1||Math.max(pa.z,pb.z,pc.z)>1||[pa,pb,pc].every(p=>p.x>1.02)||[pa,pb,pc].every(p=>p.x< -1.02)||[pa,pb,pc].every(p=>p.y>1.02)||[pa,pb,pc].every(p=>p.y< -1.02))continue;
      const winding=(pb.x-pa.x)*(pc.y-pa.y)-(pb.y-pa.y)*(pc.x-pa.x);
      if(Math.abs(winding)<.000003 || (winding<0&&obj.material.side!==T.DoubleSide))continue;
      normal.subVectors(g.vertices[b],g.vertices[a]);cross.subVectors(g.vertices[d],g.vertices[a]);normal.cross(cross).applyMatrix3(normalMat).normalize();
      const shade=obj.material.isMeshBasicMaterial?1.0:.58+Math.max(0,normal.dot(l))*.62;
      col.copy(obj.material.color).multiplyScalar(shade);
      faces.push([pa,pb,pc,(pa.z+pb.z+pc.z)/3,'#'+col.getHexString()]);
    }
  }
  return {render(scene,cam){
    if(!c)return;
    const w=canvas.width,h=canvas.height;
    c.fillStyle='#'+scene.background.getHexString();c.fillRect(0,0,w,h);faces.length=0;
    scene.updateMatrixWorld();cam.updateMatrixWorld();view.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse);
    const labels=[];
    scene.traverseVisible(obj=>{
      if(!obj.isMesh||!obj.geometry.attributes.position)return;
      if(obj.userData.railLabel){
        q.setFromMatrixPosition(obj.matrixWorld).project(cam);
        if(q.z>0&&q.z<1)labels.push([q.x,q.y,q.z,obj.userData.railLabel]);
      }
      if(obj.isInstancedMesh){for(let i=0;i<obj.count;i++){
        obj.getMatrixAt(i,local);world.multiplyMatrices(obj.matrixWorld,local);triangles(obj,world,cam,.12,84);
      }}else triangles(obj,obj.matrixWorld,cam,.12,95);
    });
    faces.sort((a,b)=>b[3]-a[3]);
    for(const [a,b,e,,color] of faces){c.fillStyle=color;c.beginPath();c.moveTo((a.x+1)*w*.5,(1-a.y)*h*.5);c.lineTo((b.x+1)*w*.5,(1-b.y)*h*.5);c.lineTo((e.x+1)*w*.5,(1-e.y)*h*.5);c.fill();}
    for(const [x,y,z,char] of labels){c.font='bold '+Math.max(11,Math.min(35,(1-z)*h*4))+'px Georgia';c.textAlign='center';c.textBaseline='middle';c.fillStyle='#ffe5a5';c.fillText(char,(x+1)*w*.5,(1-y)*h*.5);}
  },dispose(){cache.clear();}};
}
