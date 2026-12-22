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
    if(event.progress&&(!previous.progress||event.at-previous.progress.at>=15000)){previous.progress=event.progress;await write(state)}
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
