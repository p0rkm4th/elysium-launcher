/* Optional, standard media events only. No account, cookies, player internals, or network interception. */
(()=>{
'use strict';
let session=null;
function videoId(){
 if(location.pathname!=='/watch')return '';
 const id=new URL(location.href).searchParams.get('v');return /^[A-Za-z0-9_-]{11}$/.test(id||'')?id:'';
}
function start(id,video){
 const state={id,video,allowed:false,previous:null,seconds:0,sent:false};
 chrome.runtime.sendMessage({type:'history:youtube-config'}).then(r=>{state.allowed=!!r?.enabled}).catch(()=>{});
 return state;
}
function checkpoint(s,min=30000){
 const now=performance.now();
 if(!s?.eventId||!s.sample||s.updating||now-s.lastUpdate<min||now-s.sample.now>2000)return;
 s.updating=true;s.lastUpdate=now;
 chrome.runtime.sendMessage({type:'history:checkpoint',kind:'watch',url:'https://www.youtube.com/watch?v='+s.id,eventId:s.eventId,position:s.sample.position,duration:s.sample.duration}).then(r=>{
  if(!r?.ok){s.eventId=null;s.sent=false;s.allowed=false;s.seconds=0;s.previous=null;session=null}
 }).catch(()=>{}).finally(()=>{s.updating=false});
}
document.addEventListener('timeupdate',event=>{
 const video=event.target,id=videoId();
 if(!id||!(video instanceof HTMLVideoElement)||!video.closest('#movie_player'))return;
 if(!session||session.id!==id||session.video!==video)session=start(id,video);
 const s=session;
 if(!s.allowed||document.hidden||video.paused||video.seeking||!video.getClientRects().length||video.closest('.ad-showing,.ad-interrupting')){
  s.previous=null;return;
 }
 const t=video.currentTime,now=performance.now();
 if(s.previous){
  const elapsed=(now-s.previous.now)/1000,step=t-s.previous.t;
  if(elapsed>0&&elapsed<2&&step>0&&step<Math.max(1.2,elapsed*5)){
   s.seconds+=Math.min(elapsed,step);
   if(Number.isFinite(video.duration)&&video.duration>=1)s.sample={position:t,duration:video.duration,now};
  }
 }
 s.previous={t,now};
 if(s.sent){checkpoint(s);return}
 const min=Number.isFinite(video.duration)?Math.min(90,Math.max(18,video.duration*.45)):90;
 if(s.seconds<min){if(!s.counting){s.counting=true;chrome.runtime.sendMessage({type:'history:signal',stage:'counting'}).catch(()=>{})}return;}
 const title=(document.querySelector('h1.ytd-watch-metadata')?.textContent||document.title.replace(/\s*-\s*YouTube\s*$/i,'')||'').trim();
 if(!title||title==='YouTube')return;
 s.sent=true;s.lastUpdate=now;
 const sample=s.sample&&now-s.sample.now<2000?s.sample:null;
 chrome.runtime.sendMessage({type:'history:record',kind:'watch',title,url:'https://www.youtube.com/watch?v='+id,...(sample?{position:sample.position,duration:sample.duration}:{})}).then(r=>{
  if(r?.ok){s.eventId=r.eventId;chrome.runtime.sendMessage({type:'history:signal',stage:'saved'}).catch(()=>{})}
  else session=null;
 }).catch(()=>{session=null});
},true);
document.addEventListener('yt-navigate-finish',()=>{session=null});
for(const event of ['visibilitychange','pause','seeking'])document.addEventListener(event,e=>{
 if(!session)return;
 if(event==='pause'&&e.target===session.video&&!document.hidden&&videoId()===session.id&&!session.video.closest('.ad-showing,.ad-interrupting'))checkpoint(session,15000);
 session.previous=null;session.sample=null;
},true);
})();
