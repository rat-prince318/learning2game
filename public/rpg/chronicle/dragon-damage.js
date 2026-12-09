/* Coordinates are percentages of each original painted keyframe. The wing triangles
   register the outer claw, inner membrane and wrist. Chest axes follow the sternum. */
const throne = {
  crown: [34,-2,16,17], horn: [52,-2,15,18],
  left: [[3,96],[40,57],[26,14]], right: [[97,96],[60,57],[74,14]],
  leftOutline:'M 0 94 L 1 54 8 33 24 10 32 10 34 33 42 42 40 57 31 62 21 74 13 82 4 99 Z',
  rightOutline:'M 100 94 L 99 54 92 33 76 10 68 10 66 33 58 42 60 57 69 62 79 74 87 82 96 99 Z',
  chest: [[50,38],[7,0],[0,41]],
};
const rig = {
  boss: throne, torso: throne, 'wing-left': throne, 'wing-right': throne,
  coil: {crown:[27,10,22,19],horn:[52,10,18,19],
    left:[[7,90],[39,61],[42,2]], right:[[92,91],[62,61],[56,2]],
    leftOutline:'M 1 94 L 0 40 39 0 45 0 33 25 40 59 30 63 21 76 13 77 11 92 Z',
    rightOutline:'M 99 94 L 100 40 61 0 55 0 67 25 60 59 70 63 79 76 87 77 89 92 Z',
    chest:[[50,44],[8,0],[0,42]]},
  bank: {crown:[22,19,15,17],horn:[38,20,13,15],
    left:[[9,51],[33,46],[10,17]], right:[[97,40],[50,49],[92,2]],
    leftOutline:'M 0 17 L 11 12 24 18 33 42 32 51 0 56 Z',
    rightOutline:'M 49 46 L 54 17 89 0 100 0 100 47 85 55 59 56 Z',
    chest:[[41,42],[5,-3],[13,18]]},
  strike: {crown:[29,2,23,21],horn:[58,2,20,20],
    left:[[10,44],[36,42],[6,1]], right:[[98,35],[73,42],[93,1]],
    leftOutline:'M 0 0 L 24 0 26 21 36 40 29 42 5 48 0 44 Z',
    rightOutline:'M 100 0 L 81 0 78 22 71 39 76 43 97 43 100 37 Z',
    chest:[[48,47],[9,-2],[-1,24]]},
  land: {crown:[0,6,20,22],horn:[21,6,15,16],
    rightOutline:'M 36 0 L 100 0 100 79 94 70 86 57 83 56 81 66 79 62 69 52 65 49 59 51 57 45 53 42 48 36 43 25 Z',
    right:[[99,76],[55,49],[40,6]], chest:[[32,37],[7,-1],[9,29]]},
};

// Each cut includes a dark char line, an exposed edge and a knockout. Everything
// outside the source silhouette remains transparent, including the rim of a torn wing.
function tear(c, outline, lip, edgeWidth, light) {
  const hole=new Path2D(outline), edge=new Path2D(lip);
  c.save(); c.lineJoin='round'; c.lineCap='round';
  c.globalCompositeOperation='source-atop';
  c.strokeStyle='#201326';c.lineWidth=edgeWidth*2.8;c.stroke(edge);
  c.strokeStyle=light;c.lineWidth=edgeWidth;c.stroke(edge);
  c.globalCompositeOperation='destination-out';c.fill(hole);
  c.restore();
}
function wingCuts(c, axes, outline, severity, farWing) {
  if(!axes) return;
  const [a,b,wrist]=axes;
  c.save();
  c.clip(new Path2D(outline));
  c.transform(b[0]-a[0],b[1]-a[1],wrist[0]-a[0],wrist[1]-a[1],a[0],a[1]);
  const gash='M .04 -.14 L .12 .14 .17 .20 .17 .33 .21 .30 .22 .45 .26 .44 .30 .60 .344 .63 .314 .47 .353 .45 .327 .31 .395 .35 .370 .23 .425 .22 .409 .13 .495 .11 .46 -.14';
  const puncture='M .45 .31 L .476 .387 .486 .354 .52 .43 .51 .33 .535 .304 .50 .31 .48 .26 Z';
  if(!farWing || severity===4) tear(c,gash+' Z',gash,.012,'#da935e');
  if(severity>=3 || farWing) tear(c,puncture,puncture,.008,'#d79a82');
  if(severity===4){
    const bite='M .47 -.22 L .5 .10 .55 .23 .569 .185 .595 .325 .633 .37 .61 .24 .655 .25 .64 .16 .716 .19 .70 .105 .807 .06 .88 -.18';
    tear(c,bite+' Z',bite,.015,'#e5a277');
    const tip='M -.30 -.22 L -.2 .28 .008 .25 .047 .21 .04 .16 .087 .16 .10 .112 .168 .116 .15 -.21';
    tear(c,tip+' Z',tip,.016,'#c28b72');
    if(farWing){
      const stump='M .46 -.4 L .44 .03 .37 .12 .385 .195 .30 .18 .31 .31 .24 .28 .25 .35 .18 .34 .19 .43 .114 .47 .153 .505 .09 .50 .10 .57 .033 .58 .045 .63 -.12 .67 -.6 .73';
      tear(c,stump+' L -.9 -.65 Z',stump,.019,'#c19980');
    }
  }
  c.restore();
}
function brokenHorn(c, box, opposite) {
  c.save();c.translate(box[0],box[1]);c.scale(box[2],box[3]);
  if(opposite){c.translate(1,0);c.scale(-1,1);}
  // Sever the two upper tines at their narrow stems. The valleys between the
  // antlers show the rear wing on the landing and coiled keyframes.
  const outer='M .253 .44 L .325 .40 .352 .432 .412 .369 .465 .402';
  const inner='M .427 .548 L .498 .52 .523 .55 .602 .46 .667 .477';
  tear(c,outer+' L .59 -.10 .371 -.10 .275 .15 .243 .27 Z',outer,.027,'#f9cfa8');
  tear(c,inner+' L .974 .025 .972 -.1 .711 -.1 .526 .164 .455 .31 Z',inner,.026,'#f9cfa8');
  c.restore();
}
function pathStroke(c, path, width, color) {
  c.strokeStyle=color;c.lineWidth=width;c.stroke(path);
}
function splitScales(c, axes, severity) {
  const [o,x,y]=axes;
  c.save();
  c.transform(x[0],x[1],y[0],y[1],o[0],o[1]);
  c.globalCompositeOperation='source-atop';
  const heat=c.createRadialGradient(0,.51,.035,0,.51,.92);
  heat.addColorStop(0,severity===4?'#ff722aab':'#be591438');
  heat.addColorStop(.49,severity===4?'#aa3d285d':'#8c3f2222');
  heat.addColorStop(1,'#7b223000');c.fillStyle=heat;c.fillRect(-1.25,-.15,2.5,1.45);
  // Paint jagged opened plates, then the thin, bright seam on the torn face of each.
  const fissures=[
    'M -.91 .06 L -.58 .24 -.30 .27 -.41 .38 -.12 .43 -.24 .56 .07 .64 -.02 .74 .17 .96',
    'M -.30 .27 L -.10 .23 .14 .25 .32 .15 .57 .10',
    'M -.24 .56 L -.62 .51 -.71 .42 -.92 .38',
  ];
  if(severity===4)fissures.push(
    'M .96 .30 L .62 .40 .61 .48 .28 .51 .33 .59 .07 .64',
    'M -.02 .74 L -.35 .75 -.48 .85 -.73 .90',
    'M .61 .48 L .77 .55 .73 .62 .90 .72',
  );
  c.lineJoin='miter';c.lineCap='round';
  fissures.forEach((d,i)=>{
    const stroke=new Path2D(d),w=i===0?.103:.061;
    pathStroke(c,stroke,w*2.3,'#281726');
    pathStroke(c,stroke,w*1.45,'#8a3e37');
    pathStroke(c,stroke,w,severity===4?'#ff963c':'#d78b56');
    pathStroke(c,stroke,w*.35,severity===4?'#ffeab0':'#f9d297');
  });
  c.restore();
}

// One set of sprites is retained per arena. A health change swaps all poses together.
// Original art can finish loading after a restored fight has already started.
export function kingSprites(art) {
  let current=-1;
  const cache=new Map();
  return (key, severity)=>{
    const source=art[key];
    if(!severity || !source?.complete || !source.naturalWidth)return source;
    if(current!==severity){cache.clear();current=severity;}
    if(cache.has(key))return cache.get(key);
    const sprite=document.createElement('canvas');
    sprite.width=source.naturalWidth;sprite.height=source.naturalHeight;
    const c=sprite.getContext('2d');if(!c)return source;
    c.filter=['none','brightness(.95)','saturate(.81) brightness(.89)','saturate(.68) brightness(.86)','saturate(.54) brightness(.71)'][severity];
    c.drawImage(source,0,0);c.filter='none';
    c.scale(sprite.width/100,sprite.height/100);
    const shape=rig[key],isWing=key.startsWith('wing-');
    if(!isWing){
      brokenHorn(c,shape.crown,false);
      if(severity===4)brokenHorn(c,shape.horn,true);
      if(severity>=3)splitScales(c,shape.chest,severity);
    }
    if(severity>=2 && key!=='torso'){
      if(key!=='wing-right')wingCuts(c,shape.left,shape.leftOutline,severity,false);
      if(key!=='wing-left')wingCuts(c,shape.right,shape.rightOutline,severity,true);
    }
    cache.set(key,sprite);return sprite;
  };
}
