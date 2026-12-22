/* Small, deterministic data contract. All URLs are revalidated in the worker. */
'use strict';
const HistoryCore=(()=>{
 const playIds=new Set(['ps5','steam','moon','retro','dolphin','ps2','psp']);
 const brands={'netflix.com':'Netflix','youtube.com':'YouTube','amazon.com':'Prime Video','primevideo.com':'Prime Video','hulu.com':'Hulu','disneyplus.com':'Disney+','hbomax.com':'HBO Max','max.com':'HBO Max','tv.apple.com':'Apple TV','peacocktv.com':'Peacock','xbox.com':'Xbox'};
 const text=(value,max)=>typeof value==='string'?value.normalize('NFC').replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g,' ').replace(/\s+/g,' ').trim().slice(0,max):'';
 const domain=(host,name)=>host===name||host.endsWith('.'+name);
 function launcher(url){
  const u=parse(url);if(!u||u.protocol!=='file:'||u.hostname)return false;
  try{return /\/Elysium\/Elysium\.html$/.test(decodeURIComponent(u.pathname))}catch{return false}
 }
 function parse(s){try{return typeof s==='string'&&s.length<=3072?new URL(s):null}catch{return null}}
 function search(s){const u=parse(s);return !!(u&&u.protocol==='https:'&&['www.google.com','yandex.com'].includes(u.hostname)&&/^\/search\/?$/.test(u.pathname)&&u.searchParams.get('elysium')==='results')}
 function youtube(s){const u=parse(s);return !!(u&&u.origin==='https://www.youtube.com'&&u.pathname==='/watch'&&/^[A-Za-z0-9_-]{11}$/.test(u.searchParams.get('v')||''))}
 function netflix(s){const u=parse(s);return !!(u&&u.origin==='https://www.netflix.com'&&/^\/watch\/\d+\/?$/.test(u.pathname))}
 const streams={
  netflix:{name:'Netflix',origins:['https://www.netflix.com/*'],matches:['https://www.netflix.com/*']},
  hulu:{name:'Hulu',origins:['https://www.hulu.com/*'],matches:['https://www.hulu.com/*']},
  prime:{name:'Prime Video',origins:['https://www.amazon.com/*','https://www.primevideo.com/*'],matches:['https://www.amazon.com/gp/video/*','https://www.primevideo.com/*']}
 };
 function stream(raw){
  const u=parse(raw);if(!u||u.username||u.password)return null;
  let m;
  if(netflix(raw))return {provider:'netflix',url:u.origin+'/watch/'+u.pathname.split('/')[2]};
  if(u.origin==='https://www.hulu.com'&&(m=u.pathname.match(/^\/watch\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\/?$/i)))
   return {provider:'hulu',url:u.origin+'/watch/'+m[1].toLowerCase()};
  if((u.origin==='https://www.amazon.com'&&(m=u.pathname.match(/^\/gp\/video\/detail\/([A-Z0-9]{10,40})(?:\/[^/]+)?\/?$/i)))||
     (u.origin==='https://www.primevideo.com'&&(m=u.pathname.match(/^\/(?:detail|gp\/video\/detail)\/([A-Z0-9]{10,40})(?:\/[^/]+)?\/?$/i)))){
   const ep=u.searchParams.get('asin');
   const id=ep&&/^[A-Z0-9]{10}$/i.test(ep)?ep.toUpperCase():m[1];
   const path=u.origin==='https://www.amazon.com'?'/gp/video/detail/':'/detail/';
   return {provider:'prime',url:u.origin+path+id};
  }
  return null;
 }
 function named(title){return !!title&&!/^(?:netflix(?: video \d+)?|you\s*tube|hulu|prime video|amazon(?:\.com)?|watch|watch now|video player|loading(?:…|\.\.\.)?)$/i.test(title)}
 function cleanURL(raw,kind){
  const u=parse(raw);if(!u||u.username||u.password)return null;
  if(kind==='play'&&u.protocol==='elysium:'&&playIds.has(u.hostname)&&(!u.pathname||u.pathname==='/')&&!u.port&&!u.search&&!u.hash)return {url:'elysium://'+u.hostname,service:'Local client'};
  if(kind==='play'&&raw==='elysium-flashpoint://play')return {url:raw,service:'Local client'};
  if(!['http:','https:'].includes(u.protocol)||!u.hostname)return null;
  const host=u.hostname.replace(/^www\./,'');
  if(kind==='watch'&&(!host.includes('.')||/\.(local|localhost|test|invalid)$/.test(host)||/^[\d.]+$/.test(host)||host.includes(':')))return null;
  let pathname;
  try{pathname=decodeURIComponent(u.pathname)}catch{return null}
  if(/[\u0000-\u001f\u007f]/.test(pathname)||/(?:^|\/)(?:auth|oauth|signin|login|logout|account|billing|watchparty|invite|token|callback)(?:\/|$)/i.test(pathname)||u.pathname.length>700)return null;
  const qs=new URLSearchParams();
  if(domain(host,'youtube.com')&&u.pathname==='/watch'){
   const v=u.searchParams.get('v');if(!v||!/^[A-Za-z0-9_-]{11}$/.test(v))return null;qs.set('v',v);
  }
  if(domain(host,'amazon.com')||domain(host,'primevideo.com')){
   const asin=u.searchParams.get('asin');if(asin&&/^[A-Z0-9]{10}$/i.test(asin))qs.set('asin',asin);
  }
  // Unknown query strings and fragments may carry credentials; never retain them.
  u.search=qs.toString();u.hash='';
  const brand=Object.keys(brands).find(x=>domain(host,x));
  return {url:u.href,service:brand?brands[brand]:text(host,64)};
 }
 // Only bounded positions from an actual player, not manually entered titles or launch history.
 function progress(msg,now=Date.now()){
  const pos=msg?.position,duration=msg?.duration;
  if(typeof pos!=='number'||typeof duration!=='number'||!Number.isFinite(pos)||!Number.isFinite(duration)||duration<1||duration>86400||pos<0||pos>duration)return null;
  return {position:Math.floor(pos),duration:Math.max(1,Math.ceil(duration)),at:now};
 }
 function row(msg,source,now=Date.now()){
  const kind=msg?.kind;if(!['watch','play'].includes(kind))return null;
  const played=source==='manual'||source==='youtube'||Object.hasOwn(streams,source);
  if(source==='manual'){
   const input=parse(msg.url);
   if(!input||input.protocol!=='https:'||input.pathname==='/'||/^(?:\/browse|\/home|\/watch|\/tv)\/?$/.test(input.pathname)&&!youtube(msg.url))return null;
  }
  const clean=cleanURL(msg.url,kind);
  const label=text(msg.title,140);
  if(!clean||!label||(played&&!named(label)))return null;
  const sample=(source==='youtube'||Object.hasOwn(streams,source))&&kind==='watch'?progress(msg,now):null;
  return {kind,title:label,...clean,source,evidence:played?'played':source==='app'?'app':'opened',at:now,...(sample?{progress:sample}:{})};
 }
 return {launcher,search,youtube,netflix,stream,streams,named,cleanURL,row,progress};
})();
if(typeof module!=='undefined')module.exports=HistoryCore;
