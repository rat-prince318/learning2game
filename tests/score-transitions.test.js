import test from 'node:test';
import assert from 'node:assert/strict';
import {createScore} from '../public/rpg/chronicle/score.js';
const turn=()=>new Promise(resolve=>setImmediate(resolve));

test('rapid scene changes release downloads and crossfade on callback-only WebKit',async t=>{
  const events=new Map(),requests=[],voices=[];
  const document={hidden:false,documentElement:{dataset:{}},addEventListener(k,fn){events.set(k,fn);}};
  class Context{
    constructor(){this.currentTime=0;this.state='running';}
    resume(){this.state='running';return Promise.resolve();}
    suspend(){this.state='suspended';return Promise.resolve();}
    decodeAudioData(bytes,ok){ok(bytes);}
    createBufferSource(){const source={connect(){},disconnect(){},start(){},stop(n){this.stopped=n;}};voices.push(source);return source;}
    createGain(){return {connect(){},disconnect(){},gain:{cancelScheduledValues(){},setValueAtTime(){},linearRampToValueAtTime(){}}};}
  }
  const originalWindow=globalThis.window,originalDocument=globalThis.document;
  globalThis.window={webkitAudioContext:Context};globalThis.document=document;
  t.after(()=>{globalThis.window=originalWindow;globalThis.document=originalDocument;});
  t.mock.method(globalThis,'fetch',(url,{signal})=>new Promise((resolve,reject)=>{
    const key=url.pathname.split('/').pop();
    const file={key,signal,finish:()=>resolve({ok:true,arrayBuffer:async()=>key})};
    signal.addEventListener('abort',()=>reject(Error('aborted')),{once:true});requests.push(file);
  }));
  const music=createScore();music.setEnabled(true);
  events.get('pointerdown')();events.get('keydown')();assert.equal(requests.length,1);
  music.scene('s72');music.scene('s149');music.scene('b-sword');
  assert.deepEqual(requests.filter(r=>!r.signal.aborted).map(r=>r.key),['b-sword.mp3']);
  requests.at(-1).finish();await turn();assert.equal(document.documentElement.dataset.score,'b-sword');
  music.scene('cart');requests.at(-1).finish();await turn();
  assert.equal(document.documentElement.dataset.score,'cart');
  assert.ok(voices[0].stopped>0);assert.equal(voices.length,2);
  music.scene('b-dragon');document.hidden=true;events.get('visibilitychange')();
  assert.equal(requests.at(-1).signal.aborted,true);
  document.hidden=false;events.get('visibilitychange')();await turn();
  assert.equal(requests.at(-1).key,'b-dragon.mp3');assert.equal(requests.at(-1).signal.aborted,false);
  music.setEnabled(false);assert.ok(requests.at(-1).signal.aborted);
});
