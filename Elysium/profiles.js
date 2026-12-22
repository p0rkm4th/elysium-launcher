/* Portable tab manifests; values are data, never HTML, file paths, or commands. */
(function(){
'use strict';
const KINDS=['watch','play','work'];
const BUILTIN={
 watch:[
 ['netflix','Netflix','https://www.netflix.com/browse','N','#8c162b'],
 ['youtube','YouTube','https://www.youtube.com/tv','▶','#a81429'],
 ['prime','Prime Video','https://www.amazon.com/gp/video/storefront','PR','#005486'],
 ['hulu','Hulu','https://www.hulu.com','HU','#0a6c4d'],
 ['disney','Disney+','https://www.disneyplus.com','D+','#123585'],
 ['max','HBO Max','https://www.hbomax.com','MAX','#584379'],
 ['apple','Apple TV','https://tv.apple.com','TV','#343e52'],
 ['music','Apple Music','https://music.apple.com','♫','#9a2743'],
 ['pandora','Pandora','https://www.pandora.com','P','#2346ad'],
 ['channelsurfer','Channel Surfer','https://channelsurfer.tv/','CS','#20596a'],
 ['peacock','Peacock','https://www.peacocktv.com/watch/home','P','#10121b']],
 play:[
 ['xbox','Xbox','https://www.xbox.com/remoteplay','XB','#166230'],
 ['ps5','PlayStation 5','elysium://ps5','PS','#134db2'],
 ['steam','Steam Link','elysium://steam','ST','#165a88'],
 ['moon','Moonlight','elysium://moon','☾','#5543a0'],
 ['retro','RetroArch','elysium://retro','RA','#883959'],
 ['dolphin','Dolphin','elysium://dolphin','DO','#126586'],
 ['ps2','PCSX2','elysium://ps2','PS2','#4a468f'],
 ['psp','PPSSPP','elysium://psp','PSP','#285c72'],
 ['flashpoint','Flashpoint','https://flashpointarchive.org/downloads','FP','#685529'],
 ['joto','JoTo Party','https://joto.games/','JT','#683d78']]
};
for(const tab of ['watch','play']){BUILTIN[tab]=Object.freeze(BUILTIN[tab].map(Object.freeze))}Object.freeze(BUILTIN);
const FORMAT='elysium.tabs', MAX_BYTES=262144;
function string(value,max){
 if(typeof value!=='string')return '';
 return [...value.replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g,' ').normalize('NFC').trim()].slice(0,max).join('');
}
function url(value){
 if(typeof value!=='string'||value.length>1600)return '';
 try{
  const u=new URL(value);
  if(!['http:','https:'].includes(u.protocol)||u.username||u.password||!u.hostname)return '';
  u.hash='';
  for(const key of [...u.searchParams.keys()])if(/(?:token|secret|password|api[-_]?key|session|auth|access[-_]?key|^key$|^code$|^sig(?:nature)?$)/i.test(key))u.searchParams.delete(key);
  return u.href;
 }catch{return ''}
}
const labels={watch:'Watch',play:'Play',work:'Work'};
function newProfile(work=false){return {format:FORMAT,version:1,tabs:['watch','play','work'].map(id=>({id,label:labels[id],enabled:id!=='work'||work,shortcuts:[]})),settings:{}}}
const safeSettings={
 theme:x=>typeof x==='string'&&/^[a-z0-9-]{1,36}$/i.test(x)?x:undefined,
 navStyle:x=>['pill','rail','tiles'].includes(x)?x:undefined,
 effects:x=>['adaptive','low','balanced','still','full','quiet','eco'].includes(x)?x:undefined,
 motion:x=>['off','ribbon','aurora','stars','rain'].includes(x)?x:undefined,
 artwork:x=>['adaptive','compact','uhd','full','auto'].includes(x)?x:undefined,
 wallpaperDetail19:x=>['auto','compact','uhd'].includes(x)?x:undefined,
 motionOpacity:x=>typeof x==='number'&&x>=.1&&x<=.8?x:undefined,
 delay:x=>Number.isInteger(x)&&x>=1&&x<=180?x:undefined,
 interval:x=>Number.isInteger(x)&&x>=10&&x<=3600?x:undefined,
 mode:x=>Number.isInteger(x)&&x>=0&&x<=20?x:undefined,
 military:x=>typeof x==='boolean'?x:undefined,
 library:x=>typeof x==='boolean'?x:undefined
};
function decode(raw){
 if(!raw||raw.format!==FORMAT||raw.version!==1||!Array.isArray(raw.tabs)||!raw.tabs.length||raw.tabs.length>3)throw Error('Not an Elysium v1 tab backup.');
 const seen=new Set();
 const tabs=raw.tabs.map(tab=>{
  if(!tab||!KINDS.includes(tab.id)||seen.has(tab.id)||!Array.isArray(tab.shortcuts)||tab.shortcuts.length>100)
   throw Error('A tab is duplicated, malformed, or has more than 100 shortcuts.');
  seen.add(tab.id);
  const shortcuts=tab.shortcuts.map(item=>{
   const name=string(item?.name,60),link=url(item?.url);
   if(!name||!link)throw Error('A shortcut needs a name and an HTTP(S) address without credentials.');
   return {name,url:link,icon:string(item.icon,7),hidden:!!item.hidden,kind:tab.id==='work'&&item.kind==='node'?'node':'link'};
  });
  const out={id:tab.id,label:labels[tab.id],enabled:tab.id==='work'?tab.enabled!==false:true,shortcuts};
  if(tab.id==='work'&&tab.slots&&typeof tab.slots==='object'&&!Array.isArray(tab.slots)){
   out.slots=Object.create(null);
   for(const [name,link] of Object.entries(tab.slots).slice(0,100)){
    if(name!==string(name,60)||['__proto__','prototype','constructor'].includes(name))continue;
    const safe=url(link);if(safe||link==='')out.slots[name]=safe;
   }
  }
  return out;
 });
 const settings={};
 for(const [key,validate] of Object.entries(safeSettings)){
  const value=validate(raw.settings?.[key]);if(value!==undefined)settings[key]=value;
 }
 return {format:FORMAT,version:1,tabs,settings};
}
function parse(text){
 if(typeof text!=='string'||new TextEncoder().encode(text).length>MAX_BYTES)throw Error('This backup is too large.');
 return decode(JSON.parse(text));
}
function merge(base,patch){
 base=decode(base);patch=decode(patch);
 const tabs=KINDS.map(id=>patch.tabs.find(t=>t.id===id)||base.tabs.find(t=>t.id===id)||newProfile().tabs.find(t=>t.id===id));
 return decode({...base,tabs,settings:{...base.settings,...patch.settings}});
}
function download(profile,part){
 const data=decode(profile);
 if(part){data.tabs=data.tabs.filter(t=>t.id===part);data.settings={};if(!data.tabs.length)throw Error('Unknown tab.')}
 const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json'}));
 link.download='Elysium-'+(part||'all-tabs')+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000);
}
const api={BUILTIN,newProfile,decode,parse,merge,url,download,MAX_BYTES};
if(typeof module==='object')module.exports=api;else window.ElysiumProfiles=api;
})();
