import {studyMarkup} from '../../js/study.js';
import {createRailRide} from './rail-ride.js';
import {forkAt} from './rail-path.js';
import {holdLakeShot} from './mine-stage.js';
import {createRailAudio} from './mine-audio.js';

const FORKS=5, SECONDS=15;
const text={
  zh:{title:'赤铆矿道',pause:'暂停',resume:'继续行车',leave:'离开矿道',sound:'音效',motion:'镜头',on:'开',off:'关',gentle:'平稳',full:'动态',fork:'岔道',choose:'选择轨道',seconds:'秒',boarding:'登上矿车',launch:'后山出口',revive:'复活，回到岔道',timeout:'岔道已过，矿车冲出了断轨。',wrong:'这条岔路的铁轨断了。',grade:'正在确认道岔',retry:'重新校验',network:'发车信号中断了，你的选择已经保留。',paused:'行车暂停',empty:'这趟矿车缺少可用的题目。',switch:'道岔已接通'},
  en:{title:'Rivet Mine',pause:'Pause',resume:'Continue ride',leave:'Leave mine',sound:'Sound',motion:'Camera',on:'on',off:'off',gentle:'steady',full:'dynamic',fork:'Junction',choose:'Choose a track',seconds:'s',boarding:'All aboard',launch:'The mountain exit',revive:'Revive at this junction',timeout:'The cart rolled past the switch and off the broken rail.',wrong:'The rails gave out on this branch.',grade:'Checking the switch',retry:'Retry check',network:'The signal was lost. Your choice is saved.',paused:'Ride paused',empty:'This ride needs a question with answer choices.',switch:'Track switched'},
};
const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
const step=(t)=>{t=clamp(t,0,1);return t*t*(3-2*t);};
function promptKey(q){
  if(q.id!=null)return String(q.id);
  let h=2166136261;
  for(const c of [q.prompt,...q.options].join('\u001f')) h=Math.imul(h^c.charCodeAt(0),16777619);
  return h.toString(36);
}
function makeDeck(questions,previous,hasGrader){
  const pool=new Map();
  for(const q of questions??[]){
    if(typeof q?.prompt!=='string'||!q.prompt.trim()||!Array.isArray(q.options)||q.options.length<2||
       q.options.some(option=>typeof option!=='string'||!option.trim())||
       (!hasGrader && (!Number.isInteger(q.answer)||q.answer<0||q.answer>=q.options.length)))continue;
    pool.set(promptKey(q),q);
  }
  if(!pool.size)return [];
  if(Array.isArray(previous)&&previous.length===FORKS&&previous.every(key=>pool.has(key)))return previous.map(key=>pool.get(key));
  const deck=[...pool.values()];
  for(let i=deck.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[deck[i],deck[j]]=[deck[j],deck[i]];}
  return Array.from({length:FORKS},(_,i)=>deck[i%deck.length]);
}
function element(tag,cls,label){
  const node=document.createElement(tag);if(cls)node.className=cls;if(label!=null)node.textContent=label;return node;
}
function button(cls,label,act){
  const node=element('button',cls,label);node.type='button';node.addEventListener('click',act);return node;
}
function linkStyles(){
  if(document.querySelector('link[data-mine-cart]'))return;
  const link=document.createElement('link');link.rel='stylesheet';link.href=new URL('./minecart.css',import.meta.url).href;
  link.dataset.mineCart='';document.head.append(link);
}
function pref(key){
  try{return localStorage.getItem('edugame.mine.'+key);}catch{return null;}
}
function savePref(key,value){
  try{localStorage.setItem('edugame.mine.'+key,value);}catch{}
}

/** Mount one self-contained five-junction ride. The caller owns the host and the save slot. */
export function mountMinecart(host,{questions,lang='zh',grade,onWin,onExit,resume,onSave}={}) {
  linkStyles();
  const t=text[String(lang).toLowerCase().startsWith('en')?'en':'zh'];
  const saved=resume?.version===1?resume:{};
  const deck=makeDeck(questions,saved.deck,typeof grade==='function');
  const rm=matchMedia('(prefers-reduced-motion: reduce)');
  let reduced=pref('motion')==null?rm.matches:pref('motion')==='steady';
  let muted=pref('sound')==='off', paused=false, hidden=document.hidden, disposed=false, winCalled=false;
  let pending=false, message='', frame=0, previousTime=0, lastSecond=SECONDS;
  let reason=saved.reason==='timeout'?'timeout':'wrong', explanation=String(saved.explanation??'');
  let switchSound=false, impactSound=false, splashSound=false;
  let index=clamp(Math.floor(Number(saved.index)||0),0,FORKS-1);
  const restored=deck.length&&Array.isArray(saved.deck)&&deck.every((q,i)=>promptKey(q)===saved.deck[i]);
  if(!restored)index=0;
  let phase=!deck.length?'empty':restored?(['wasted','question','launch','ride'].includes(saved.phase)?saved.phase:'ride'):'boarding';
  let distance=index*125+8, fork=forkAt(index), clock=0, speed=0, elapsed=0;
  if(phase==='question'||phase==='wasted')distance=fork-5;
  let remaining=phase==='question'?clamp(Number.isFinite(saved.remaining)?saved.remaining:SECONDS,0,SECONDS):SECONDS;
  let selected=phase==='question'&&Number.isInteger(saved.selection)&&saved.selection>=0&&saved.selection<deck[index].options.length?saved.selection:null;
  if(selected!==null)message='network';
  const history=Array.from({length:index},(_,i)=>{
    const count=Math.max(4,deck[i]?.options.length||4),lane=saved.track?.[i]?.lane;
    return {count,lane:Number.isInteger(lane)&&lane>=0&&lane<count?lane:Math.floor((count-1)/2)};
  });
  let failureStart=distance;
  let chosenLane=phase==='wasted'&&Number.isInteger(saved.failedLane)?saved.failedLane:null;
  const audio=createRailAudio();
  if(muted)audio.mute(true);
  else if(!hidden&&navigator.userActivation?.hasBeenActive)audio.unlock();
  const root=element('section','mine-run');
  root.setAttribute('aria-label',t.title);root.tabIndex=-1;root.dataset.phase=phase;
  const canvas=element('canvas','mine-film');canvas.setAttribute('aria-hidden','true');
  const glass=element('div','mine-glass'),hud=element('div','mine-hud'),loc=element('div','mine-location');
  const locName=element('strong','',t.title), milestones=element('div','mine-milestones');milestones.setAttribute('role','img');loc.append(locName,milestones);
  for(let i=0;i<FORKS;i++)milestones.append(element('i'));
  const tools=element('div','mine-tools');
  const soundBtn=button('', '',()=>{muted=!muted;audio.mute(muted);savePref('sound',muted?'off':'on');updateTools();});
  const motionBtn=button('', '',()=>{reduced=!reduced;savePref('motion',reduced?'steady':'dynamic');updateTools();});
  const pauseBtn=button('',t.pause,()=>setPause(true));tools.append(soundBtn,motionBtn,pauseBtn);hud.append(loc,tools);
  const speedHud=element('div','mine-speed'),speedValue=element('b','','0');speedHud.append(speedValue,element('span','','km/h'));
  const panel=element('section','mine-question'),barRow=element('div','mine-qhead'),forkLabel=element('span'),timerBar=element('span','mine-timer-track'),meter=element('i'),secondsLabel=element('span','mine-seconds');
  timerBar.append(meter);barRow.append(forkLabel,timerBar,secondsLabel);
  const prompt=element('div','mine-prompt'), choices=element('div','mine-choices'),status=element('p','mine-message');
  status.setAttribute('role','status');
  panel.append(barRow,prompt,choices,status);
  const subtitle=element('div','mine-subtitle'),overlay=element('div','mine-overlay'),live=element('div','mine-live');
  live.setAttribute('aria-live','polite');root.append(canvas,glass,hud,speedHud,panel,subtitle,overlay,live);host.append(root);
  const film=createRailRide(canvas);
  const resize=()=>{
    const box=root.getBoundingClientRect();film.resize(box.width,box.height);
  };
  const observer=new ResizeObserver(resize);observer.observe(root);resize();
  function snapshot() {
    let checkpoint=phase,at=index;
    if(phase==='boarding')checkpoint='ride';
    if(phase==='approach')checkpoint='question';
    if(phase==='fall')checkpoint='wasted';
    if(phase==='boost'){at=Math.min(FORKS-1,index+1);checkpoint=index===FORKS-1?'launch':'ride';}
    return {version:1,deck:deck.map(promptKey),index:at,phase:checkpoint,remaining:phase==='question'?remaining:SECONDS,
      track:history.slice(0,checkpoint==='launch'?FORKS:at),failedLane:checkpoint==='wasted'?chosenLane:null,
      selection:phase==='question'?selected:null,reason,explanation:checkpoint==='wasted'?explanation:''};
  }
  function persist(){if(deck.length && !disposed && !winCalled)onSave?.(snapshot());}
  function updateTools(){
    soundBtn.textContent=t.sound+' '+(muted?t.off:t.on);soundBtn.setAttribute('aria-pressed',String(!muted));
    motionBtn.textContent=t.motion+' '+(reduced?t.gentle:t.full);motionBtn.setAttribute('aria-pressed',String(reduced));
    pauseBtn.hidden=phase==='wasted'||phase==='empty';
  }
  function leave(){persist();onExit?.();}
  function setPause(value){
    if(disposed||paused===value)return;
    paused=value;previousTime=0;audio.pause(paused||hidden);
    updateOverlay();if(!paused&&phase==='question'&&selected===null)choices.firstElementChild?.focus({preventScroll:true});
    persist();
  }
  function updateOverlay(){
    overlay.replaceChildren();overlay.className='mine-overlay';
    const showing=paused||phase==='empty'||phase==='wasted';
    overlay.hidden=!showing;
    if(!showing)return;
    const card=element('div','mine-card'),actions=element('div','mine-actions');
    if(paused){card.append(element('h2','',t.paused));actions.append(button('mine-primary',t.resume,()=>setPause(false)));}
    else if(phase==='empty')card.append(element('h2','',t.empty));
    else {
      overlay.classList.add('mine-death');
      const title=element('h2','','WASTED');
      card.append(title,element('p','',t[reason]));
      if(explanation){const copy=element('p','mine-explanation');copy.innerHTML=studyMarkup(explanation);card.append(copy);}
      actions.append(button('mine-primary',t.revive,()=>{audio.unlock();distance=fork-5;remaining=SECONDS;selected=null;chosenLane=null;message='';setPhase('question');}));
    }
    actions.append(button('mine-secondary',t.leave,leave));
    card.append(actions);overlay.append(card);actions.firstElementChild?.focus({preventScroll:true});
  }
  function showQuestion(){
    const current=deck[index];forkLabel.textContent=t.fork+' '+(index+1)+' / '+FORKS;
    prompt.innerHTML=studyMarkup(current.prompt);
    choices.replaceChildren();
    current.options.forEach((option,i)=>{
      const answer=button('mine-choice','',()=>submit(i));
      answer.setAttribute('aria-label',String.fromCharCode(65+i)+' '+option);answer.dataset.choice=String(i);
      const value=element('span');value.innerHTML=studyMarkup(option);answer.append(element('b','',String.fromCharCode(65+i)),value);
      choices.append(answer);
    });
    updateGrade();updateTimer();live.textContent=forkLabel.textContent+'。'+current.prompt;
    if(selected===null)choices.firstElementChild?.focus({preventScroll:true});
  }
  function updateGrade(){
    for(const [i,node] of [...choices.children].entries()){node.disabled=selected!==null;node.classList.toggle('selected',i===selected);}
    status.replaceChildren();status.hidden=!pending&&!message;
    if(pending)status.textContent=t.grade;
    else if(message==='network'){
      status.append(element('span','',t.network+' '),button('mine-secondary',t.retry,()=>submit(selected,true)));
    }
  }
  function setPhase(next){
    phase=next;elapsed=0;switchSound=false;impactSound=false;splashSound=false;
    root.dataset.phase=phase;
    panel.hidden=phase!=='question';speedHud.hidden=!['ride','approach','boost'].includes(phase);
    subtitle.hidden=!['boarding','launch','boost'].includes(phase);
    subtitle.textContent=phase==='boarding'?t.boarding:phase==='launch'?t.launch:phase==='boost'?t.switch:'';
    for(let i=0;i<milestones.children.length;i++)milestones.children[i].className=(i<index||phase==='launch'||(phase==='boost'&&i===index))?'done':i===index?'current':'';
    milestones.setAttribute('aria-label',t.fork+' '+(index+1)+' / '+FORKS);
    if(phase==='question'){speed=.32;showQuestion();audio.cue('fork');}
    if(phase==='boost'){audio.cue('switch');live.textContent=t.switch;}
    if(phase==='fall'){speed=0;audio.cue('fall');live.textContent=t[reason];}
    if(phase==='launch'){speed=0;audio.cue('launch');}
    updateTools();updateOverlay();persist();
  }
  function fail(why,detail=''){
    reason=why;explanation=detail;pending=false;message='';failureStart=distance;
    chosenLane=selected??Math.floor((deck[index].options.length-1)/2);setPhase('fall');
  }
  async function submit(choice,retry=false) {
    if(disposed||paused||hidden||phase!=='question'||pending||!Number.isInteger(choice)||
      (!retry&&selected!==null)||(retry&&(message!=='network'||selected!==choice)))return;
    audio.unlock();
    selected=choice;message='';pending=true;updateGrade();persist();
    const current=deck[index];
    try{
      const result=typeof grade==='function'?await grade(current,choice):{correct:choice===current.answer,explanation:current.explanation};
      if(disposed||phase!=='question')return;
      if(typeof result?.correct!=='boolean')throw Error('Invalid grade');
      pending=false;
      if(result.correct){
        chosenLane=choice;history[index]={lane:choice,count:Math.max(4,current.options.length)};setPhase('boost');
      }
      else fail('wrong',String(result.explanation??current.explanation??''));
    }catch{
      if(disposed)return;
      pending=false;message='network';updateGrade();persist();
    }
  }
  function updateTimer(){
    const sec=Math.ceil(Math.max(0,remaining));
    if(lastSecond!==sec && sec>0 && sec<=3)audio.cue('tick');
    lastSecond=sec;secondsLabel.textContent=sec+' '+t.seconds;meter.style.transform='scaleX('+clamp(remaining/SECONDS,0,1)+')';
    panel.classList.toggle('hurry',sec<=4);
  }
  function tick(dt){
    clock+=dt;elapsed+=dt;
    if(phase==='boarding'){
      if(elapsed>.9&&!switchSound){switchSound=true;audio.cue('board');}
      if(elapsed>=3.02)setPhase('ride');
    }else if(phase==='ride'){
      speed=17+2.8*Math.sin(distance*.028);
      distance+=speed*dt;
      if(distance>=fork-30){distance=fork-30;setPhase('approach');}
    }else if(phase==='approach'){
      const u=clamp(elapsed/2.75,0,1);
      speed=.32+17*(1-step(u));distance=fork-30+25*(1-(1-u)*(1-u));
      if(u>=1){remaining=SECONDS;selected=null;message='';setPhase('question');}
    }else if(phase==='question'){
      if(!pending && !message){
        remaining=Math.max(0,remaining-dt);const before=lastSecond;updateTimer();
        if(remaining<=0)fail('timeout');
        else if(lastSecond!==before&&lastSecond%3===0)persist();
      }
    }else if(phase==='boost'){
      speed=3+21*step(elapsed/1.4);distance+=speed*dt;
      if(elapsed>=2.05){
        if(index===FORKS-1)setPhase('launch');
        else{index++;fork=forkAt(index);selected=null;chosenLane=null;remaining=SECONDS;setPhase('ride');}
      }
    }else if(phase==='fall'){
      if(elapsed>=1.65&&!impactSound){impactSound=true;audio.cue('impact');}
      if(elapsed>=2.35)setPhase('wasted');
    }else if(phase==='launch'){
      if(elapsed>=2.25&&!splashSound){splashSound=true;audio.cue('splash');}
      if(elapsed>=4.35 && !winCalled){winCalled=true;holdLakeShot(film.capture());onWin?.();}
    }
    audio.roll(['ride','approach','question','boost'].includes(phase)?speed:0,dt);
    if(!speedHud.hidden)speedValue.textContent=String(Math.round(speed*3.6));
  }
  function draw(){
    film.render({distance,index,count:deck[index]?.options.length??4,lastCount:deck[index-1]?.options.length,speed,phase,elapsed,clock,
      lane:chosenLane,history,failureStart,reduced});
  }
  function animate(now){
    if(disposed)return;
    const dt=previousTime?Math.max(0,(now-previousTime)/1000):0;previousTime=now;
    if(!paused&&!hidden){
      // Choices use real elapsed foreground time; ride animation is capped after a stalled frame.
      tick(phase==='question'?dt:Math.min(dt,.16));
      if(disposed)return;
      draw();
    }
    frame=requestAnimationFrame(animate);
  }
  function visibility(){hidden=document.hidden;previousTime=0;audio.pause(paused||hidden);if(hidden)persist();}
  function keys(e){
    if(disposed||!root.isConnected||e.defaultPrevented||e.repeat||e.altKey||e.ctrlKey||e.metaKey||
      (e.target!==document.body&&!root.contains(e.target)))return;
    if(e.key==='Escape'){e.preventDefault();e.stopPropagation();if(phase!=='wasted'&&phase!=='empty')setPause(!paused);return;}
    if(paused||phase!=='question'||pending||selected!==null)return;
    const n=/^[1-9]$/.test(e.key)?Number(e.key)-1:/^[a-f]$/i.test(e.key)?e.key.toUpperCase().charCodeAt(0)-65:-1;
    if(n>=0&&n<deck[index].options.length){e.preventDefault();e.stopPropagation();submit(n);}
  }
  const unlock=()=>audio.unlock();
  const systemMotion=()=>{if(pref('motion')===null){reduced=rm.matches;updateTools();}};
  root.addEventListener('pointerdown',unlock,{passive:true});
  root.addEventListener('keydown',unlock);
  document.addEventListener('visibilitychange',visibility);
  window.addEventListener('pagehide',persist);
  document.addEventListener('keydown',keys,true);
  rm.addEventListener('change',systemMotion);
  setPhase(phase);draw();frame=requestAnimationFrame(animate);
  return ()=>{
    if(disposed)return;persist();disposed=true;
    cancelAnimationFrame(frame);observer.disconnect();audio.dispose();film.dispose();
    document.removeEventListener('visibilitychange',visibility);window.removeEventListener('pagehide',persist);
    document.removeEventListener('keydown',keys,true);rm.removeEventListener('change',systemMotion);root.remove();
  };
}
