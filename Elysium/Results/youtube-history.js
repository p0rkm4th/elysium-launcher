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
document.addEventListener('timeupdate',event=>{
 const video=event.target,id=videoId();
 if(!id||!(video instanceof HTMLVideoElement)||!video.closest('#movie_player'))return;
 if(!session||session.id!==id||session.video!==video)session=start(id,video);
 const s=session;
 if(!s.allowed||s.sent||document.hidden||video.paused||video.seeking||!video.getClientRects().length||video.closest('.ad-showing,.ad-interrupting')){
  s.previous=null;return;
 }
 const t=video.currentTime,now=performance.now();
 if(s.previous){
  const elapsed=(now-s.previous.now)/1000,step=t-s.previous.t;
  if(elapsed>0&&elapsed<2&&step>0&&step<Math.max(1.2,elapsed*5))s.seconds+=Math.min(elapsed,step);
 }
 s.previous={t,now};
 const min=Number.isFinite(video.duration)?Math.min(90,Math.max(18,video.duration*.45)):90;
 if(s.seconds<min){if(!s.counting){s.counting=true;chrome.runtime.sendMessage({type:'history:signal',stage:'counting'}).catch(()=>{})}return;}
 const title=(document.querySelector('h1.ytd-watch-metadata')?.textContent||document.title.replace(/\s*-\s*YouTube\s*$/i,'')||'').trim();
 if(!title||title==='YouTube')return;
 s.sent=true;
 chrome.runtime.sendMessage({type:'history:record',kind:'watch',title,url:'https://www.youtube.com/watch?v='+id}).then(r=>{if(r?.ok)chrome.runtime.sendMessage({type:'history:signal',stage:'saved'}).catch(()=>{})}).catch(()=>{});
},true);
document.addEventListener('yt-navigate-finish',()=>{session=null});
for(const event of ['visibilitychange','pause','seeking'])document.addEventListener(event,()=>{if(session)session.previous=null},true);
})();
