// World units are metres. Positive route distance points down the mine (-Z).
export const GAUGE = 1.38;
export const WHEEL_RADIUS = .27;
export const AXLE_SPACING = 1.42;
export const forkAt = i => 105 + i * 125;
export const clamp = (x,lo=0,hi=1) => Math.max(lo,Math.min(hi,x));
export const ease = t => { t=clamp(t); return t*t*(3-2*t); };
export const mix = (a,b,t) => a+(b-a)*t;
export function laneCount(options){return Math.max(4,options);}
export function routeWith(history, index, lane, count=4) {
  return [...history.slice(0,index),{lane,count:laneCount(count)}];
}
function forkOffset(distance, index, chosen) {
  if(!chosen)return [0,0];
  const spread=(chosen.lane-(chosen.count-1)/2), d=distance-forkAt(index);
  if(d<=0)return [0,0];
  // The divergence has zero initial slope. Beyond the portal the path keeps
  // its displacement permanently, making the next fork part of THIS branch.
  const lateral=28*ease(d/42);
  const elevation=1.85*ease(d/48);
  return [spread*lateral,spread*elevation];
}
export function spine(d, history=[]) {
  const active=ease((d-15)/33);
  let x=active*(6*Math.sin((d-26)*.042)+2.6*Math.sin(d*.076));
  let y=active*(3.7*Math.sin((d-12)*.060)+1.3*Math.sin(d*.115));
  for(let i=0;i<history.length;i++){
    const [dx,dy]=forkOffset(d,i,history[i]);x+=dx;y+=dy;
  }
  return [x,y,-d];
}
const unit = a => {const n=Math.hypot(...a);return a.map(v=>v/n);};
const cross = (a,b) => [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
export function frameAt(d,history) {
  const p=spine(d,history), a=spine(d-.16,history), b=spine(d+.16,history);
  const f=unit(b.map((v,i)=>v-a[i]));
  const raw=unit([-f[2],0,f[0]]);
  const up=cross(raw,f);
  const bank=clamp((a[0]+b[0]-2*p[0])/.0256*1.9,-.18,.18);
  const right=raw.map((v,i)=>v*Math.cos(bank)+up[i]*Math.sin(bank));
  return {p,f,right,up:cross(right,f)};
}
export function offset(frame,x,y=0,z=0) {
  return frame.p.map((v,i)=>v+frame.right[i]*x+frame.up[i]*y+frame.f[i]*z);
}
export function wheelPoints(distance,history) {
  return [-AXLE_SPACING/2, AXLE_SPACING/2].map(delta=>{
    const frame=frameAt(distance+delta,history);
    return [{...frame,contact:offset(frame,-GAUGE/2),center:offset(frame,-GAUGE/2,WHEEL_RADIUS)},
            {...frame,contact:offset(frame,GAUGE/2),center:offset(frame,GAUGE/2,WHEEL_RADIUS)}];
  });
}
export function noise(i,s=0){const n=Math.sin(i*127.1+s*91.7)*43758.5453;return n-Math.floor(n);}
