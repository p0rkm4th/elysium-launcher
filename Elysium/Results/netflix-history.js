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
document.addEventListener('timeupdate',event=>{
 const video=event.target;
 if(!(video instanceof HTMLVideoElement)||video.paused||video.seeking)return;
 const item=route();if(!item||!video.getClientRects().length)return;
 if(!current||current.url!==item.url)current={...item,video,on:false,mark:null,total:0,sent:false,check:-Infinity};
 if(current.video!==video){current.video=video;current.mark=null}
 const s=current;
 if(s.sent)return;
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
  if(dt>0&&dt<2&&step>0&&step<Math.max(1.2,dt*4))s.total+=Math.min(dt,step);
 }
 s.mark={now,time};
 if(s.total<60){signal('counting');return}
 if(now-(s.lastTitle||0)<2500)return;
 s.lastTitle=now;
 const title=label(s.provider);
 if(!title){signal('no-title');return;}
 s.sent=true;
 chrome.runtime.sendMessage({type:'history:record',kind:'watch',title,url:s.url}).then(r=>{
  if(r?.ok)signal('saved');
  else{s.sent=false;s.on=false;s.total=0;s.mark=null;s.check=-Infinity}
 }).catch(()=>{s.sent=false;s.on=false;s.total=0;s.mark=null});
},true);
for(const event of ['visibilitychange','seeking','pause'])document.addEventListener(event,()=>{if(current)current.mark=null},true);
})();
