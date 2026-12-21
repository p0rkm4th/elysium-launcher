/* Scopes are explicit and metadata only; this tool never downloads or launches ROMs. */
(function(){
 'use strict';
 const modes={
  hacks:{label:'ROM hacks',hint:'Search ROM hacks or translations',sites:['romhackplaza.org','pokecommunity.com','neoromhacking.net','smwcentral.net'],words:'("patch" OR "rom hack" OR "translation" OR "bps" OR "xdelta")'},
  homebrew:{label:'Homebrew',hint:'Search homebrew and freely released ROMs',sites:['itch.io','pdroms.de','nesdev.org','gbdev.io'],words:'("homebrew" OR "game jam" OR "public domain" OR "ROM")'},
  guides:{label:'Emulator guides',hint:'Search emulator compatibility and setup',sites:['dolphin-emu.org','pcsx2.net','libretro.com','ppsspp.org','mgba.io','docs.libretro.com'],words:'("compatibility" OR "wiki" OR "setup" OR "guide")'}
 };
 function url(input,mode,fragment=''){
  const term=(input||'').replace(/[\u0000-\u001f\u007f]/g,' ').replace(/["“”]/g,'').trim().replace(/\s+/g,' ').slice(0,150);
  if(!term)return '';
  const id=Object.hasOwn(modes,mode)?mode:'hacks',m=modes[id],safe='"'+term+'"';
  const scopes='('+m.sites.map(s=>'site:'+s).join(' OR ')+')';
  const excluded='-torrent -"rom pack" -"prepatched ROM" -"BIOS download" -site:youtube.com';
  return 'https://www.google.com/search?'+new URLSearchParams({q:safe+' '+m.words+' '+scopes+' '+excluded,elysium:'results',scope:'play',kind:id,et:term,hl:'en'})+fragment;
 }
 const api={modes,url};
 if(typeof module==='object')module.exports=api;else window.ElysiumRomSearch=api;
})();
