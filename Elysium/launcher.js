(function(){
'use strict';
const P=ElysiumProfiles,$=s=>document.querySelector(s),main=$('main');
const node=(tag,label,cls)=>{const n=document.createElement(tag);if(label)n.textContent=label;if(cls)n.className=cls;return n};
const btn=(label,fn)=>{const b=node('button',label);b.type='button';b.onclick=fn;return b};
const KEY='elysium.public.profile.v1',USE='elysium.public.usage.v1';
const get=(key)=>{try{return JSON.parse(localStorage.getItem(key))}catch{return null}};
let profile=P.newProfile();for(const candidate of [window.ElysiumSetup,get(KEY)])if(candidate)try{profile=P.merge(profile,candidate)}catch{}
let usage=get(USE)||{},active='watch',idleTime=0,idleDue=0,drawTimer=0,idleStarted=0,clockTimer=0;
const media=matchMedia('(prefers-reduced-motion: reduce)');
const modes=[['abyss','Abyss','#33355a','#164e55','#b0e7f0'],['obsidian','Obsidian','#442049','#2a3258','#f1bfef'],['stygian','Stygian','#572839','#533139','#efcfa1'],['glacier','Glacier','#22415e','#185068','#c7f7ff'],['viridian','Viridian','#23493a','#27552b','#cdf5b4'],['blackout','Total Blackout','#101015','#24242a','#aaaab1']];
const defaults={theme:'abyss',delay:5,mode:9,military:false,effects:'adaptive',library:false};
const pref=k=>profile.settings[k]??defaults[k];
const tab=id=>profile.tabs.find(x=>x.id===id), grids={watch:$('#tiles'),play:$('#games'),work:$('#adminTiles')}, keys={watch:$('#watch'),play:$('#play'),work:$('#admin')};
const glyphs={
 watch:'<path d="M4 5v14l10-7zM17 6v12m4-12v12"/>',play:'<path d="M7 8h10c3 0 5 3 5 7 0 2-2 3-4 1l-2-2H8l-2 2c-2 2-4 1-4-1 0-4 2-7 5-7zm0 1v4m-2-2h4m7 0h.01m3 1h.01"/>',
 admin:'<path d="M3 4h13v11H3zm3 15h7m-4-4v4m9-15h4v15h-4zm2 4h.01m0 4h.01m0 4h.01"/>',
 search:'<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 5 5"/>',
 web:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c4 4 4 14 0 18-4-4-4-14 0-18"/>',
 services:'<path d="m3 11 9-7 9 7m-2-1v10H5V10m5 10v-6h4v6"/>',
 idle:'<path d="M20 14A9 9 0 0 1 10 4a9 9 0 1 0 10 10Z"/>',theme:'<path d="M12 2a10 10 0 1 0 0 20q3 0 2-3t3-4q6 0 5-5A10 10 0 0 0 12 2M7 10h1m3-4h1m4 3h1"/>',
 connect:'<path d="M7 2h10q1 0 1 2v16q0 2-1 2H7q-1 0-1-2V4q0-2 1-2M11 18h2"/>',
 setup:'<path d="M3 7h5m4 0h9M3 17h10m4 0h4M8 4h4v6H8ZM13 14h4v6h-4Z"/>'
};
function icon(b,name){
 const t=document.createElement('template');
 t.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">'+glyphs[name]+'</svg>';
 b.replaceChildren(t.content);
}
for(const id of ['watch','play','admin','idle','theme','connect','setup'])icon($('#'+id),id);
icon($('#find'),'search');
function store(next=profile){const valid=P.decode(next);localStorage.setItem(KEY,JSON.stringify(valid));profile=valid}
function markUsage(name){usage[name]=Math.min(999999,(Number(usage[name])||0)+1);try{localStorage.setItem(USE,JSON.stringify(usage))}catch{}}
function makeTile(data){
 const a=node('a',null,'tile26'+(data.builtin?' default26':''));a.href=data.url;a.title=data.name;a.setAttribute('aria-label',data.name);
 if(!data.url.startsWith('elysium:')){a.target='_blank';a.rel='noopener noreferrer'}
 a.style.setProperty('--tile',data.color||'#375572');
 const mark=node('span',data.icon||(data.kind==='node'?'◇':data.name.slice(0,2)));
 const brand=data.builtin?{'https://flashpointarchive.org/downloads':'flashpoint'}[data.url]:null;
 if(brand){
  mark.dataset.playBrand=brand;
  const img=node('img');img.src='icons/brands/'+brand+'.svg';img.alt='';img.decoding='async';
  mark.replaceChildren(img);
 }
 mark.setAttribute('aria-hidden','true');
 a.append(mark,node('span',data.name,'title26'));
 a.addEventListener('click',()=>markUsage(data.name));a.addEventListener('auxclick',e=>{if(e.button===1)markUsage(data.name)});
 return a;
}
function render(id){
 const seed=(P.BUILTIN[id]||[]).map(([,name,url,icon,color])=>({name,url,icon,color,builtin:true}));
 const extras=[...tab(id).shortcuts];
 if(id==='work')for(const [name,url] of Object.entries(tab(id).slots||{}))if(url&&!extras.some(x=>x.name===name&&x.url===url))extras.push({name,url,kind:'node'});
 const items=[...seed,...extras.filter(x=>!x.hidden)];
 const sorted=items.map((x,i)=>[x,i]).sort((a,b)=>(Number(usage[b[0].name])||0)-(Number(usage[a[0].name])||0)||a[1]-b[1]);
 grids[id].replaceChildren(...sorted.map(([x])=>makeTile(x)));
 if(!items.length){const empty=btn('Add a Work shortcut',()=>openSettings('work'));empty.classList.add('empty26');grids[id].append(empty)}
}
function switchTab(id){
 if(id==='work'&&!tab('work').enabled)id='watch';
 active=id;keys.work.hidden=!tab('work').enabled;
 for(const k of Object.keys(keys))keys[k].setAttribute('aria-pressed',String(id===k));
 grids.watch.hidden=id!=='watch';grids.play.hidden=id!=='play';$('#adminView').hidden=id!=='work';$('#search').hidden=id!=='watch';
 render(id);document.dispatchEvent(new Event('elysium:view'));
}
for(const id of Object.keys(keys)){keys[id].onclick=()=>switchTab(id);ElysiumTileFit(grids[id],id)}
function setTheme(){
 const theme=modes.some(x=>x[0]===pref('theme'))?pref('theme'):'abyss';
 document.body.dataset.theme=theme;
}
function setScope(){const b=$('#scope'),on=pref('library');b.setAttribute('aria-label','Search scope: '+(on?'Our services':'Open web'));b.title=b.getAttribute('aria-label');b.setAttribute('aria-pressed',String(on));icon(b,on?'services':'web')}
$('#scope').onclick=()=>{profile.settings.library=!pref('library');store();setScope()};
$('#search').onsubmit=e=>{
 e.preventDefault();
 const title=$('#term').value.trim().replaceAll('"','');
 if(!title)return;
 const providers='(site:netflix.com/title OR site:disneyplus.com OR site:hulu.com OR site:hbomax.com OR site:primevideo.com/detail OR site:amazon.com/gp/video OR site:tv.apple.com OR site:music.apple.com OR site:pandora.com)';
 const query=pref('library')?new URLSearchParams({q:'"'+title+'" '+providers,elysium:'results',et:title,hl:'en'})
 :new URLSearchParams({text:title+' watch online',elysium:'results',et:title});
 const css=getComputedStyle(document.body),p=new URLSearchParams({title,skin:document.body.dataset.theme});
 for(const k of ['base','left','right','ice'])p.set(k,css.getPropertyValue('--'+k).trim());
 window.open((pref('library')?'https://www.google.com/search?':'https://yandex.com/search/?')+query+'#'+p,'_blank','noopener,noreferrer');
};
const settings=$('#settings'), content=$('#settingsContent');
let editing='work';
const label=(caption,el)=>{const l=node('label');l.append(el,document.createTextNode(' '+caption));return l};
function openSettings(id='work'){
 editing=id;content.replaceChildren();
 const status=node('p',null,'status26');status.setAttribute('role','status');
 const enabled=node('input');enabled.type='checkbox';enabled.checked=tab('work').enabled;
 enabled.onchange=()=>{tab('work').enabled=enabled.checked;store();switchTab(active);status.textContent=enabled.checked?'Work enabled.':'Work hidden.'};
 const opts=node('div',null,'panel26');
 const delay=node('input');delay.type='number';delay.min='1';delay.max='180';delay.value=pref('delay');
 delay.setAttribute('aria-label','Idle delay in minutes');delay.onchange=()=>{if(delay.reportValidity()){profile.settings.delay=Number(delay.value);store();scheduleIdle()}};
 const clock=node('input');clock.type='checkbox';clock.checked=pref('military');clock.onchange=()=>{profile.settings.military=clock.checked;store();setClock()};
 opts.append(label('Enable Work',enabled),label('Idle delay (min)',delay),label('24-hour time',clock));
 const chooser=node('select');chooser.setAttribute('aria-label','Tab to edit');
 for(const t of profile.tabs)chooser.add(new Option(t.label,t.id));
 chooser.value=editing;chooser.onchange=()=>openSettings(chooser.value);
 const rows=node('ul');
 for(const [i,item] of tab(editing).shortcuts.entries()){
  const li=node('li');li.append(node('span',item.name),btn('Remove',()=>{tab(editing).shortcuts.splice(i,1);store();switchTab(active);openSettings(editing)}));rows.append(li);
 }
 if(editing==='work')for(const [name,url] of Object.entries(tab('work').slots||{})){
  const li=node('li');li.append(node('span',name+(url?'':' · No address')),btn('Remove',()=>{delete tab('work').slots[name];store();switchTab(active);openSettings(editing)}));rows.append(li);
 }
 const form=node('form'),name=node('input'),address=node('input'),mark=node('input'),add=node('button','Add shortcut');
 name.required=true;name.maxLength=60;name.placeholder='Shortcut name';name.setAttribute('aria-label','Shortcut name');
 address.required=true;address.type='url';address.placeholder='https://…';address.setAttribute('aria-label','Shortcut URL');
 mark.maxLength=7;mark.placeholder='Icon (optional)';mark.setAttribute('aria-label','Shortcut icon');
 form.append(name,address,mark,add);
 form.onsubmit=e=>{
  e.preventDefault();
  const url=P.url(address.value);if(!url){status.textContent='Use an HTTP(S) address without credentials.';return}
  try{
   const next=structuredClone(profile),t=next.tabs.find(x=>x.id===editing);
   t.shortcuts.push({name:name.value,url,icon:mark.value,kind:editing==='work'?'node':'link'});
   t.enabled=true;store(next);switchTab(active);openSettings(editing);
  }catch(ex){status.textContent=ex.message}
 };
 const actions=node('div',null,'actions26'),file=node('input');file.type='file';file.accept='.json,application/json';file.hidden=true;
 file.onchange=async()=>{
  try{
   const selection=file.files[0];if(!selection)return;
   if(selection.size>P.MAX_BYTES)throw Error('This backup is too large.');
   const incoming=P.parse(await selection.text());const list=incoming.tabs.map(x=>x.label).join(', ');
   if(!confirm('Replace the saved shortcuts for '+list+'? Other tabs are kept.'))return;
   store(P.merge(profile,incoming));setTheme();setScope();switchTab(active);openSettings(editing);
   $('#settingsContent .status26').textContent='Restored '+list+'.';
  }catch(ex){status.textContent='Import stopped: '+ex.message}
  finally{file.value=''}
 };
 actions.append(btn('Export all tabs',()=>P.download(profile)),btn('Export this tab',()=>P.download(profile,editing)),btn('Import backup',()=>file.click()),file);
 content.append(opts,chooser,form,rows,actions,node('p','Backups can contain private shortcut addresses. They do not include browser history or passwords.'),status);
 if(!settings.open)settings.showModal();
}
$('#setup').onclick=()=>openSettings(active==='work'?'work':active);
for(const b of document.querySelectorAll('[data-close]'))b.onclick=()=>b.closest('dialog').close();
$('#theme').onclick=()=>{
 const panel=$('#palettes');
 panel.replaceChildren(...modes.map(([id,name,...colors])=>{
  const b=btn(name,()=>{profile.settings.theme=id;store();setTheme();$('#picker').close()});
  b.setAttribute('aria-pressed',String(document.body.dataset.theme===id));
  const swatch=node('i');swatch.style.background='linear-gradient(90deg,'+colors.map((x,i)=>x+' '+(i*33.333)+'% '+((i+1)*33.333)+'%').join(',')+')';
  b.append(swatch);return b;
 }));
 $('#picker').showModal();
};
$('#connect').onclick=()=>{
 const links=P.BUILTIN.watch.map(([,name,url])=>{const a=node('a',name);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a});
 $('#providerLinks').replaceChildren(...links);$('#connectPanel').showModal();
};
const overlay=$('#idleOverlay'),canvas=$('#city');
let ctx,idlePalette,idleTones;
function drawCity(){
 clearTimeout(drawTimer);
 if(overlay.hidden||document.hidden)return;
 const mode=pref('effects'),cap=mode==='balanced'?640:(mode==='low'?480:576);
 const w=Math.min(cap,innerWidth),h=Math.max(1,Math.round(Math.min(550,w*innerHeight/innerWidth)*.76));
 if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
 ctx ||= canvas.getContext('2d');
 if(!ctx)return;
 const still=media.matches||mode==='still',age=still?0:(performance.now()-idleStarted)/1000;
 const palette=idlePalette||(idlePalette=ElysiumGlance.colors()),layers=ElysiumGlance.getLayers(palette,drawCity);
 ctx.imageSmoothingEnabled=false;ctx.clearRect(0,0,w,h);
 for(const [i,c] of layers.entries()){
  const width=Math.round(w*(innerWidth<650?9:6.3)),height=Math.floor(h*(i?1:.74));
  const offset=Math.floor(age*width/(i?309:438))%width;
  for(let x=0,s=offset;x<w;s=0){const span=Math.min(width-s,w-x);ctx.drawImage(c,s*c.width/width,0,span*c.width/width,c.height,x,h-height-(i?0:h*.24),span,height);x+=span}
 }
 const tones=idleTones||(idleTones=ElysiumGlance.actors(palette));
 for(let i=0;i<7;i++){
  const x=Math.floor(((w*(i+.3)/7+age*(i%2?1.8:-1.3))%w+w)%w),y=Math.floor(h*(.634+(i%3)*.018));
  const stride=Math.floor(age*2+i)%2;
  ctx.fillStyle=tones.shadow;ctx.fillRect(x-1,y+4,6,1);
  ctx.fillStyle=tones.souls[i];ctx.fillRect(x,y-2,2,2);ctx.fillRect(x-1,y,4,3);ctx.fillRect(x+stride,y+3,2,1);
 }

 for(let i=0;i<4;i++){
  const x=Math.floor((w*(i+.4)/4+age*(3+i*.3))%w),y=Math.floor(h*(.79+i*.052));
  ctx.fillStyle=tones.hull;ctx.fillRect(x,y,14,3);ctx.fillStyle=tones.rim;ctx.fillRect(x,y,14,1);
  ctx.fillStyle=tones.shadow;ctx.fillRect(x+4,y-6,3,6);ctx.fillStyle=tones.lantern;ctx.fillRect(x+8,y-2,2,2);
 }
 if(!still)drawTimer=setTimeout(drawCity,mode==='low'?250:166);
}
function setClock(){
 const now=new Date(),text=now.toLocaleTimeString([], {hour:'numeric',minute:'2-digit',hour12:!pref('military')});
 $('#topClock').textContent=text;$('#idleClock').textContent='⌛ '+text;
}
function runClock(){clearTimeout(clockTimer);if(document.hidden)return;setClock();clockTimer=setTimeout(runClock,60030-Date.now()%60000)}
function startIdle(){if(document.hidden||document.querySelector('dialog[open]'))return;clearTimeout(idleTime);idleTime=0;overlay.hidden=false;main.inert=true;idleStarted=performance.now();idlePalette=idleTones=null;setClock();drawCity()}
function wake(){if(overlay.hidden)return;overlay.hidden=true;main.inert=false;clearTimeout(drawTimer);canvas.width=canvas.height=1;$('#idle').focus({preventScroll:true});scheduleIdle()}
function idleCheck(){
 idleTime=0;
 if(!overlay.hidden||document.hidden)return;
 const remaining=idleDue-performance.now();
 if(remaining>0){idleTime=setTimeout(idleCheck,Math.ceil(remaining));return}
 startIdle();
}
function scheduleIdle(){
 if(!overlay.hidden||document.hidden)return;
 const delay=(Number(pref('delay'))||5)*60000;
 idleDue=performance.now()+delay;
 if(!idleTime)idleTime=setTimeout(idleCheck,delay);
}
$('#idle').onclick=startIdle;$('#wake').onclick=wake;
addEventListener('resize',drawCity,{passive:true});media.addEventListener('change',drawCity);
document.addEventListener('visibilitychange',()=>{
 if(document.hidden){clearTimeout(drawTimer);clearTimeout(idleTime);idleTime=0;clearTimeout(clockTimer);return}
 runClock();drawCity();scheduleIdle();
});
for(const dialog of document.querySelectorAll('dialog'))dialog.addEventListener('close',scheduleIdle);
for(const ev of ['pointerdown','pointermove','wheel','keydown'])document.addEventListener(ev,scheduleIdle,{passive:true});
function move(dx,dy){
 const start=document.activeElement;if(!start||start===document.body){keys[active]?.focus();return}
 const area=document.querySelector('dialog[open]')||main,l=start.getBoundingClientRect();let best,score=Infinity;
 for(const e of area.querySelectorAll('a[href],button,input,select,summary')){
  if(e===start||e.disabled||!e.getClientRects().length||e.tabIndex<0)continue;
  const r=e.getBoundingClientRect(),x=r.x+r.width/2-l.x-l.width/2,y=r.y+r.height/2-l.y-l.height/2;
  const along=x*dx+y*dy,across=Math.abs(dx?y:x);if(along<=3)continue;
  const s=along+across*3.3+(dx&&across>Math.max(l.height,r.height)*.64?400:0);
  if(s<score){best=e;score=s}
 }
 best?.focus();
}
const directions={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
document.addEventListener('keydown',e=>{
 if(!overlay.hidden){e.preventDefault();wake();return}
 if(directions[e.key]&&!e.target.matches?.('input,select,textarea')){e.preventDefault();move(...directions[e.key])}
});
let padLoop=0,previous=[];
function pad(){
 clearTimeout(padLoop);
 const g=Array.from(navigator.getGamepads?.()||[]).find(p=>p?.mapping==='standard');
 if(g&&!document.hidden){
  const now=g.buttons.map(b=>b.pressed);
  for(const [i,dir] of [[12,[0,-1]],[13,[0,1]],[14,[-1,0]],[15,[1,0]]])
   if(now[i]&&!previous[i]){if(!overlay.hidden)wake();else move(...dir);scheduleIdle()}
  if(now[0]&&!previous[0]){if(!overlay.hidden)wake();else document.activeElement?.click();scheduleIdle()}
  if(now[1]&&!previous[1]){if(!overlay.hidden)wake();else document.querySelector('dialog[open]')?.close()}
  previous=now;padLoop=setTimeout(pad,90);
 }
}
addEventListener('gamepadconnected',pad);addEventListener('gamepaddisconnected',pad);document.addEventListener('visibilitychange',pad);
switchTab('watch');setScope();setTheme();runClock();scheduleIdle();
})();
