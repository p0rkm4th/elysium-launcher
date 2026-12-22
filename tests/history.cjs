const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),crypto=require('node:crypto');
const dir=path.join(__dirname,'../Elysium/Results');
const load=n=>fs.readFileSync(path.join(dir,n),'utf8');
function worker(){
 let handlers=[],registered=[],now=Date.now();
 const local={},session={};
 const store=data=>({get:async k=>({[k]:structuredClone(data[k])}),set:async x=>Object.assign(data,structuredClone(x)),remove:async k=>delete data[k]});
 const chrome={storage:{local:{...store(local),setAccessLevel:async()=>{}},session:store(session)},tabs:{onRemoved:{addListener(){}},onUpdated:{addListener(){}}},permissions:{contains:async()=>true},scripting:{getRegisteredContentScripts:async ({ids})=>registered.filter(x=>ids.includes(x.id)),registerContentScripts:async xs=>registered.push(...xs),unregisterContentScripts:async()=>{},updateContentScripts:async()=>{}},runtime:{id:'fixture',getURL:name=>'chrome-extension://fixture/'+name,onMessage:{addListener:f=>handlers.push(f)}}};
 const context=vm.createContext({URL,URLSearchParams,crypto:crypto.webcrypto,chrome,Date:class extends Date{static now(){return now}},importScripts:n=>vm.runInContext(load(n),context)});
 vm.runInContext(load('helper.js'),context);
 const send=(msg,url='chrome-extension://fixture/history.html',frameId=0)=>new Promise(resolve=>{
  if(!handlers.some(handle=>handle(msg,{id:'fixture',url,frameId},resolve)===true))queueMicrotask(()=>resolve(undefined));
 });
 send.advance=ms=>now+=ms;return send;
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
  t+=250;send.advance(250);video.currentTime+=seek?20:.25;listeners.timeupdate({target:video});
  await Promise.all(pending.splice(0));await Promise.resolve();
 }
 await Promise.all(pending.splice(0));
}
async function youtube(send,url,{seconds=125}={}){
 const listeners={};let t=0;
 const document={title:'Fixture YouTube - YouTube',hidden:false,addEventListener:(n,f)=>listeners[n]=f,querySelector:()=>({textContent:'Fixture YouTube'})};
 class HTMLVideoElement{constructor(){Object.assign(this,{duration:180,paused:false,seeking:false,currentTime:0})}getClientRects(){return [{}]}closest(s){return s==='#movie_player'?{}:null}}
 const pending=[];
 const context=vm.createContext({document,HTMLVideoElement,URL,URLSearchParams,location:new URL(url),performance:{now:()=>t},chrome:{runtime:{sendMessage:m=>{const p=send(m,url);pending.push(p);return p}}}});
 vm.runInContext(load('youtube-history.js'),context);
 const video=new HTMLVideoElement();
 for(let i=0;i<seconds*4;i++){
  t+=250;send.advance(250);video.currentTime+=.25;listeners.timeupdate({target:video});await Promise.all(pending.splice(0));await Promise.resolve();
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
 await player(send,n+'?bad_token=ignored',{title:'Fixture Movie | Netflix',muted:true,seconds:130});let r=await state();
 assert.equal(r.events.length,1);assert.equal(r.events[0].title,'Fixture Movie');assert.equal(r.events[0].url,n);assert.equal(r.signals.netflix,'saved');
 const first=r.events[0];assert.ok(first.progress.position>=100&&first.progress.position<=130);assert.equal(first.progress.duration,2200);assert.ok(first.progress.at>first.at);
 const checkpoint={type:'history:checkpoint',kind:'watch',url:n,eventId:first.id,position:200,duration:2200};
 send.advance(31000);
 assert.equal(await send(checkpoint,'https://www.netflix.com/watch/55555'),undefined);
 assert.equal(await send(checkpoint,n,1),undefined);
 assert.equal((await send({...checkpoint,position:3000},n)).ok,false);
 assert.equal((await send({...checkpoint,eventId:'bad'},n)).ok,false);
 assert.equal((await send(checkpoint,n)).ok,true);r=await state();assert.equal(r.events.length,1);assert.equal(r.events[0].progress.position,200);assert.equal(r.events[0].at,first.at);
 await send({type:'history:settings',enabled:false});send.advance(31000);
 assert.equal((await send({...checkpoint,position:300},n)).paused,true);
 r=await state();assert.equal(r.events[0].progress.position,200);
 await send({type:'history:settings',enabled:true});
 await player(send,'https://www.hulu.com/watch/abcdef12-1234-abcd-1234-1234567890ef',{title:'Watch Fixture Episode Streaming Online | Hulu'});
 await player(send,'https://www.amazon.com/gp/video/detail/B09H1STR92',{meta:'Fixture Prime Episode'});
 assert.equal((await state()).events.length,3);
 assert.equal((await send({type:'history:manual',title:'A film',url:'https://www.netflix.com/browse'})).ok,false);
 assert.equal((await send({type:'history:manual',title:'A film',url:'https://www.disneyplus.com/browse/entity-test?token=not_saved'})).events[0].source,'manual');
 assert.equal(await send({type:'history:manual',title:'Pretend',url:n},n),undefined);
 assert.equal(await send({type:'history:record',kind:'watch',title:'Wrong page',url:n},'https://www.netflix.com/watch/55555'),undefined);
 assert.equal(await send({type:'history:read'},n),undefined);
 const manual=(await state()).events.find(e=>e.source==='manual');assert.equal(manual.progress,undefined);
 await send({type:'history:settings',youtube:true});
 const yt='https://www.youtube.com/watch?v=1a2b3c4d5e6';
 await youtube(send,yt);
 const video=(await state()).events.find(e=>e.source==='youtube');
 assert.ok(video.progress.position>=100);assert.equal(video.progress.duration,180);
 const launch={type:'history:record',kind:'play',title:'Flashpoint Infinity',url:'elysium-flashpoint://play'};
 assert.equal((await send(launch)).ok,true);
 for(const url of ['elysium-flashpoint://play?bad=x','elysium-flashpoint://play/','elysium-flashpoint://other','elysium-flashpoint://x@play','elysium-flashpoint://play#abc'])assert.equal((await send({...launch,url})).ok,false);
 assert.equal((await state()).events.find(e=>e.url===launch.url).progress,undefined);
 const firstLaunch=(await state()).events.find(e=>e.url===launch.url);
 send.advance(1000);await send({...launch,url:'elysium://steam',title:'Steam'});
 send.advance(1000);const repeated=await send(launch);assert.equal(repeated.duplicate,true);
 const recentLaunches=(await state()).events;
 assert.equal(recentLaunches.filter(e=>e.url===launch.url).length,1);
 assert.equal(recentLaunches[0].id,firstLaunch.id);
 assert.ok(recentLaunches[0].at>firstLaunch.at);
 const ui=vm.createContext({URL});
 vm.runInContext(load('history-view.js'),ui);
 const view=vm.runInContext('HistoryView',ui);
 assert.equal(new URL(view.resumeURL(video)).searchParams.get('t'),String(video.progress.position));
 assert.equal(view.resumeURL(first),n);
 assert.equal(view.resumeURL({...video,progress:{position:179,duration:180}}),yt);
 assert.equal(view.partial(manual),false);
 assert.match(view.detail((await state()).events.find(e=>e.url===launch.url)),/^Reopen app/);
 assert.equal(view.resumeEvents([{...first,url:n},{...first,url:'https://www.netflix.com/watch/11111'}],'watch').length,2);
 const opened={kind:'watch',source:'results',evidence:'opened',title:'An open-web episode',service:'example.com',url:'https://example.com/episodes/4',at:first.at+99999};
 const shelf=view.resumeEvents([opened,{...opened,url:n},first],'watch');
 assert.equal(shelf.length,2);assert.equal(shelf[0].evidence,'played');assert.match(view.detail(shelf[1]),/playback not observed/);
 assert.equal(view.resumeEvents([{...opened,url:'https://example.com/'}],'watch').length,0);
 // Installed Helper management uses a browser-owned tabs action, not a native CLI URI.
 let manageButton, openedSettings;
 const manageUI=vm.createContext({
  document:{querySelector:()=>({after:b=>{manageButton=b},before(){}}),createElement:()=>({style:{},addEventListener:(name,listener)=>{manageButton={...manageButton,listener};}})},
  HistoryView:{mount:()=>({refresh(){}})},
  chrome:{runtime:{id:'fixture-extension',sendMessage:async()=>({ok:true,enabled:false,hosts:[]})},tabs:{create:async o=>{openedSettings=o.url}}},
  encodeURIComponent
 });
 // Preserve the element and its listener through the after() insertion.
 manageUI.document.createElement=()=>{const b={style:{},append(){},setAttribute(){}};b.addEventListener=(n,fn)=>{b.listener=fn};return b};
 vm.runInContext(load('history-page.js'),manageUI);
 assert.equal(manageButton.textContent,'Manage Elysium Helper');
 await manageButton.listener();
 assert.equal(openedSettings,'chrome://extensions/?id=fixture-extension');
 console.log('PASS: real worker + playback.js fixtures: threshold, quiet playback, pause/visibility, no title, URL binding, manual fallback, observed checkpoints, exact resume URLs, Flashpoint and opt-in enforcement');
})().catch(e=>{console.error(e);process.exitCode=1});
