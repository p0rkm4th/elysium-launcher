/* ElysiumRomSearchV2: search result pages only; never download or launch game files. */
(function(){
 'use strict';
 const modes={
  all:{label:'ROMs & hacks',hint:'Search full games, ROMs or hacks',sites:[],words:'("ROM" OR "ROM hack" OR "homebrew" OR "patch" OR "game release")'},
  roms:{label:'Full game ROMs',hint:'Search full games or ROM releases',sites:[],words:'("ROM" OR "game ROM" OR "homebrew" OR "digital release") -"rom hack" -"patch only"'},
  hacks:{label:'ROM hacks',hint:'Search ROM hacks or translations',sites:['romhackplaza.org','pokecommunity.com','neoromhacking.net','smwcentral.net'],words:'("patch" OR "rom hack" OR "translation" OR "bps" OR "xdelta")'},
  homebrew:{label:'Homebrew',hint:'Search homebrew and freely released ROMs',sites:['itch.io','pdroms.de','nesdev.org','gbdev.io'],words:'("homebrew" OR "game jam" OR "public domain" OR "ROM")'},
  guides:{label:'Emulator guides',hint:'Search emulator compatibility and setup',sites:['dolphin-emu.org','pcsx2.net','libretro.com','ppsspp.org','mgba.io','docs.libretro.com'],words:'("compatibility" OR "wiki" OR "setup" OR "guide")'}
 };
 function url(input,mode,fragment=''){
  const term=(input||'').replace(/[\u0000-\u001f\u007f]/g,' ').replace(/["“”]/g,'').trim().replace(/\s+/g,' ').slice(0,150);
  if(!term)return '';
  const id=Object.hasOwn(modes,mode)?mode:'all',m=modes[id],safe='"'+term+'"';
  const scopes=m.sites.length?' ('+m.sites.map(s=>'site:'+s).join(' OR ')+')':'';
  const excluded='-torrent -"rom pack" -"prepatched ROM" -"BIOS download" -site:youtube.com';
  return 'https://www.google.com/search?'+new URLSearchParams({q:safe+' '+m.words+scopes+' '+excluded,elysium:'results',scope:'play',kind:id,et:term,hl:'en'})+fragment;
 }
 function allows(url,mode){
  const host=url.hostname.replace(/^www\./,'');
  return ['http:','https:'].includes(url.protocol)&&!url.username&&!url.password&&!!host&&
   !!mode&&(!mode.sites.length||mode.sites.some(d=>host===d||host.endsWith('.'+d)));
 }
 const api={modes,url,allows};
 if(typeof module==='object')module.exports=api;else window.ElysiumRomSearch=api;
})();

/* ElysiumSearchCatalogV1: the same allowlist drives launcher queries and
 * result filtering. Provider selection is explicit; empty never means all. */
(function(){
 'use strict';
 const catalog=[
  ['netflix','Netflix',['netflix.com'],['netflix.com/title']],
  ['disney','Disney+',['disneyplus.com'],['disneyplus.com']],
  ['hulu','Hulu',['hulu.com'],['hulu.com']],
  ['max','HBO Max',['hbomax.com','max.com'],['hbomax.com','max.com']],
  ['prime','Prime Video',['primevideo.com','amazon.com'],['primevideo.com','amazon.com/gp/video']],
  ['apple','Apple TV',['tv.apple.com'],['tv.apple.com']],
  ['music','Apple Music',['music.apple.com'],['music.apple.com']],
  ['pandora','Pandora',['pandora.com'],['pandora.com']],
  ['youtube','YouTube',['youtube.com'],['youtube.com']],
  ['peacock','Peacock',['peacocktv.com'],['peacocktv.com']],
  ['channelsurfer','Channel Surfer',['channelsurfer.tv'],['channelsurfer.tv']],
  ['paramount','Paramount+',['paramountplus.com'],['paramountplus.com'],'https://www.paramountplus.com/','#194bba','Paramount+','M5 19 12 4l7 15zM9 11l3-7 3 7'],
  ['tubi','Tubi',['tubitv.com'],['tubitv.com'],'https://tubitv.com/','#462a88','tubi','M4 7h16M7 7v13m5-9v6q0 3 3 3t3-3v-6'],
  ['pluto','Pluto TV',['pluto.tv'],['pluto.tv'],'https://pluto.tv/','#3f317d','pluto','M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M2 18l20-12'],
  ['crunchyroll','Crunchyroll',['crunchyroll.com'],['crunchyroll.com'],'https://www.crunchyroll.com/','#af4d13','Crunchyroll','M20 15a9 9 0 1 1-11-11 8 8 0 1 0 11 11z'],
  ['plex','Plex',['plex.tv'],['plex.tv'],'https://watch.plex.tv/','#7e5816','Plex','M7 4h4l6 8-6 8H7l6-8z'],
  ['roku','The Roku Channel',['therokuchannel.roku.com'],['therokuchannel.roku.com'],'https://therokuchannel.roku.com/','#56287a','Roku','M4 7h16v11H4zM8 3l4 4 4-4m-7 14 6-4-6-4z'],
  ['pbs','PBS',['pbs.org'],['pbs.org'],'https://www.pbs.org/video/','#155184','PBS','M12 3a8 8 0 1 0 1 16v3h4v-7l3-3-3-8z'],
  ['kanopy','Kanopy',['kanopy.com'],['kanopy.com'],'https://www.kanopy.com/','#a24b42','Kanopy','M7 4v16m12-16-12 8 12 8'],
  ['britbox','BritBox',['britbox.com'],['britbox.com'],'https://www.britbox.com/','#57325e','BritBox','M3 6h18v12H3zM3 6l18 12M21 6 3 18M12 6v12M3 12h18'],
  ['shudder','Shudder',['shudder.com'],['shudder.com'],'https://www.shudder.com/','#852b32','Shudder','M5 6h14l-4 6h4L7 20l3-8H5z'],
  ['amc','AMC+',['amcplus.com'],['amcplus.com'],'https://www.amcplus.com/','#22584e','AMC+','M7 12h10m-5-5v10M3 4h18v16H3z'],
  ['starz','STARZ',['starz.com'],['starz.com'],'https://www.starz.com/','#27435c','STARZ','m12 3 2.8 5.7 6.2.9-4.5 4.4 1 6.2-5.5-3-5.5 3 1-6.2L3 9.6l6.2-.9z'],
  ['mubi','MUBI',['mubi.com'],['mubi.com'],'https://mubi.com/','#31527d','MUBI','M3 12h.1m3-5h.1m3 10h.1m3-5h.1m3-5h.1m3 10h.1m3-5h.1'],
  ['viki','Rakuten Viki',['viki.com'],['viki.com'],'https://www.viki.com/','#355eb8','Viki','M4 4l8 16 8-16M12 16l-3-7'],
  ['discovery','Discovery+',['discoveryplus.com'],['discoveryplus.com'],'https://www.discoveryplus.com/','#246084','Discovery+','M5 4h6a8 8 0 1 1 0 16H5zM13 12h8m-4-4v8'],
  ['fandango','Fandango at Home',['athome.fandango.com','vudu.com'],['athome.fandango.com','vudu.com'],'https://athome.fandango.com/','#a95324','F','M5 4h14v4H9v5h8v4H9v3H5z']
 ];
 const key='elysium.watch.search.providers.v1',appsKey='elysium.watch.optional.apps.v1',ids=catalog.map(r=>r[0]),defaults=catalog.filter(r=>!r[4]).map(r=>r[0]),optional=catalog.filter(r=>r[4]),domains=catalog.flatMap(r=>r[2]),names=catalog.flatMap(r=>r[2].map(()=>r[1]));
 function normalize(raw){return Array.isArray(raw)?ids.filter(id=>raw.includes(id)):defaults.slice()}
 function selected(){try{return normalize(JSON.parse(localStorage.getItem(key)))}catch{return defaults.slice()}}
 function save(values){const next=normalize(values);try{localStorage.setItem(key,JSON.stringify(next))}catch{}return next}
 function decode(raw){return raw===null||raw===undefined?defaults.slice():normalize(String(raw).split(','))}
 function allows(url,raw){
  const chosen=decode(raw),h=url.hostname.replace(/^www\./,'');
  if(h==='amazon.com'&&!/^\/(gp\/video|video|detail)\//.test(url.pathname))return false;
  return catalog.some(([id,,hosts])=>chosen.includes(id)&&hosts.some(d=>h===d||h.endsWith('.'+d)));
 }
 function url(input,fragment='',values=selected()){
  const term=String(input||'').replace(/["“”\u0000-\u001f\u007f]/g,' ').trim().replace(/\s+/g,' ').slice(0,150);
  const chosen=normalize(values),sites=catalog.filter(r=>chosen.includes(r[0])).flatMap(r=>r[3]);
  if(!term||!sites.length)return '';
  const query=new URLSearchParams({q:'"'+term+'" ('+sites.map(s=>'site:'+s).join(' OR ')+')',elysium:'results',scope:'services',providers:chosen.join(','),et:term,hl:'en'});
  return 'https://www.google.com/search?'+query+fragment;
 }
 function enabledExtras(){let raw=[];try{raw=JSON.parse(localStorage.getItem(appsKey)||'[]')}catch{}return optional.filter(r=>Array.isArray(raw)&&raw.includes(r[0]))}
 function setExtra(id,enabled){if(!optional.some(r=>r[0]===id))return;const list=new Set(enabledExtras().map(r=>r[0])),find=new Set(selected());if(enabled){list.add(id);find.add(id)}else{list.delete(id);find.delete(id)}try{localStorage.setItem(appsKey,JSON.stringify([...list]))}catch{}save([...find]);return enabledExtras()}
 const openExcluded=['netflix.com','disneyplus.com','hulu.com','hbomax.com','max.com','primevideo.com','amazon.com','tv.apple.com','music.apple.com','pandora.com','peacocktv.com','paramountplus.com','starz.com','amcplus.com','shudder.com','britbox.com','mubi.com','discoveryplus.com'];
 const api={catalog,domains,names,defaults,optional,enabledExtras,setExtra,selected,save,decode,allows,url,key,appsKey,openExcluded};
 if(typeof module==='object')module.exports.watch=api;else window.ElysiumWatchSearch=api;
})();
