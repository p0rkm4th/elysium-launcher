'use strict';
(()=>{
 let path;try{path=decodeURIComponent(location.pathname)}catch{return}
 if(location.protocol!=='file:'||!path.endsWith('/Elysium/Elysium.html')||document.getElementById('elyHistoryDialog'))return;
 const H=HistoryView,main=document.querySelector('body>main'),foot=main?.querySelector('footer');
 if(!foot)return;
 const quick=H.el('aside','ehQuick');quick.hidden=true;
 let mode=active(),state=null,homeHosts=new Set(),allowOrdinaryClick=false;
 async function refreshHome(){const data=await H.request('home:state');homeHosts=new Set(data?.ok&&data.enabled?data.hosts:[])}
 document.addEventListener('elysium:restart-browser-helper',e=>{e.preventDefault();H.request('helper:reload')});
 document.addEventListener('elysium:home-overlay-setup',e=>{e.preventDefault();H.request('home:setup',{urls:[...document.querySelectorAll('#tiles a[href]')].map(a=>a.href)}).then(r=>{if(!r?.ok)window.open('http://127.0.0.1:'+(document.querySelector('#adminSettings')?17661:17660)+'/extensions','_blank','noopener,noreferrer')})});
 const mount=()=>{const before=document.querySelector('#adminView');if(before)before.after(quick);else foot.before(quick)};
 mount();
 function active(){return document.getElementById('play')?.getAttribute('aria-pressed')==='true'?'play':document.getElementById('admin')?.getAttribute('aria-pressed')==='true'?'admin':'watch'}
 function cards(){
  mode=active();entry.hidden=mode==='admin';quick.replaceChildren();quick.hidden=true;if(!state||mode==='admin')return;
  const result=H.resumeEvents(state.events,mode).slice(0,3);
  if(!result.length)return;
  const label=mode==='watch'?(result.some(H.partial)?'Continue watching':'Reopen titles'):'Reopen Play apps';
  quick.setAttribute('aria-label',label);
  quick.append(H.el('strong','',label),...result.map(H.resumeLink));
  quick.hidden=false;
 }
 async function refresh(){const data=await H.request('history:read');if(data?.ok){state=data;cards()}}
 const modal=H.el('dialog','ehDialog');modal.id='elyHistoryDialog';modal.setAttribute('aria-label','Elysium History');
 let panel;
 const entry=H.button('History',()=>{
  if(active()==='admin')return;
  modal.replaceChildren();panel=H.mount(modal,active(),{close:()=>modal.close()});modal.showModal();panel.refresh();
  document.dispatchEvent(new Event('elysium:history-visibility'));
 });
 entry.id='elyHistoryEntry';entry.setAttribute('aria-label','History');entry.title='History';
 const ns='http://www.w3.org/2000/svg',icon=document.createElementNS(ns,'svg'),mark=document.createElementNS(ns,'path');
 icon.setAttribute('viewBox','0 0 24 24');icon.setAttribute('aria-hidden','true');icon.setAttribute('focusable','false');
 mark.setAttribute('d','M3 12a9 9 0 1 1 3 6.7 M3 12V5 M3 12h7 M12 7v5l3 2');
 mark.setAttribute('fill','none');mark.setAttribute('stroke','currentColor');mark.setAttribute('stroke-width','1.8');mark.setAttribute('stroke-linecap','round');mark.setAttribute('stroke-linejoin','round');
 icon.append(mark);entry.replaceChildren(icon);foot.append(entry);document.body.append(modal);
 modal.addEventListener('close',()=>{modal.replaceChildren();entry.focus({preventScroll:true});refresh();document.dispatchEvent(new Event('elysium:history-visibility'))});
 const tabState=new MutationObserver(cards);
 for(const id of ['watch','play','admin']){const tab=document.getElementById(id);if(tab)tabState.observe(tab,{attributes:true,attributeFilter:['aria-pressed']})}
 const play=document.getElementById('games'),watch=document.getElementById('tiles');
 function recordPlay(e){
  if(e.defaultPrevented||(e.type==='auxclick'&&e.button!==1))return;
  const a=e.target.closest('a[href]');
  if(a&&play.contains(a)&&a.href!=='https://flashpointarchive.org/downloads')H.request('history:record',{kind:'play',title:a.getAttribute('aria-label')||a.textContent.trim(),url:a.href}).then(()=>refresh());
 }
 play.addEventListener('click',recordPlay);play.addEventListener('auxclick',recordPlay);
 // The verified native link emits this exact event immediately before launch.
 // Opening the download/setup dialog alone is not recorded as launching Flashpoint.
 const flashpointLaunch=()=>H.request('history:record',{kind:'play',title:'Flashpoint Infinity',url:'elysium-flashpoint://play'}).then(refresh);
 document.addEventListener('elysium:flashpoint-launch',flashpointLaunch);
 document.addEventListener('click',e=>{
  if(!e.defaultPrevented&&e.target.closest?.('#elyFlashpoint27 a[href="elysium-flashpoint://play"]'))flashpointLaunch();
 });
 function recordWatch(e){
  if(e.defaultPrevented||(e.type==='auxclick'&&e.button!==1))return;
  const a=e.target.closest('a[href]');if(!a||!watch.contains(a))return;
  const title=a.getAttribute('aria-label')||a.textContent.trim();
  if(!allowOrdinaryClick)H.request('history:record',{kind:'watch',app:true,title,url:a.href}).then(refresh);
  // Normal clicks only; modified clicks and middle-click maintain browser behavior.
  if(allowOrdinaryClick||e.type!=='click'||e.button!==0||e.ctrlKey||e.altKey||e.metaKey||e.shiftKey||!chrome.runtime.id)return;
  let u;try{u=new URL(a.href)}catch{return}
  if(u.protocol!=='https:'||!homeHosts.has(u.hostname)||u.hostname==='www.amazon.com'&&!/^\/(?:gp\/video|primevideo)(?:\/|$)/.test(u.pathname))return;
  e.preventDefault();
  H.request('home:launch',{url:u.href}).then(r=>{
   if(r?.ok)return;
   homeHosts.clear();
   if(r?.notLaunched){allowOrdinaryClick=true;try{a.click()}finally{allowOrdinaryClick=false}}
   else{entry.title='Home overlay unavailable; click the app again for a normal launch';}
  });
 }
 watch.addEventListener('click',recordWatch);watch.addEventListener('auxclick',recordWatch);
 window.addEventListener('focus',()=>{refresh();refreshHome();if(modal.open)panel?.refresh()});
 document.addEventListener('visibilitychange',()=>{if(!document.hidden){refresh();refreshHome();if(modal.open)panel?.refresh()}});
 refresh();refreshHome();
})();
