'use strict';
importScripts('history-core.js');
const KEY='elysiumHistoryV1',LIMIT=2000;
const defaults=()=>({enabled:false,youtube:false,netflix:false,hulu:false,prime:false,events:[]});
chrome.storage.local.setAccessLevel({accessLevel:'TRUSTED_CONTEXTS'}).catch(()=>{});
let queue=Promise.resolve();
function transaction(fn){
 const task=queue.then(fn);queue=task.catch(()=>{});return task;
}
async function read(){
 const raw=(await chrome.storage.local.get(KEY))[KEY];
 return {...defaults(),...raw,events:Array.isArray(raw?.events)?raw.events:[]};
}
async function write(state){await chrome.storage.local.set({[KEY]:state});return state}
const senderURL=sender=>sender.url||sender.tab?.url||'';
function localPage(sender){
 if(sender.id!==chrome.runtime.id||sender.frameId>0)return false;
 return HistoryCore.launcher(senderURL(sender))||senderURL(sender)===chrome.runtime.getURL('history.html');
}
function sourceFor(msg,sender){
 if(sender.id!==chrome.runtime.id||sender.frameId>0)return null;
 if(HistoryCore.search(sender.url)&&msg.kind==='watch'&&new URL(sender.url).searchParams.get('scope')!=='play')return 'results';
 if(HistoryCore.youtube(sender.url)&&msg.kind==='watch'){
  const stated=HistoryCore.cleanURL(msg.url,'watch'),actual=HistoryCore.cleanURL(sender.url,'watch');
  return stated?.url===actual?.url?'youtube':null;
 }
 const current=HistoryCore.stream(senderURL(sender));
 if(current&&msg.kind==='watch'){
  const stated=HistoryCore.stream(msg.url);
  return stated?.url===current.url?current.provider:null;
 }
 if(localPage(sender))return msg.app===true&&msg.kind==='watch'?'app':'launcher';
 return null;
}
function sendAsync(fn,reply){transaction(fn).then(reply,()=>reply({ok:false,error:'History storage unavailable.'}));return true}
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
 if(msg?.type==='stash'||msg?.type==='take'){
  if(!HistoryCore.search(sender.url)||sender.id!==chrome.runtime.id||sender.frameId>0||!Number.isInteger(sender.tab?.id))return;
  const key='handoff'+sender.tab.id,term=typeof msg.term==='string'?msg.term.slice(0,180):'';
  if(msg.type==='stash'&&Array.isArray(msg.rows)){
   const rows=msg.rows.slice(0,60).filter(r=>r&&typeof r.url==='string'&&typeof r.host==='string'&&typeof r.title==='string').map(r=>({url:r.url.slice(0,2000),host:r.host.slice(0,120),title:r.title.slice(0,220)}));
   chrome.storage.session.set({[key]:{term,rows,at:Date.now()}}).then(()=>reply(true),()=>reply(false));return true;
  }
  if(msg.type==='take'){(async()=>{const item=(await chrome.storage.session.get(key))[key];await chrome.storage.session.remove(key);return item?.term===term&&Date.now()-item.at<90000?item.rows:[]})().then(reply,()=>reply([]));return true}
 }
 if(msg?.type==='history:youtube-config'&&HistoryCore.youtube(sender.url)&&sender.id===chrome.runtime.id&&!(sender.frameId>0)){
  return sendAsync(async()=>{const s=await read();return {ok:true,enabled:s.enabled&&s.youtube}},reply);
 }
 if(msg?.type==='history:stream-config'&&sender.id===chrome.runtime.id&&!(sender.frameId>0)){
  const current=HistoryCore.stream(senderURL(sender));
  if(!current)return;
  return sendAsync(async()=>{const s=await read();return {ok:true,enabled:s.enabled&&s[current.provider]}},reply);
 }
 if(msg?.type==='history:manual'&&localPage(sender)){
  const event=HistoryCore.row({kind:'watch',title:msg.title,url:msg.url},'manual');
  if(!event){reply({ok:false,error:'Enter a title and a specific HTTPS title or episode link, not a homepage.'});return}
  return sendAsync(async()=>{
   const state=await read();if(!state.enabled)return {ok:false,error:'Enable History before saving a title.'};
   const previous=state.events.find(e=>e.kind==='watch'&&e.evidence==='played'&&e.url===event.url&&e.title===event.title);
   if(!previous||event.at-previous.at>60*60*1000)state.events=[{...event,id:crypto.randomUUID()},...state.events].slice(0,LIMIT);
   return {ok:true,...await write(state)};
  },reply);
 }
 if(msg?.type==='history:signal'&&sender.id===chrome.runtime.id&&!(sender.frameId>0)){
  const provider=HistoryCore.stream(senderURL(sender))?.provider||(HistoryCore.youtube(senderURL(sender))?'youtube':null);
  if(!provider||!['counting','no-title','not-visible','too-short','saved'].includes(msg.stage))return;
  return sendAsync(async()=>{
   const s=await read();if(!s.enabled||!s[provider])return {ok:false};
   const key='playbackStatus:'+provider;
   await chrome.storage.session.set({[key]:{stage:msg.stage,at:Date.now()}});return {ok:true};
  },reply);
 }
 if(msg?.type==='history:record'){
  const source=sourceFor(msg,sender);if(!source)return;
  const event=HistoryCore.row(Object.hasOwn(HistoryCore.streams,source)?{...msg,url:HistoryCore.stream(senderURL(sender)).url}:msg,source);if(!event){reply({ok:false});return}
  return sendAsync(async()=>{
   const state=await read();if(!state.enabled||(source==='youtube'&&!state.youtube)||(Object.hasOwn(HistoryCore.streams,source)&&!state[source]))return {ok:false,paused:true};
   const previous=state.events.find(e=>e.kind===event.kind&&e.url===event.url&&e.evidence===event.evidence&&(event.evidence!=='played'||(e.title===event.title&&e.source===event.source)));
   if(previous&&event.at-previous.at<(event.evidence==='played'?60*60*1000:15000)){
    if(event.evidence==='opened'){
     // Repeated opening inside the debounce window is still the latest session.
     // Move the same entry to front without manufacturing a second count.
     previous.at=event.at;
     state.events=[previous,...state.events.filter(e=>e.id!==previous.id)];await write(state);
    }else if(event.progress&&(!previous.progress||event.at-previous.progress.at>=15000)){previous.progress=event.progress;await write(state)}
    return {ok:true,duplicate:true,eventId:previous.id};
   }
   const id=crypto.randomUUID();state.events.unshift({...event,id});state.events=state.events.slice(0,LIMIT);await write(state);return {ok:true,eventId:id};
  },reply);
 }
 if(msg?.type==='history:checkpoint'){
  const source=sourceFor(msg,sender);
  if(source!=='youtube'&&!Object.hasOwn(HistoryCore.streams,source))return;
  const sample=HistoryCore.progress(msg),url=source==='youtube'?HistoryCore.cleanURL(senderURL(sender),'watch')?.url:HistoryCore.stream(senderURL(sender))?.url;
  if(!sample||typeof msg.eventId!=='string'||msg.eventId.length>64||!url){reply({ok:false});return}
  return sendAsync(async()=>{
   const state=await read();if(!state.enabled||!state[source])return {ok:false,paused:true};
   const event=state.events.find(e=>e.id===msg.eventId&&e.kind==='watch'&&e.evidence==='played'&&e.source===source&&e.url===url);
   if(!event)return {ok:false,missing:true};
   // Sampling is sparse and doesn't count another play or refresh the original visit date.
   if(!event.progress||sample.at-event.progress.at>=15000){event.progress=sample;await write(state)}
   return {ok:true};
  },reply);
 }
 if(!localPage(sender))return;
 if(msg?.type==='history:read')return sendAsync(async()=>{
  const s=await read(),signals={};
  if(s.enabled)for(const id of ['youtube',...Object.keys(HistoryCore.streams)])if(s[id]){
   const key='playbackStatus:'+id,signal=(await chrome.storage.session.get(key))[key];
   if(signal&&Date.now()-signal.at<30*60*1000)signals[id]=signal.stage;
  }
  return {ok:true,...s,signals};
 },reply);
 if(msg?.type==='history:settings')return sendAsync(async()=>{
  const state=await read();
  if(typeof msg.enabled==='boolean')state.enabled=msg.enabled;
  if(typeof msg.youtube==='boolean'){state.youtube=msg.youtube;if(state.youtube)state.enabled=true}
  if(senderURL(sender)===chrome.runtime.getURL('history.html')){
   for(const [provider,config] of Object.entries(HistoryCore.streams)){
    if(typeof msg[provider]!=='boolean')continue;
    const id=provider==='netflix'?'elysium-netflix-v24':'elysium-'+provider+'-v25';
    const exists=await chrome.scripting.getRegisteredContentScripts({ids:[id]});
    if(msg[provider]){
     if(!await chrome.permissions.contains({origins:config.origins}))return {ok:false,error:config.name+' access was not granted.'};
     if(!exists.length)await chrome.scripting.registerContentScripts([{id,matches:config.matches,js:['history-core.js','netflix-history.js'],runAt:'document_idle',persistAcrossSessions:true}]);
     else if(provider==='netflix'&&!exists[0].js?.includes('history-core.js'))
      await chrome.scripting.updateContentScripts([{id,js:['history-core.js','netflix-history.js']}]);
     state[provider]=state.enabled=true;
    }else{
     if(exists.length)await chrome.scripting.unregisterContentScripts({ids:[id]});
     state[provider]=false;
    }
   }
  }
  return {ok:true,...await write(state)};
 },reply);
 if(msg?.type==='history:erase')return sendAsync(async()=>{
  const state=await read();
  if(msg.all===true)state.events=[];
  else if(typeof msg.id==='string')state.events=state.events.filter(e=>e.id!==msg.id);
  else return {ok:false};
  return {ok:true,...await write(state)};
 },reply);
});
chrome.tabs.onRemoved.addListener(id=>chrome.storage.session.remove('handoff'+id).catch(()=>{}));

// ElysiumHomeOverlayV1. No persistent browsing observation: only explicit
// launcher-originated tabs are registered in session storage. Optional host
// permissions are separate from playback tracking and are granted by the user.
const HOME_PREF='elysiumHomeOverlayV1',HOME_PREFIX='elysiumHomeTab:',HOME_SCOPE='elysiumHomeScopeV1';
const homeHosts=new Set(['www.youtube.com','www.netflix.com','www.hulu.com','www.amazon.com','www.primevideo.com','www.disneyplus.com','www.hbomax.com','play.hbomax.com','www.max.com','play.max.com','tv.apple.com','music.apple.com','www.pandora.com','channelsurfer.tv','www.channelsurfer.tv','www.peacocktv.com','www.paramountplus.com','tubitv.com','www.tubitv.com','pluto.tv','www.pluto.tv','www.crunchyroll.com','watch.plex.tv','app.plex.tv','therokuchannel.roku.com','www.pbs.org','www.kanopy.com','www.britbox.com','www.shudder.com','www.amcplus.com','www.starz.com','mubi.com','www.viki.com','www.discoveryplus.com','athome.fandango.com','www.vudu.com']);
function homeURL(raw){
 try{const u=new URL(raw);if(u.protocol!=='https:'||u.username||u.password||!homeHosts.has(u.hostname)||u.port||raw.length>3072)return null;
  if(u.hostname==='www.amazon.com'&&!/^\/(?:gp\/video|primevideo)(?:\/|$)/i.test(u.pathname))return null;
  return u
 }catch{return null}
}
const homeOrigin=u=>u.origin+'/*';
async function homeEnabled(){return (await chrome.storage.local.get(HOME_PREF))[HOME_PREF]===true}
const coreHomeHosts=['www.youtube.com','www.netflix.com','www.hulu.com','www.amazon.com','www.primevideo.com','www.disneyplus.com','www.hbomax.com','play.hbomax.com','www.max.com','play.max.com','tv.apple.com','music.apple.com','www.pandora.com','channelsurfer.tv','www.channelsurfer.tv','www.peacocktv.com'];
const homeAliases=[['www.amazon.com','www.primevideo.com'],['www.hbomax.com','play.hbomax.com','www.max.com','play.max.com'],['channelsurfer.tv','www.channelsurfer.tv'],['tubitv.com','www.tubitv.com'],['pluto.tv','www.pluto.tv'],['watch.plex.tv','app.plex.tv'],['athome.fandango.com','www.vudu.com']];
async function homeState(){
 const enabled=await homeEnabled(),hosts=[];
 if(enabled)for(const host of homeHosts)if(await chrome.permissions.contains({origins:['https://'+host+'/*']}))hosts.push(host);
 const scope=(await chrome.storage.session.get(HOME_SCOPE))[HOME_SCOPE],wanted=new Set(Array.isArray(scope)?scope:coreHomeHosts);
 for(const group of homeAliases)if(group.some(h=>wanted.has(h)))for(const h of group)wanted.add(h);
 const optional=typeof chrome.runtime.getManifest==='function'?(chrome.runtime.getManifest().optional_host_permissions||[]):[];
 const requestOrigins=optional.filter(origin=>{try{return wanted.has(new URL(origin).hostname)}catch{return false}});
 return {ok:true,enabled,hosts,requestOrigins};
}
function installStreamingHome(){
 // Injected into the extension isolated world. Never execute provider scripts
 // or inspect player metadata; only route and visible media geometry matter.
 if(globalThis.__elyHomeOverlayInstalled)return;
 globalThis.__elyHomeOverlayInstalled=true;
 let timer=0,host=null,button=null,disposed=false;
 const active=()=>{
  const path=(location.pathname+location.hash).toLowerCase(),name=location.hostname;
  if(!document.body||document.hidden||document.fullscreenElement||document.webkitFullscreenElement)return false;
  if(/\/(?:login|signin|sign-in|signup|register|account|auth|activate|pair)(?:[\/?#]|$)/.test(path))return false;
  if(/\/(?:watch\/[^/?#]+|video\/[^/?#]+|videos\/[^/?#]+|detail\/[^/?#]+|movie\/[^/?#]+|movies\/[^/?#]+|series\/[^/?#]+|show\/[^/?#]+|shows\/[^/?#]+|episode\/[^/?#]+|episodes\/[^/?#]+|play\/[^/?#]+|player(?:[\/?#]|$)|shorts\/[^/?#]+|browse\/entity[^/?#]*|title\/[^/?#]+|live\/[^/?#]+)/.test(path)&&!/^\/watch\/(?:home|browse|featured)(?:[\/?#]|$)/.test(path))return false;
  if(name==='www.youtube.com'&&(/^\/watch(?:[/?#]|$)/.test(path)||/\/tv#.*(?:watch|video_id|v=)/.test(path)))return false;
  if(name==='channelsurfer.tv'||name==='www.channelsurfer.tv'){for(const f of document.querySelectorAll('iframe')){const r=f.getBoundingClientRect();if(r.width>=innerWidth*.42&&r.height>=innerHeight*.34&&r.bottom>0&&r.right>0)return false}}
  if(name==='www.amazon.com'&&!/^\/(?:gp\/video|primevideo)(?:\/|$)/.test(location.pathname))return false;
  for(const v of document.querySelectorAll('video')){
   const r=v.getBoundingClientRect();if(r.width>=innerWidth*.42&&r.height>=innerHeight*.34&&r.bottom>0&&r.right>0&&!v.paused&&!v.ended&&(!Number.isFinite(v.duration)||v.duration>120))return false;
  }
  return true;
 };
 function tick(){
  clearTimeout(timer);if(disposed)return;
  if(!document.body){timer=setTimeout(tick,250);return}
  if(!host){
   host=document.createElement('div');host.id='elysium-stream-home-v1';
   host.style.cssText='position:fixed;left:clamp(14px,2vw,36px);bottom:clamp(14px,2vh,36px);z-index:2147483646;pointer-events:auto;display:none';
   const shadow=host.attachShadow({mode:'closed'}),style=document.createElement('style');
   style.textContent='button{display:flex;align-items:center;gap:8px;border-radius:12px;padding:11px 16px;font:600 clamp(13px,1.2vw,19px)/1.2 system-ui,sans-serif;color:#eaf8ff;background:linear-gradient(#24435df5,#101c2df5 52%,#08111cf5);border:1px solid #8cc8e8;box-shadow:inset 0 1px #ffffff55,0 4px 14px #0007;cursor:pointer}button:hover,button:focus-visible{outline:2px solid #b7f1ff;outline-offset:3px}svg{width:1.2em;height:1.2em;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}';
   button=document.createElement('button');button.type='button';button.setAttribute('aria-label','Back to Elysium Home');
   button.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 10 9-7 9 7M5 9v12h5v-7h4v7h5V9"/></svg><span>Elysium Home</span>';
   button.addEventListener('click',async()=>{try{const r=await chrome.runtime.sendMessage({type:'home:return'});if(!r?.ok)button.querySelector('span').textContent='Return unavailable'}catch{button.querySelector('span').textContent='Reload this page'}});
   shadow.append(style,button);document.documentElement.append(host);
  }else if(!host.isConnected)document.documentElement.append(host);
  host.style.display=active()?'block':'none';
  if(!document.hidden)timer=setTimeout(tick,800);
 }
 for(const e of ['visibilitychange','fullscreenchange','webkitfullscreenchange','play','pause','ended'])document.addEventListener(e,tick,true);
 for(const e of ['popstate','hashchange'])addEventListener(e,tick);
 chrome.runtime.onMessage.addListener(msg=>{if(msg?.type==='home:remove'){disposed=true;clearTimeout(timer);host?.remove();globalThis.__elyHomeOverlayInstalled=false}});
 tick();
}
async function maybeInjectHome(id,url){
 const row=(await chrome.storage.session.get(HOME_PREFIX+id))[HOME_PREFIX+id];
 if(!row||!await homeEnabled())return;
 // Revalidate even when a tab redirects. Never inject onto non-streaming sites.
 const u=homeURL(url);if(!u||!await chrome.permissions.contains({origins:[homeOrigin(u)]}))return;
 try{await chrome.scripting.executeScript({target:{tabId:id},func:installStreamingHome})}catch{/* closed/loading/permission-denied tab */}
}
chrome.tabs.onUpdated.addListener((id,change,tab)=>{if(change.status==='complete'||change.url)maybeInjectHome(id,change.url||tab.url||'').catch(()=>{})});
chrome.tabs.onRemoved.addListener(id=>chrome.storage.session.remove(HOME_PREFIX+id).catch(()=>{}));
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
 if(msg?.type==='helper:reload'&&localPage(sender)){reply({ok:true});setTimeout(()=>chrome.runtime.reload(),150);return true}
 if(msg?.type==='home:state'&&localPage(sender)){homeState().then(reply,()=>reply({ok:false}));return true}
 if(msg?.type==='home:setup'&&localPage(sender)){
  (async()=>{const hosts=Array.isArray(msg.urls)?msg.urls.slice(0,60).map(homeURL).filter(Boolean).map(u=>u.hostname):coreHomeHosts;await chrome.storage.session.set({[HOME_SCOPE]:[...new Set(hosts)]});await chrome.tabs.create({url:chrome.runtime.getURL('history.html')});return {ok:true}})().then(reply,()=>reply({ok:false}));return true;
 }
 if(msg?.type==='home:launch'&&localPage(sender)&&Number.isInteger(sender.tab?.id)&&HistoryCore.launcher(senderURL(sender))){
  (async()=>{
   const u=homeURL(msg.url);if(!u||!await homeEnabled()||!await chrome.permissions.contains({origins:[homeOrigin(u)]}))return {ok:false,notLaunched:true};
   let tab;try{tab=await chrome.tabs.create({url:u.href,openerTabId:sender.tab.id,active:true})}catch{return {ok:false,notLaunched:true}}
   // The tab was opened: never ask the caller to replay the launch if storage fails.
   try{await chrome.storage.session.set({[HOME_PREFIX+tab.id]:{launcherId:sender.tab.id,launcherURL:senderURL(sender)}});await maybeInjectHome(tab.id,tab.url||u.href)}catch{}
   return {ok:true};
  })().then(reply,()=>reply({ok:false}));return true;
 }
 if(msg?.type==='home:return'&&sender.id===chrome.runtime.id&&!(sender.frameId>0)&&Number.isInteger(sender.tab?.id)&&homeURL(senderURL(sender))){
  (async()=>{
   const row=(await chrome.storage.session.get(HOME_PREFIX+sender.tab.id))[HOME_PREFIX+sender.tab.id];
   if(!row||!HistoryCore.launcher(row.launcherURL)||!await homeEnabled())return {ok:false};
   try{const home=await chrome.tabs.get(row.launcherId);if(HistoryCore.launcher(home.url)&&home.url.split(/[?#]/)[0]===row.launcherURL.split(/[?#]/)[0]){
     await chrome.tabs.update(home.id,{active:true});await chrome.windows.update(home.windowId,{focused:true});return {ok:true}
   }}catch{}
   const home=await chrome.tabs.create({url:row.launcherURL,active:true});await chrome.windows.update(home.windowId,{focused:true});return {ok:true};
  })().then(reply,()=>reply({ok:false}));return true;
 }
 if(msg?.type==='home:settings'&&sender.id===chrome.runtime.id&&senderURL(sender)===chrome.runtime.getURL('history.html')){
  (async()=>{
   if(typeof msg.enabled!=='boolean')return {ok:false};
   await chrome.storage.local.set({[HOME_PREF]:msg.enabled});
   if(!msg.enabled){const all=await chrome.storage.session.get(null);for(const key of Object.keys(all).filter(k=>k.startsWith(HOME_PREFIX))){
     const id=Number(key.slice(HOME_PREFIX.length));if(Number.isInteger(id))await chrome.tabs.sendMessage(id,{type:'home:remove'}).catch(()=>{});await chrome.storage.session.remove(key);
   }}
   return homeState();
  })().then(reply,()=>reply({ok:false}));return true;
 }
});
