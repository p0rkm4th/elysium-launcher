const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),crypto=require('node:crypto');
const dir=path.join(__dirname,'../Elysium/Results');
const load=n=>fs.readFileSync(path.join(dir,n),'utf8');
function worker(){
 let handle,registered=[];
 const local={},session={};
 const store=data=>({get:async k=>({[k]:structuredClone(data[k])}),set:async x=>Object.assign(data,structuredClone(x)),remove:async k=>delete data[k]});
 const chrome={storage:{local:{...store(local),setAccessLevel:async()=>{}},session:store(session)},tabs:{onRemoved:{addListener(){}}},permissions:{contains:async()=>true},scripting:{getRegisteredContentScripts:async ({ids})=>registered.filter(x=>ids.includes(x.id)),registerContentScripts:async xs=>registered.push(...xs),unregisterContentScripts:async()=>{},updateContentScripts:async()=>{}},runtime:{id:'fixture',getURL:name=>'chrome-extension://fixture/'+name,onMessage:{addListener:f=>handle=f}}};
 const context=vm.createContext({URL,URLSearchParams,crypto:crypto.webcrypto,chrome,importScripts:n=>vm.runInContext(load(n),context)});
 vm.runInContext(load('helper.js'),context);
 return (msg,url='chrome-extension://fixture/history.html',frameId=0)=>new Promise(resolve=>{
  if(handle(msg,{id:'fixture',url,frameId},resolve)!==true)queueMicrotask(()=>resolve(undefined));
 });
}
async function player(send,url,{title='Fixture Show',meta='',seconds=80,hidden=false,muted=false,duration=2200,seek=false}={}){
 const listeners={};let t=0;
 const document={title,hidden,addEventListener:(n,f)=>listeners[n]=f,querySelector:()=>null};
 class HTMLVideoElement{constructor(){Object.assign(this,{duration,paused:false,seeking:false,muted,volume:muted?0:1,currentTime:0})}getClientRects(){return [{width:820,height:470}]}}
 const pending=[];
 const context=vm.createContext({document,HTMLVideoElement,URL,URLSearchParams,location:new URL(url),navigator:{mediaSession:{metadata:{title:meta}}},performance:{now:()=>t},chrome:{runtime:{sendMessage:m=>{const p=send(m,url);pending.push(p);return p}}}});
 vm.runInContext(load('history-core.js'),context);vm.runInContext(load('netflix-history.js'),context);
 const video=new HTMLVideoElement();
 for(let i=0;i<seconds*4;i++){
  t+=250;video.currentTime+=seek?20:.25;listeners.timeupdate({target:video});
  await Promise.all(pending.splice(0));await Promise.resolve();
 }
 await Promise.all(pending.splice(0));
}
(async()=>{
 const send=worker(),n='https://www.netflix.com/watch/12345';
 await send({type:'history:settings',enabled:true,netflix:true,hulu:true,prime:true});
 const state=()=>send({type:'history:read'});
 await player(send,n,{seconds:23});assert.equal((await state()).events.length,0);assert.equal((await state()).signals.netflix,'counting');
 await player(send,n,{hidden:true});assert.equal((await state()).signals.netflix,'not-visible');
 await player(send,n,{title:'Netflix'});assert.equal((await state()).signals.netflix,'no-title');
 await player(send,n,{duration:100});assert.equal((await state()).signals.netflix,'too-short');
 await player(send,n,{seek:true});assert.equal((await state()).events.length,0);
 await player(send,n+'?bad_token=ignored',{title:'Fixture Movie | Netflix',muted:true});let r=await state();
 assert.equal(r.events.length,1);assert.equal(r.events[0].title,'Fixture Movie');assert.equal(r.events[0].url,n);assert.equal(r.signals.netflix,'saved');
 await player(send,'https://www.hulu.com/watch/abcdef12-1234-abcd-1234-1234567890ef',{title:'Watch Fixture Episode Streaming Online | Hulu'});
 await player(send,'https://www.amazon.com/gp/video/detail/B09H1STR92',{meta:'Fixture Prime Episode'});
 assert.equal((await state()).events.length,3);
 assert.equal((await send({type:'history:manual',title:'A film',url:'https://www.netflix.com/browse'})).ok,false);
 assert.equal((await send({type:'history:manual',title:'A film',url:'https://www.disneyplus.com/browse/entity-test?token=not_saved'})).events[0].source,'manual');
 assert.equal(await send({type:'history:manual',title:'Pretend',url:n},n),undefined);
 assert.equal(await send({type:'history:record',kind:'watch',title:'Wrong page',url:n},'https://www.netflix.com/watch/55555'),undefined);
 assert.equal(await send({type:'history:read'},n),undefined);
 console.log('PASS: real worker + playback.js fixtures: threshold, quiet playback, pause/visibility, no title, URL binding, manual fallback');
})().catch(e=>{console.error(e);process.exitCode=1});
