(()=>{
'use strict';
// Only transform tagged searches. Leave challenges and consent screens alone.
const params=new URLSearchParams(location.search);
if(params.get('elysium')!=='results'){document.documentElement.classList.add('etv-original');return}
const google=location.hostname==='www.google.com';
const playSearch=google&&params.get('scope')==='play';
const modes=window.ElysiumRomSearch?.modes;
const playMode=playSearch&&modes?(Object.hasOwn(modes,params.get('kind'))?modes[params.get('kind')]:modes.all):null;
const household=google&&!playSearch&&params.get('scope')!=='open';

const term=params.get('et')||new URLSearchParams(location.hash.slice(1)).get('title')||'';
// The launcher passes only presentation choices in a URL fragment (never the query).
const fragment=new URLSearchParams(location.hash.slice(1));
const skin=fragment.get('skin'), blackout=skin==='blackout';
function color(key,fallback){const val=fragment.get(key);return /^#[0-9a-f]{6}$/i.test(val||'')?val:fallback}
const theme={base:blackout?'#000000':color('base','#090c14'),left:color('left','#292041'),right:color('right','#0d363a'),ice:color('ice','#a8e8de')};
const nextTheme=new URLSearchParams(blackout?{skin:'blackout',...theme}:theme);
let carried=[];
const providers=window.ElysiumWatchSearch?.domains||['netflix.com','disneyplus.com','hulu.com','hbomax.com','max.com','primevideo.com','amazon.com','tv.apple.com','music.apple.com','pandora.com'];
function destination(raw){
 let url;
 try{
  url=new URL(raw,location.href);
  if(url.hostname==='www.google.com'&&url.pathname==='/url')url=new URL(url.searchParams.get('url')||url.searchParams.get('q'));
 }catch{return null}
 const host=url.hostname.replace(/^www\./,'');
 if(!['http:','https:'].includes(url.protocol)||url.username||url.password||/(^|\.)(google\.com|yandex\.com|yandex\.ru|ya\.ru|yabs\.yandex\.ru)$/.test(host))return null;
 if(playSearch){
  if(!playMode||!window.ElysiumRomSearch.allows(url,playMode))return null;
  // Show resource pages, not direct binaries, archives, or raw ROM files.
  if(/\.(?:zip|7z|rar|iso|bin|chd|cue|rom|nes|sfc|smc|gba|gbc|nds|rvz|nkit|torrent|exe|msi|apk)(?:$|\/)/i.test(url.pathname))return null;
  return {host,url:url.href};
 }
 // Enforce exclusions even if Yandex drops part of a long query.
 if(!household&&[...(window.ElysiumWatchSearch?.openExcluded||providers),'paramountplus.com','peacocktv.com','starz.com','amcplus.com'].some(d=>host===d||host.endsWith('.'+d)))return null;
 if(household&&!(window.ElysiumWatchSearch?window.ElysiumWatchSearch.allows(url,params.get('providers')):providers.some(d=>host===d||host.endsWith('.'+d))))return null;
 if(household&&host==='amazon.com'&&!/^\/(gp\/video|video|detail)\//.test(url.pathname))return null;
 return {host,url:url.href}
}
// Only extract result headings. Never insert third-party markup into the grid.
function collect(){
 const rows=[],seen=new Set();
 for(const node of document.querySelectorAll(google?'#search a h3,#rso a h3':'a.OrganicTitle-Link,a.OrganicTitle,li.serp-item h2,.OrganicTitle a,[data-cid] h2,.serp-item a.Link_theme_normal')){
  const a=node.closest('a')||node.querySelector('a');
  if(!a||a.closest('#tads,[data-text-ad],.serp-item_type_adv'))continue;
  const hit=destination(a.href),title=node.textContent.trim().replace(/\s+/g,' ');
  if(!hit||!title||seen.has(hit.url))continue;
  seen.add(hit.url);rows.push({...hit,title})
 }
 if(!household){
  for(const entry of carried){
   const hit=destination(entry.url);
   if(hit&&!seen.has(hit.url)){rows.push({...hit,title:entry.title});seen.add(hit.url)}
  }
 }
 return rank(rows)
}
// Rank likely watch pages ahead of reviews, trailers and unrelated releases.
// Keep secondary hits, but give each domain one place before repeats.
function rank(rows){
 const input=params.get(household?'q':'text')||'';
 const phrase=term||input.split(/ watch (?:episode )?online| \(site:/i)[0];
 const words=phrase.toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
 function score(r){
  const t=r.title.toLowerCase(),path=new URL(r.url).pathname;
  let points=words.reduce((n,w)=>n+(t.includes(w)?2:0),0);
  if(playSearch){
   if(playMode===modes.roms){if(/\brom\b|homebrew|game release|digital release/i.test(t))points+=6;if(/patch|rom hack|translation/i.test(t))points-=8;}else if(/patch|homebrew|translation|compatibility|guide|rom hack|\.(?:bps|ips|xdelta)/i.test(t))points+=6;
   if(/(?:\/threads\/|\/hacks\/|\/games?\/|\/docs?\/|\/wiki\/)/i.test(path))points+=3;
   if(/game pack|torrent|prepatched|bios download/i.test(t))points-=16;
   return points;
  }
  if(/watch|stream|online|episode|season|full movie/i.test(t))points+=3;
  if(/\/(watch|movie|tv|stream|play|episode|series|title|film)[-\/]/i.test(path))points+=4;
  if(/review|trailer|news|recap|explained|torrent|download|subtitle/i.test(t))points-=10;
  if(/^(www\.)?(youtube|imdb|reddit|justwatch)\.com$/.test(r.host))points-=15;
  const year=phrase.match(/\b(?:19|20)\d\d\b/)?.[0];
  if(year&&t.includes(year))points+=10;
  else if(year&&/\b(?:19|20)\d\d\b/.test(t))points-=9;
  return points
 }
 const first=[],extra=[],seen=new Set();
 for(const r of rows.sort((a,b)=>score(b)-score(a))){
  (seen.has(r.host)?extra:first).push(r);seen.add(r.host)
 }
 return first.concat(extra)
}
const names=window.ElysiumWatchSearch?.names||['Netflix','Disney+','Hulu','HBO Max','HBO Max','Prime Video','Prime Video','Apple TV','Apple Music','Pandora'];
// Mount outside the hidden page. Never wait for the engine's load event.
render([]);
function render(rows){
 const host=document.createElement('div');
 document.documentElement.append(host);
 const root=host.attachShadow({mode:'closed'});
 root.innerHTML=`<style>
 dialog{background:radial-gradient(ellipse at top left,#292041,transparent 62%),radial-gradient(ellipse at bottom right,#0d363a,transparent 60%),#090c14;color:white;width:100vw;height:100dvh;max-width:none;max-height:none;box-sizing:border-box;margin:0;border:0;padding:6vh 6vw;font:500 clamp(16px,1.35vw,40px) system-ui;overflow:auto}
 header,footer{display:flex;align-items:center;gap:clamp(9px,1.1vw,25px);flex-wrap:wrap}strong{letter-spacing:.25em}small{color:#a8e8de}button{font:inherit;color:inherit;border:1px solid #ffffff30;border-radius:4em;background:#ffffff0c;padding:.65em 1.25em;cursor:pointer}
 header button:first-of-type{margin-left:auto}main{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4vh 2vw;margin:6vh 0}
 a{display:flex;align-items:center;flex-direction:column;text-align:center;gap:.6em;text-decoration:none;color:white;border-radius:1em;padding:.7em;min-width:0}
 b{display:grid;place-items:center;font-size:min(4vw,7vh);font-weight:650;width:min(9vw,16vh);aspect-ratio:1;border-radius:25%;background:linear-gradient(145deg,hsl(var(--h) 55% 48%),hsl(var(--h) 58% 20%));box-shadow:inset 0 1px #ffffff45,0 12px 20px #0004}
 span{overflow-wrap:anywhere;font-weight:600}em{font:400 .9em system-ui;color:#bdc6dd;display:-webkit-box;overflow:hidden;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow-wrap:anywhere}
 a:focus,a:hover{outline:none;background:#ffffff09}a:focus b,a:hover b,button:focus{outline:.17rem solid #a8ffe9;outline-offset:.32rem;transform:scale(1.04)}
 footer{justify-content:center}button:disabled{opacity:.35;cursor:default}@media(max-aspect-ratio:1/1){main{grid-template-columns:repeat(2,minmax(0,1fr))}header{flex-wrap:wrap}b{width:18vw;font-size:7vw}}
 dialog{padding:4vh 6vw}main{gap:2vh 2vw;margin:4vh 0}b{position:relative;overflow:hidden;width:min(9vw,15vh)}b img{width:100%;height:100%;object-fit:contain;position:absolute;inset:0}b svg{width:56%;height:56%}
 a.web b{width:min(16vw,29vh);aspect-ratio:1.85;border-radius:1.1vw;background:radial-gradient(ellipse at 85% 15%,hsl(var(--h) 57% 47%),transparent 76%),#161d32}
 a.web img{inset:23% auto auto 12%;width:29%;height:54%;border-radius:24%;background:#fff}
 a.web svg{position:absolute;right:12%;width:27%;opacity:.9}a.web b:before{content:'';position:absolute;left:-8%;top:38%;width:64%;height:100%;border-radius:50%;border:1px solid #ffffff38;box-shadow:0 0 0 1vw #fff1,0 0 0 2vw #fff1}
 span,em{max-width:100%;overflow-wrap:anywhere}a:focus,a:hover{background:none}a:focus b{outline-color:#baffec}
 main:empty{height:46vh}footer span{font-size:1.16em}
 @media(max-aspect-ratio:1/1){a.web b{width:32vw}}
 dialog{background:radial-gradient(ellipse at top left,color-mix(in srgb,var(--theme-left,#292041) 72%,transparent),transparent 62%),radial-gradient(ellipse at bottom right,color-mix(in srgb,var(--theme-right,#0d363a) 67%,transparent),transparent 60%),var(--theme-base,#090c14)}
 dialog.blackout{background:#000}
 small,em{color:color-mix(in srgb,var(--theme-ice,#a8e8de) 84%,#fff)}a:focus b,a:hover b,button:focus{outline:none;transform:none}a:focus-visible b,button:focus-visible{outline:3px solid var(--theme-ice,#a8e8de);outline-offset:-3px;transform:none}
 button{background:linear-gradient(#ffffff22 0%,#ffffff08 47%,#0003 49%,#0005),color-mix(in srgb,var(--theme-right,#0d363a) 24%,#162239);border-color:color-mix(in srgb,var(--theme-ice,#a8e8de) 32%,transparent);box-shadow:inset 0 1px #ffffff37}
 a.web b{background:radial-gradient(ellipse at 83% 8%,color-mix(in srgb,hsl(var(--h) 51% 47%) 67%,var(--theme-left,#292041)),transparent 72%),linear-gradient(150deg,#29364d,#12192a);border:1px solid color-mix(in srgb,var(--theme-ice,#a8e8de) 24%,transparent)}b:after{content:"";position:absolute;inset:0;background:linear-gradient(160deg,#ffffff38,transparent 48%);pointer-events:none}</style><dialog><header><strong>ELYSIUM</strong><small></small><button>Home</button><button>Original</button></header><main></main><footer><button>Previous</button><span></span><button>Next</button></footer></dialog>`;
 const get=s=>root.querySelector(s),modal=get('dialog'),grid=get('main');
 for(const [k,v] of Object.entries(theme)){modal.style.setProperty('--theme-'+k,v)}
 if(blackout)modal.classList.add('blackout');

 const [home,original,prev,next]=root.querySelectorAll('button');
 get('small').textContent=playSearch?'Play · '+(playMode?.label||'Tools'):household?'Our services':'Open web';
 const more=document.createElement('button');
 if(!household&&term&&!google){
  more.textContent='More sources';original.before(more);
  more.onclick=async()=>{
   // Only send the title to a second engine on an explicit request.
   const query='"'+term+'" streaming watch online -youtube -imdb -trailer';
   try{await chrome.runtime.sendMessage({type:'stash',term,rows})}catch{}
   location.assign('https://www.google.com/search?'+new URLSearchParams({q:query,elysium:'results',scope:'open',et:term,hl:'en'})+'#'+nextTheme)
  }
 }
 let page=0,oldTitle=document.title;
 // Switching views leaves the source page intact and preserves grid position.
 const back=document.createElement('button');
 back.textContent='Elysium';back.style.cssText='position:fixed;bottom:24px;right:24px;z-index:2147483647;border-radius:32px;background:#262339;color:white;padding:14px 24px;font:600 18px system-ui;cursor:pointer';
 back.hidden=true;root.append(back);
 home.onclick=()=>window.close();
 original.onclick=()=>{
  modal.close();syncGamepad();document.documentElement.classList.add('etv-original');
  document.title=oldTitle;back.hidden=false;back.focus()
 };
 back.onclick=()=>{
  back.hidden=true;document.documentElement.classList.remove('etv-original');
  document.title='Elysium';modal.showModal();draw(page);syncGamepad()
 };
 modal.oncancel=e=>{e.preventDefault();home.click()};
 function draw(n){
  page=n;grid.replaceChildren();
  for(const row of rows.slice(n*8,n*8+8)){
   const a=document.createElement('a');a.href=row.url;a.rel='noreferrer noopener';a.target='_blank';
   const icon=document.createElement('b'),name=document.createElement('span'),caption=document.createElement('em');
   const idx=providers.findIndex(d=>row.host===d||row.host.endsWith('.'+d));
   const branded=household&&idx>=0;
   a.className=branded?'app':'web';
   icon.style.setProperty('--h',150+[...row.host].reduce((v,c)=>(v*31+c.charCodeAt(0))%175,0));
   icon.innerHTML='<svg viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="21" fill="none" stroke="white" stroke-width="2"/><path fill="white" d="M19 14L35 24L19 34Z"/></svg>';
   name.textContent=playSearch?row.title:branded?names[idx]:row.host;caption.textContent=playSearch?row.host:row.title;
   a.title=row.host+' — '+row.title;
   const capture=()=>chrome.runtime.sendMessage({type:'history:record',kind:'watch',title:term||row.title,url:row.url}).catch(()=>{});
   if(!playSearch){a.addEventListener('click',capture);a.addEventListener('auxclick',e=>{if(e.button===1)capture()})}
   a.append(icon,name,caption);grid.append(a)
  }
  prev.disabled=!n;next.disabled=(n+1)*8>=rows.length;
  get('footer span').textContent=(n+1)+' / '+Math.ceil(rows.length/8);
  if(grid.firstChild)grid.firstChild.focus();else {get("footer span").textContent=playSearch?"Finding game resources…":"Finding streams…";original.focus()}modal.scrollTop=0
 }
 prev.onclick=()=>draw(page-1);next.onclick=()=>draw(page+1);
 modal.showModal();document.documentElement.classList.add('etv-ready');document.title='Elysium';draw(0);
 // Respond to DOM changes, including late results, without a fixed startup delay.
 let collectTimer=0;
 function refresh(){
  clearTimeout(collectTimer);collectTimer=0;
  const hits=collect();
  if(!hits.length||hits.length<=rows.length)return;
  const selected=root.activeElement?.href;
  rows=hits;
  if(modal.open){
   const pos=rows.findIndex(x=>x.url===selected);
   draw(pos<0?page:Math.floor(pos/8));
   if(pos>=0)grid.children[pos%8].focus()
  }
 }
 const obs=new MutationObserver(()=>{if(!collectTimer)collectTimer=setTimeout(refresh,120)});
 obs.observe(document.documentElement,{childList:true,subtree:true});
 refresh();
 if(google&&!household&&!playSearch){
  chrome.runtime.sendMessage({type:'take',term}).then(items=>{
   if(items?.length){carried=items;refresh();get('small').textContent='Open web · Combined'}
  }).catch(()=>{})
 }
 setTimeout(()=>{if(!rows.length)get('footer span').textContent='No matches yet. Select Original to check the page.'},5500);
 setTimeout(()=>{obs.disconnect();clearTimeout(collectTimer)},30000);

 // Directional focus works with touch, keyboards and standard gamepads.
 function action(k){
  const current=root.activeElement,items=[...grid.children],i=items.indexOf(current);
  const cols=matchMedia('(max-aspect-ratio:1/1)').matches?2:4;
  if(k==='Enter')return current?.click();
  if(k==='Escape')return home.click();
  if(i<0){
   if(k==='Down'||k==='Up')return items[0]?.focus();
   const controls=[home,more,original,prev,next].filter(x=>x.isConnected&&!x.disabled);
   return controls[controls.indexOf(current)+(k==='Right'?1:-1)]?.focus()
  }
  const j=i+({Up:-cols,Down:cols,Left:-1,Right:1}[k]);
  if(items[j])items[j].focus();
  else if(j<0&&k==='Up')home.focus();
  else if(j<0&&!prev.disabled)prev.click();
  else if(j>=items.length&&!next.disabled)next.click();
  else if(j>=items.length&&!prev.disabled)prev.focus()
 }
 modal.onkeydown=e=>{
  if(!/^Arrow|^Enter$|^Escape$/.test(e.key))return;
  e.preventDefault();e.stopPropagation();action(e.key.replace('Arrow',''))
 };
 let last=[],padTimer=0;
 function syncGamepad(){
  clearTimeout(padTimer);
  if(!host.isConnected||!modal.open||!document.hasFocus()||document.hidden){last=[];return}
  let pad;try{pad=Array.from(navigator.getGamepads?.()||[]).find(p=>p?.mapping==='standard')}catch{}
  if(!pad){last=[];return}
  const now=[0,1,12,13,14,15].map(i=>!!pad.buttons[i]?.pressed);
  now.forEach((v,i)=>{if(v&&!last[i])action(['Enter','Escape','Up','Down','Left','Right'][i])});
  last=now;padTimer=setTimeout(syncGamepad,now.some(Boolean)?44:80);
 }
 for(const type of ['gamepadconnected','gamepaddisconnected','focus','blur'])addEventListener(type,syncGamepad);
 document.addEventListener('visibilitychange',syncGamepad);
 syncGamepad();
}
})();
