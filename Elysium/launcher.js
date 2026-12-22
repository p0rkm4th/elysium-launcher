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
const morePalettes=[
 ['prism','Midnight Prism','#533867','#1e5b71','#b8f0ff'],
 ['ember','Ember Glass','#713c35','#4f253d','#ffcab1'],
 ['ultraviolet','Ultraviolet','#513378','#332451','#e2c8ff'],
 ['meridian','Blue Meridian','#294c74','#234566','#bddefe'],
 ['seafoam','Sea Glass','#215451','#233b53','#b4ffe9'],
 ['obsidian-gold','Obsidian Gold','#514132','#292834','#ffe2a5'],
 ['rose-quartz','Rose Quartz','#694157','#442e65','#ffcee9'],
 ['black-ice','Black Ice','#203952','#1c293e','#e2f9ff'],
 ['lunar','Lunar Graphite','#474c5c','#303043','#e8e6f3'],
 ['hematite','Hematite','#5d2639','#352433','#ffbfce'],
 ['deep-jade','Deep Jade','#1b4d40','#263e4e','#a9f5d6'],
 ['twilight','Twilight Mirror','#372f70','#21394d','#d4ddff'],
];
morePalettes.push(
 ["theme37-1", "Cyberpunk · Neon Crossfire", "#5c5c2f", "#6e3041", "#f2c7cb"],
 ["theme37-2", "Cyberpunk · Electric Streets", "#372f5c", "#306e68", "#c7eef2"],
 ["theme37-3", "Cyberpunk · Sunset in Night City", "#4c5c2f", "#6e3430", "#f2d2c7"],
 ["theme37-4", "God of War · Lake of Nine", "#3e2f5c", "#306a6e", "#c7e7f2"],
 ["theme37-5", "God of War · Torch Against the Storm", "#515c2f", "#6e3032", "#f2cdc7"],
 ["theme37-6", "God of War · Realm Rift", "#472f5c", "#305e6e", "#c7dff2"],
 ["theme37-7", "Halo · Red Team Landing", "#475c2f", "#6e3b30", "#f2d6c7"],
 ["theme37-8", "Halo · Crimson Encounter", "#5c582f", "#6e3046", "#f2c7ce"],
 ["theme37-9", "Halo · Fireteam Muster", "#5c582f", "#6e3046", "#f2c7ce"],
 ["theme37-10", "Forza · Hangar Run", "#475c2f", "#6e3c30", "#f2d7c7"],
 ["theme37-11", "Forza · Thunder on the Trail", "#452f5c", "#30606e", "#c7e1f2"],
 ["theme37-12", "Forza · Night Drift", "#5c542f", "#6e304c", "#f2c7d2"],
 ["theme37-13", "Valheim · The Longship", "#3b2f5c", "#306e6d", "#c7ebf2"],
 ["theme37-14", "Valheim · Blue Torch Crypt", "#442f5c", "#30626e", "#c7e2f2"],
 ["theme37-15", "Valheim · Lanterns in the Mist", "#2f4c5c", "#306e35", "#c7f2d2"],
 ["theme37-16", "Portal · Aperture Elevator", "#3e2f5c", "#30696e", "#c7e7f2"],
 ["theme37-17", "Portal · Incinerator", "#5b5c2f", "#6e3041", "#f2c7ca"],
 ["theme37-18", "Portal · The Old Facility", "#3e2f5c", "#306b6e", "#c7e8f2"],
 ["theme37-19", "The Witcher · Embers in the Hollow", "#595c2f", "#6e303d", "#f2c7c8"],
 ["theme37-20", "The Witcher · Market Gate", "#405c2f", "#6e4530", "#f2ddc7"],
 ["theme37-21", "The Witcher · Mountain Dusk", "#4f5c2f", "#6e3030", "#f2cfc7"],
 ["theme37-22", "Resident Evil · A Road to Valdelobos", "#312f5c", "#306e60", "#c7f2f1"],
 ["theme37-23", "Resident Evil · Cabin in the Dark", "#465c2f", "#6e3d30", "#f2d8c7"],
 ["theme37-24", "Resident Evil · Lantern Passage", "#435c2f", "#6e4130", "#f2dbc7"],
 ["theme37-25", "Tomb Raider · Festival of Lights", "#4a5c2f", "#6e3830", "#f2d4c7"],
 ["theme37-26", "Tomb Raider · Moonlit Descent", "#352f5c", "#306e66", "#c7f0f2"],
 ["theme37-27", "Tomb Raider · Jaguar Canopy", "#2f375c", "#306e52", "#c7f2e7"],
 ["theme37-28", "Cult of the Lamb · Stained Glass Ritual", "#5b5c2f", "#6e3040", "#f2c7c9"],
 ["theme37-29", "Cult of the Lamb · Crimson Altar", "#5c422f", "#6e3065", "#f2c7e4"],
 ["theme37-30", "Cult of the Lamb · Blue Anchordeep", "#2f335c", "#306e57", "#c7f2ea"],
 ["theme37-31", "Silent Hill · Empty Main Street", "#505c2f", "#6e3031", "#f2cec7"],
 ["theme37-32", "Silent Hill · James in the Dark", "#515c2f", "#6e3032", "#f2cdc7"],
 ["theme37-33", "Silent Hill · The Red Pyramid", "#435c2f", "#6e4130", "#f2dbc7"],
 ["theme37-34", "The Elder Scrolls · Skyrim: Ember Tundra", "#525c2f", "#6e3034", "#f2ccc7"],
 ["theme37-35", "The Elder Scrolls · Skyrim: The Pine Road", "#465c2f", "#6e3e30", "#f2d8c7"],
 ["theme37-36", "The Elder Scrolls · Skyrim: Riverwood", "#3a5c2f", "#6e4d30", "#f2e3c7"],
 ["theme37-37", "Metroid · Temple Run", "#445c2f", "#6e4030", "#f2dac7"],
 ["theme37-38", "Metroid · Psychic Charge", "#432f5c", "#30636e", "#c7e3f2"],
 ["theme37-39", "Metroid · Beyond the Canopy", "#475c2f", "#6e3b30", "#f2d7c7"],
 ["theme37-40", "Super Mario · Bowser’s Carnival", "#2f5c58", "#466e30", "#cef2c7"],
 ["theme37-41", "Super Mario · Brothers in the Spotlight", "#442f5c", "#30616e", "#c7e1f2"],
 ["theme37-42", "Super Mario · Blossom Island", "#445c2f", "#6e3f30", "#f2d9c7"],
 ["theme37-43", "The Legend of Zelda · Against the Construct", "#495c2f", "#6e3930", "#f2d5c7"],
 ["theme37-44", "The Legend of Zelda · Light in the Depths", "#2f3d5c", "#306e4a", "#c7f2e1"],
 ["theme37-45", "The Legend of Zelda · The Deep Descent", "#465c2f", "#6e3d30", "#f2d8c7"],
 ["theme37-46", "Grand Theft Auto · The Robbery", "#542f5c", "#304c6e", "#c7d2f2"],
 ["theme37-47", "Grand Theft Auto · Sunset Getaway", "#5c3e2f", "#6e306b", "#f2c7e8"],
 ["theme37-48", "Grand Theft Auto · Jack of Hearts", "#3c2f5c", "#306d6e", "#c7eaf2"],
 ["theme37-49", "Grand Theft Auto · Ambrosia Postcard", "#565c2f", "#6e3039", "#f2c8c7"],
 ["theme37-50", "Need for Speed · M3 GTR: Neon Garage", "#422f5c", "#30646e", "#c7e4f2"],
 ["theme37-51", "Need for Speed · M3 GTR: Crimson Workshop", "#522f5c", "#304e6e", "#c7d4f2"],
 ["theme37-52", "Need for Speed · M3 GTR: Overhead Lights", "#3b2f5c", "#306e6d", "#c7ebf2"],
 ["theme37-53", "Xbox · Xbox Nexus", "#2f5c45", "#616e30", "#e1f2c7"],
 ["theme37-54", "Studio Ghibli · Blue Hollow", "#352f5c", "#306e64", "#c7f1f2"],
 ["theme37-55", "Studio Ghibli · Skyfire", "#5c582f", "#6e3046", "#f2c7ce"],
 ["theme37-56", "Studio Ghibli · Catbus at Night", "#495c2f", "#6e3930", "#f2d5c7"],
 ["theme37-57", "Studio Ghibli · Picnic Under the Trees", "#2f385c", "#306e50", "#c7f2e5"],
 ["theme37-58", "Studio Ghibli · A Parcel for Kiki", "#525c2f", "#6e3035", "#f2ccc7"],
 ["theme37-59", "Studio Ghibli · Seaplane Grandstand", "#312f5c", "#306e5f", "#c7f2f0"],
 ["theme37-60", "Studio Ghibli · Forest of the Kodama", "#2f365c", "#306e52", "#c7f2e7"],
 ["theme37-61", "Studio Ghibli · San and Moro", "#5c5a2f", "#6e3044", "#f2c7cc"],
 ["theme37-62", "Studio Ghibli · No-Face’s Feast", "#585c2f", "#6e303c", "#f2c7c7"],
 ["theme37-63", "Studio Ghibli · Chihiro and Haku", "#5c5c2f", "#6e3041", "#f2c7cb"],
 ["theme37-64", "Studio Ghibli · Sophie and the Burning City", "#5c5a2f", "#6e3043", "#f2c7cc"],
 ["theme37-65", "Studio Ghibli · The Golden Reef", "#302f5c", "#306e5f", "#c7f2f0"],
 ["theme37-66", "Studio Ghibli · Moon Over the Sea", "#502f5c", "#30526e", "#c7d6f2"],
 ["theme37-67", "Studio Ghibli · Moonlit Arches", "#382f5c", "#306e69", "#c7eef2"],
 ["theme37-68", "Studio Ghibli · Marnie’s Sitting Room", "#312f5c", "#306e5f", "#c7f2f0"],
 ["theme37-69", "Studio Ghibli · Lightning Over the Tower", "#5c2f4e", "#33306e", "#d0c7f2"],
 ["theme37-70", "Studio Ghibli · The Bone Canopy", "#2f5c3a", "#6e6c30", "#ebf2c7"],
 ["theme37-71", "PlayStation · The Last of Us: Overgrown Trail", "#2f5c3a", "#6e6c30", "#ebf2c7"],
 ["theme37-72", "PlayStation · The Last of Us: Ellie in Blue", "#3d2f5c", "#306b6e", "#c7e8f2"],
 ["theme37-73", "PlayStation · Ghost of Tsushima: Ink and Steel", "#5c532f", "#6e304e", "#f2c7d4"],
 ["theme37-74", "Pokémon · Pokémon XD: Shadow Lugia", "#5c2f53", "#30356e", "#cbc7f2"],
 ["theme37-75", "Pokémon · Pokémon XD: Violet Silhouette", "#552f5c", "#304b6e", "#c7d2f2"],
 ["theme37-76", "Bloodborne · The Wheel Hunter", "#3c2f5c", "#306d6e", "#c7e9f2"],
 ["theme37-77", "Blade Runner · Officer K in Neon", "#5c352f", "#65306e", "#f2c7f0"],
 ["theme37-78", "Blade Runner · Chadeisson Skyline", "#382f5c", "#306e69", "#c7eef2"],
 ["theme37-79", "Bloodborne · Yharnam at Daybreak", "#485c2f", "#6e3a30", "#f2d6c7"],
 ["theme37-80", "Minecraft · Blockworld Wilderness", "#412f5c", "#30666e", "#c7e4f2"]
);
modes.push(...morePalettes);
const WORK_GLYPHS=Object.freeze({
 server:['Server','M5 5h14v6H5zm0 8h14v6H5zM8 8h.01m0 8h.01m4-8h5m-5 8h5'],
 nas:['Storage / NAS','M5 4h14l2 10v5H3v-5zm-2 10h18m-10 2h6m-11 0h.01'],
 vm:['VM / hypervisor','M7 3h10v10H7zM3 14h8v7H3zm10 0h8v7h-8zM12 6v4m-2-2h4'],
 net:['Network','M9 3h6v5H9zM3 16h6v5H3zm12 0h6v5h-6zm-3-8v4m-6 4v-4h12v4'],
 dock:['Containers','M4 11h16l-2 7H6zm3-1V7h4v3m2 0V4h4v6M4 18l2 2h11l2-2'],
 stats:['Monitoring','M4 4v16h16M6 15l4-5 4 3 5-7'],
 ai:['AI / inference','M7 7h10v10H7zM9 3v4m6-4v4M9 17v4m6-4v4M3 9h4m-4 6h4m10-6h4m-4 6h4m-11-3h4'],
 term:['Terminal / remote','M3 5h18v14H3zm4 4 3 3-3 3m6 0h4'],
 media:['Media server','M4 5h16v14H4zm6 4v6l5-3z'],
 files:['Files / backup','M3 7h7l2 2h9l-2 10H3zM4 7V4h7l2 2h6v3'],
 router:['Router / firewall','M3 13h18v6H3zm4 0V5m10 8V5M6 16h.01m4 0h.01m4 0h3'],
 power:['UPS / power','M12 2 5 13h6l-1 9 9-12h-6z'],
 camera:['Camera','M3 8h4l2-3h6l2 3h4v11H3zm6 5a3 3 0 1 0 6 0 3 3 0 1 0-6 0z'],
 dns:['DNS / domains','M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18zM3 12h18M12 3c-4 4-4 14 0 18m0-18c4 4 4 14 0 18'],
 game:['Game server','M7 8h10c3 0 5 3 5 7s-3 3-5 1l-1-1H8l-1 1c-2 2-5 2-5-1s2-7 5-7zm1 1v5m-3-2h6m5-2h.01m3 2h.01']
});
const APP_GLYPHS=Object.freeze({
 netflix:'M7 20V4h3l7 16h-3L7 4m10 16V4',
 youtube:'M3 8c0-2 2-3 4-3h10c3 0 4 1 4 3v8c0 2-1 3-4 3H7c-2 0-4-1-4-3zm7 1 5 3-5 3z',
 prime:'M5 15q6 6 13 1m-3 0 4-1-.5 4M7 12V6h5a2 2 0 1 1 0 4H7',
 applemusic:'M10 7v10a2 2 0 1 1-2-2h2m0-8 8-2v10a2 2 0 1 1-2-2h2',
 pandora:'M7 19V5h7a4 4 0 0 1 0 8H7m2-6h4',
 max:'M4 18V6l4 6 4-6v12m2-9 6 7m0-7-6 7',
 disney:'M5 8q6-6 15-2M7 10v9h4c7 0 8-9 0-9z',
 hulu:'M5 17V6m0 6h4v5m4-6v6h4v-6m4-5v11',
 appletv:'M4 7h8m-4 0v11m7-6 2 6 4-6',
 peacock:'M5 12h2m3-3h2m3-3h2m2 7h2m-5 4h2m-5 2h2',
 xbox:'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18zM6 7c5 2 9 6 11 10M18 7c-5 2-9 6-11 10',
 ps5:'M10 4v15m0-15c5 0 7 2 7 5s-2 4-4 2m-3 4-4 2q-2 2 3 2m4 0 6-2q3-2-2-2',
 steam:'M5 16l6 3 6-7m-3-5a4 4 0 1 0 8 0 4 4 0 1 0-8 0zm3 0h2M6 16a3 3 0 1 0 6 0 3 3 0 1 0-6 0z',
 moon:'M20 15a7.8 7.8 0 0 1-11-10A8.5 8.5 0 1 0 20 15z',
 retro:'M5 5h14v14H5zm3 4h8v5H8zm2 5v3m4-3v3',
 dolphin:'M3 16q4-2 5-5c4-5 9-5 13-2-4 0-5 3-7 5-3 3-6 2-8 4m2-7 3-4-1 6',
 ps2:'M4 7h16v10H4zm3 2v6m3-6v6m3-6v6m4-4h.01',
 psp:'M3 7h18v10H3zm5 2h8v6H8zm-3 3h.01m14 0h.01',
 flashpoint:'M13 3 5 13h6l-1 8 9-12h-6z',
 joto:'M4 7h16v10H4zm4 4h.01m4 0h.01m4 0h.01M9 20h6'
});
function smallGlyph(path){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'), p=document.createElementNS(svg.namespaceURI,'path');
 svg.setAttribute('viewBox','0 0 24 24'); svg.setAttribute('aria-hidden','true');svg.setAttribute('class','tileGlyph36');
 p.setAttribute('d',path);p.setAttribute('fill','none');p.setAttribute('stroke','currentColor');p.setAttribute('stroke-width','1.55');p.setAttribute('stroke-linecap','round');p.setAttribute('stroke-linejoin','round');svg.append(p);
 return svg;
}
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
 const workIcon=data.kind==='node' && (data.icon ? (data.icon.startsWith('@')?data.icon.slice(1):'') : 'server');
 if(data.id==='flashpoint'){
  mark.dataset.playBrand='flashpoint';
  const img=node('img');img.src='icons/brands/flashpoint.svg';img.alt='';img.decoding='async';mark.replaceChildren(img);
 }else {
  const id=({yt:'youtube',music:'applemusic',apple:'appletv',hbo:'max'})[data.id]||data.id;
  const path=id&&Object.hasOwn(APP_GLYPHS,id)?APP_GLYPHS[id]:(workIcon&&Object.hasOwn(WORK_GLYPHS,workIcon)?WORK_GLYPHS[workIcon][1]:null);
  if(path)mark.replaceChildren(smallGlyph(path));
 }
 mark.setAttribute('aria-hidden','true');
 a.append(mark,node('span',data.name,'title26'));
 a.addEventListener('click',()=>markUsage(data.name));a.addEventListener('auxclick',e=>{if(e.button===1)markUsage(data.name)});
 return a;
}
function render(id){
 const seed=(P.BUILTIN[id]||[]).map(([id,name,url,icon,color])=>({id,name,url,icon,color,builtin:true}));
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
 const extra=morePalettes.find(x=>x[0]===theme),style=document.body.style;
 for(const [i,key] of ['--left','--right','--ice'].entries()){
  if(extra)style.setProperty(key,extra[i+2]);else style.removeProperty(key);
 }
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
const wizard=node('dialog');wizard.id='workWizard36';wizard.setAttribute('aria-labelledby','workWizardTitle36');document.body.append(wizard);
const labels36={
 server:'Home server',nas:'NAS',vm:'Hypervisor',net:'Network dashboard',dock:'Containers',stats:'Uptime monitor',
 ai:'Local AI console',term:'Remote desktop',media:'Media server',files:'File browser',router:'Router console',
 power:'Power monitoring',camera:'Cameras',dns:'DNS dashboard',game:'Game server'
};
function openWorkWizard(){
 let step=1,selected=new Set(),draft=Object.create(null),saved=false;
 settings.close();
 function draw(){
  const header=node('header'),title=node('h2','Work setup');title.id='workWizardTitle36';title.tabIndex=-1;
  header.append(title,btn('Cancel',()=>wizard.close()));
  const progress=node('p',['1 / 3 · Choose services','2 / 3 · Enter shortcuts','3 / 3 · Review and add'][step-1],'wizardStep36');
  const info=node('p',step===1?'Pick what you want on your Work tab. Nothing is added until you finish.':
   step===2?'Paste an HTTP or HTTPS dashboard address for each tile. Elysium stores links locally; it doesn’t scan your network or sign in.':
   'These tiles will be added to your Work tab. Existing tiles and settings stay as they are.');
  const status=node('p',null,'status26');status.setAttribute('role','status');
  const form=node('form',null,'wizardForm36'),body=node('div',null,'wizardBody36'), actions=node('div',null,'actions26');
  function duplicate(items){return new Set(items.map(x=>x.url)).size<items.length}
  function clean(){return [...selected].map(id=>({name:draft[id].name.trim(),url:P.url(draft[id].url),icon:'@'+id,kind:'node'}))}
  if(step===1){
   const choices=node('div',null,'wizardChoices36');
   for(const [id,[caption,path]] of Object.entries(WORK_GLYPHS)){
    const b=btn(caption,()=>{if(selected.has(id))selected.delete(id);else selected.add(id);b.setAttribute('aria-pressed',String(selected.has(id)));next.disabled=!selected.size});
    b.prepend(smallGlyph(path));b.setAttribute('aria-pressed',String(selected.has(id)));choices.append(b);
   }
   body.append(choices);
  }else if(step===2){
   for(const id of selected){
    const x=draft[id] ||= {name:labels36[id],url:''},group=node('fieldset',null,'wizardCard36');
    const legend=node('legend',WORK_GLYPHS[id][0]);legend.prepend(smallGlyph(WORK_GLYPHS[id][1]));
    const name=node('input'),url=node('input');name.value=x.name;name.required=true;name.maxLength=60;name.setAttribute('aria-label',WORK_GLYPHS[id][0]+' name');
    url.value=x.url;url.required=true;url.type='url';url.placeholder='https://';url.maxLength=1600;url.setAttribute('aria-label',WORK_GLYPHS[id][0]+' URL');
    name.oninput=()=>{x.name=name.value};url.oninput=()=>{x.url=url.value;url.setCustomValidity('')};
    const l1=node('label','Tile name'),l2=node('label','Service URL');l1.append(name);l2.append(url);group.append(legend,l1,l2);body.append(group);
   }
  }else{
   const list=node('ul',null,'wizardReview36');
   for(const item of clean()){
    const li=node('li');li.append(smallGlyph(WORK_GLYPHS[item.icon.slice(1)][1]),node('strong',item.name),node('small',new URL(item.url).host));list.append(li);
   }
   body.append(list);
  }
  if(step>1)actions.append(btn('Back',()=>{step--;draw()}));
  const next=node('button',step===3?'Add to Work':'Continue');next.type='submit';next.disabled=step===1&&!selected.size;actions.append(next);
  form.onsubmit=e=>{
   e.preventDefault();
   if(step===2){
    const items=clean();
    if(items.some(x=>!x.name||!x.url)){status.textContent='Use a short name and a valid HTTP(S) URL without credentials.';return}
    if(duplicate(items)){status.textContent='Each tile needs a different address.';return}
   }
   if(step<3){step++;draw();return}
   try{
    const next=structuredClone(profile),t=next.tabs.find(x=>x.id==='work');
    const oldUrls=new Set([...t.shortcuts.map(x=>x.url),...Object.values(t.slots||{})]);
    const fresh=clean().filter(x=>!oldUrls.has(x.url));
    if(!fresh.length){status.textContent='These addresses are already on your Work tab. No duplicates added.';return}
    t.shortcuts.push(...fresh);t.enabled=true;store(next);saved=true;wizard.close();switchTab('work');
    keys.work.focus({preventScroll:true});
   }catch(err){status.textContent=err.message}
  };
  form.append(body,actions);wizard.replaceChildren(header,progress,info,form,status);
  title.focus({preventScroll:true});
 }
 wizard.addEventListener('close',()=>{if(!saved){openSettings('work');document.getElementById('workWizardLaunch36')?.focus()}},{once:true});
 wizard.showModal();draw();
}
function openSettings(id='work'){
 editing=id;content.replaceChildren();
 const status=node('p',null,'status26');status.setAttribute('role','status');
 const enabled=node('input');enabled.type='checkbox';enabled.checked=tab('work').enabled;
 enabled.onchange=()=>{tab('work').enabled=enabled.checked;store();switchTab(active);status.textContent=enabled.checked?'Work enabled.':'Work hidden.'};
 const opts=node('div',null,'panel26');
 const delay=node('input');delay.type='number';delay.min='1';delay.max='180';delay.value=pref('delay');
 delay.setAttribute('aria-label','Idle delay in minutes');delay.onchange=()=>{if(delay.reportValidity()){profile.settings.delay=Number(delay.value);store();scheduleIdle(true)}};
 const clock=node('input');clock.type='checkbox';clock.checked=pref('military');clock.onchange=()=>{profile.settings.military=clock.checked;store();setClock()};
 const effects=node('select');effects.setAttribute('aria-label','Motion quality');
 for(const [value,title] of [['adaptive','Adaptive'],['low','Low motion'],['balanced','Full motion'],['still','Still']])effects.add(new Option(title,value));
 effects.value=Array.from(effects.options).some(o=>o.value===pref('effects'))?pref('effects'):'adaptive';
 effects.onchange=()=>{profile.settings.effects=effects.value;store()};
 opts.append(label('Enable Work',enabled),label('Idle delay (min)',delay),label('24-hour time',clock),label('Motion quality',effects));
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
 const wizardStart=btn('Set up Work tab',openWorkWizard);wizardStart.id='workWizardLaunch36';
 content.append(opts,chooser,wizardStart);
 content.append(form,rows,actions,node('p','Backups can contain private shortcut addresses. They do not include browser history or passwords.'),status);
 if(!settings.open)settings.showModal();
}
$('#setup').onclick=()=>openSettings(active==='work'?'work':active);
for(const b of document.querySelectorAll('[data-close]'))b.onclick=()=>b.closest('dialog').close();
$('#theme').onclick=()=>{
 const panel=$('#palettes');
 const picker=$('#picker');
 let search=picker.querySelector('#paletteSearch');
 if(!search){
  search=node('input');search.id='paletteSearch';search.type='search';search.placeholder='Find a palette';
  search.setAttribute('aria-label','Find a palette');
  panel.before(search);
 }
 function drawPalettes(){
 const q=search.value.trim().normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase();
 const matches=modes.filter(([,name])=>name.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().includes(q));
 if(!matches.length){panel.replaceChildren(node('p','No matching palettes.'));return;}
 panel.replaceChildren(...matches.map(([id,name,...colors])=>{
  const b=btn(name,()=>{profile.settings.theme=id;store();setTheme();$('#picker').close()});
  b.setAttribute('aria-pressed',String(document.body.dataset.theme===id));
  const swatch=node('i');swatch.style.background='linear-gradient(90deg,'+colors.map((x,i)=>x+' '+(i*33.333)+'% '+((i+1)*33.333)+'%').join(',')+')';
  b.append(swatch);return b;
 }));
 }
 search.oninput=drawPalettes;search.value='';drawPalettes();
 picker.showModal();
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
function scheduleIdle(reset=false){
 if(reset===true){clearTimeout(idleTime);idleTime=0}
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
