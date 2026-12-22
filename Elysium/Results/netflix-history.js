/* Existing Netflix registration uses this filename. Opt-in named browser playback.
   Only standard DOM title, Media Session metadata, URL and video events are read. */
(()=>{
'use strict';
let current;
function route(){
 if(typeof HistoryCore!=='undefined')return HistoryCore.stream(location.href);
 const m=location.pathname.match(/^\/watch\/(\d+)\/?$/);
 return location.origin==='https://www.netflix.com'&&m?{provider:'netflix',url:location.origin+'/watch/'+m[1]}:null;
}
function label(provider){
 const suffix={netflix:/\s*[-|–]\s*Netflix\s*$/i,hulu:/\s*[-|–]\s*Hulu\s*$/i,prime:/^\s*(?:Amazon\.com|Prime Video)\s*[:|–-]\s*|\s*[-|–]\s*(?:Amazon\.com|Prime Video)\s*$/gi}[provider];
 const raw=navigator.mediaSession?.metadata?.title;
 // Product-page titles on Prime can be unrelated to the currently running episode.
 const candidates=provider==='prime'?[raw]:[raw,document.querySelector('meta[property="og:title"]')?.content,document.title];
 for(const entry of candidates){
  const title=(entry||'').replace(suffix,'').replace(/^Watch\s+(.+?)\s+Streaming Online.*$/i,'$1').trim();
  if(!title||/^(?:netflix(?: video \d+)?|prime video|amazon(?:\.com)?|hulu|watch(?: now)?|loading(?:…|\.\.\.)?|video player)$/i.test(title)||/\b(?:official trailer|teaser|sneak peek|preview)\b/i.test(title))continue;
  return title;
 }
 return '';
}
function checkpoint(s,min=30000){
 const now=performance.now();
 if(!s?.eventId||!s.sample||s.updating||now-s.lastUpdate<min||now-s.sample.now>2000)return;
 s.updating=true;s.lastUpdate=now;
 chrome.runtime.sendMessage({type:'history:checkpoint',kind:'watch',url:s.url,eventId:s.eventId,position:s.sample.position,duration:s.sample.duration}).then(r=>{
  if(!r?.ok){s.eventId=null;s.sent=false;s.on=false;s.total=0;s.mark=null;s.check=-Infinity}
 }).catch(()=>{}).finally(()=>{s.updating=false});
}
document.addEventListener('timeupdate',event=>{
 const video=event.target;
 if(!(video instanceof HTMLVideoElement)||video.paused||video.seeking)return;
 const item=route();if(!item||!video.getClientRects().length)return;
 if(!current||current.url!==item.url||current.video!==video)current={...item,video,on:false,mark:null,total:0,sent:false,check:-Infinity};
 const s=current;
 const now=performance.now();
 if(!s.on){
  if(now-s.check>=15000){s.check=now;chrome.runtime.sendMessage({type:'history:stream-config'}).then(r=>s.on=!!r?.enabled).catch(()=>{})}
  return;
 }
 function signal(stage){
  if(s.stage!==stage){s.stage=stage;chrome.runtime.sendMessage({type:'history:signal',stage}).catch(()=>{})}
 }
 if(document.hidden){s.mark=null;signal('not-visible');return}
 // Ignore short previews. Do not require sound: captions and muted playback are valid.
 if(!Number.isFinite(video.duration)||video.duration<300){s.mark=null;signal('too-short');return}
 const time=video.currentTime;
 if(s.mark){
  const dt=(now-s.mark.now)/1000,step=time-s.mark.time;
  if(dt>0&&dt<2&&step>0&&step<Math.max(1.2,dt*4)){
   s.total+=Math.min(dt,step);s.sample={position:time,duration:video.duration,now};
  }
 }
 s.mark={now,time};
 if(s.sent){
  // A provider can change episodes while retaining a single player element.
  // Never checkpoint under a stale title.
  if(now-s.lastUpdate>=30000){
   const visibleTitle=label(s.provider);
   if(!visibleTitle)return;
   if(visibleTitle!==s.title){current=null;return}
   checkpoint(s);
  }
  return;
 }
 if(s.total<60){signal('counting');return}
 if(now-(s.lastTitle||0)<2500)return;
 s.lastTitle=now;
 const title=label(s.provider);
 if(!title){signal('no-title');return;}
 s.sent=true;s.title=title;s.lastUpdate=now;
 const sample=s.sample&&now-s.sample.now<2000?s.sample:null;
 chrome.runtime.sendMessage({type:'history:record',kind:'watch',title,url:s.url,...(sample?{position:sample.position,duration:sample.duration}:{})}).then(r=>{
  if(r?.ok){s.eventId=r.eventId;signal('saved')}
  else{s.sent=false;s.on=false;s.total=0;s.mark=null;s.check=-Infinity}
 }).catch(()=>{s.sent=false;s.on=false;s.total=0;s.mark=null});
},true);
for(const event of ['visibilitychange','seeking','pause'])document.addEventListener(event,e=>{
 if(!current)return;
 if(event==='pause'&&e.target===current.video&&!document.hidden&&label(current.provider)===current.title)checkpoint(current,15000);
 current.mark=null;current.sample=null;
},true);
})();
