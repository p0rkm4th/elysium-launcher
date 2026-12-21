/* Same small view in the toolbar popup and trusted local launcher page. */
'use strict';
const HistoryView=(()=>{
 const el=(tag,css,text)=>{const n=document.createElement(tag);if(css)n.className=css;if(text)n.textContent=text;return n};
 const button=(name,fn)=>{const b=el('button','',name);b.type='button';b.onclick=fn;return b};
 const request=async(type,data={})=>{try{return await chrome.runtime.sendMessage({type,...data})}catch{return null}};
 const named=e=>e.evidence==='played'&&!/^(?:Netflix video \d+|Netflix|YouTube|Hulu|Prime Video)$/i.test(e.title);
 function groups(events,kind,playedOnly=false){

  const grouped=new Map();
  for(const e of events){
   if(e.kind!==kind||e.evidence==='app'||(playedOnly&&!named(e)))continue;
   const key=e.title.normalize('NFKC').toLowerCase().replace(/\s+/g,' ').trim();
   const item=grouped.get(key)||{top:e,count:0,links:new Map()};
   item.count++;
   if(!item.links.has(e.service))item.links.set(e.service,e);
   grouped.set(key,item);
  }
  return [...grouped.values()];
 }
 function link(event,caption){
  const a=el('a','ehLink',caption||event.title);a.href=event.url;a.target='_blank';a.rel='noopener noreferrer';
  if(event.url.startsWith('elysium:'))a.removeAttribute('target');
  const log=()=>request('history:record',{kind:event.kind,title:event.title,url:event.url});
  a.addEventListener('click',log);a.addEventListener('auxclick',e=>{if(e.button===1)log()});
  return a;
 }
 function mount(root,kind,{close=null,switchKinds=false}={}){
  let state={enabled:false,youtube:false,netflix:false,hulu:false,prime:false,events:[]},mode='recent',filter='',dayLimit=50,problem='';
  function message(text){list.replaceChildren(el('p','ehEmpty',text))}
  const title=el('h2','','History'),header=el('header','ehHead');header.append(title);
  if(close)header.append(button('Done',close));
  const status=el('p','ehStatus24','Checking recording…');status.setAttribute('role','status');
  const lane=el('div','ehControls'), controls=el('div','ehControls'),list=el('div','ehList'), settings=el('div','ehSettings');
  const search=el('input','ehFilter');search.type='search';search.placeholder='Find a title or service';search.setAttribute('aria-label','Filter history');
  const count=el('small','ehCount');
  if(switchKinds){for(const k of ['watch','play']){const b=button(k==='watch'?'Watch':'Play',()=>{kind=k;mode='recent';filter='';search.value='';render()});b.dataset.kind=k;lane.append(b)}}
  const tabs=['recent','most','opened','full'].map(k=>{const b=button({recent:'Recent',most:'Most Watched',opened:'Opened',full:'All Activity'}[k],()=>{mode=k;dayLimit=50;render()});b.dataset.mode=k;controls.append(b);return b});
  const pause=button('Enable History',()=>update(request('history:settings',{enabled:!state.enabled})));
  const youtube=button('Track YouTube playback',()=>update(request('history:settings',{youtube:!state.youtube})));
  const erase=button('Clear All',()=>{if(confirm('Clear Watch and Play history from this browser?'))update(request('history:erase',{all:true}))});
  const hint=el('p','ehHint');
  const providers=[
   ['netflix','Netflix',['https://www.netflix.com/*']],
   ['hulu','Hulu',['https://www.hulu.com/*']],
   ['prime','Prime Video',['https://www.amazon.com/*','https://www.primevideo.com/*']]
  ];
  const services=el('details','ehProviders25'),serviceTitle=el('summary','','Playback tracking');
  const serviceNote=el('p','ehHint','Playback is opt-in per service and stays in this browser. Prime asks for Amazon and Prime Video access; the helper only runs on Prime Video routes. Open a fresh player tab after enabling.');
  const serviceActions=el('div','ehSettings');
  const streamButtons=providers.map(([id,name,origins])=>{
   const b=button(name,async()=>{
    const next=!state[id];
    if(!switchKinds)return;
    try{
     if(next&&!await chrome.permissions.request({origins})){problem=name+' access was not granted.';render();return}
     const result=await update(request('history:settings',{[id]:next}));
     if(!next||!result?.ok)await chrome.permissions.remove({origins});
    }catch{problem='Could not update '+name+' access. Reload the Helper and retry.';render()}
   });
   b.dataset.provider=id;b.dataset.label=name;return b;
  });
  serviceActions.append(youtube,...streamButtons);services.append(serviceTitle,serviceActions,serviceNote);
  const manual=el('details','ehProviders25'),manualTitle=el('summary','','Mark a title watched');
  const form=el('form','ehManual26'),name=el('input','ehFilter'),url=el('input','ehFilter');
  name.placeholder='Show, movie or episode';name.setAttribute('aria-label','Title watched');name.required=true;name.maxLength=140;
  url.type='url';url.placeholder='https://… title or episode link';url.setAttribute('aria-label','Title link');url.required=true;
  const submit=el('button','','Save as watched');
  form.onsubmit=async e=>{e.preventDefault();if((await update(request('history:manual',{title:name.value,url:url.value})))?.ok){name.value=url.value='';manual.open=false;mode='recent';render()}};
  form.append(name,url,submit);manual.append(manualTitle,form);
  const signal=el('p','ehHint');
  services.append(signal);
  settings.append(pause,erase);
  root.append(header,status,lane,controls,search,list,count,settings,services,manual,hint);
  search.oninput=()=>{filter=search.value.trim().toLowerCase();dayLimit=50;render()};
  function inRecord(e){return e.kind===kind&&(!filter||e.title.toLowerCase().includes(filter)||e.service.toLowerCase().includes(filter))}
  function meta(e){
   return (e.evidence==='played'?(named(e)?(e.source==='manual'?'Marked watched':'Played'):'Playback · title unavailable'):e.evidence==='app'?'App opened':e.kind==='play'?'Launched':'Opened')+' · '+e.service;
  }
  function groupedCard(g){
   const row=el('article','ehRow'), main=el('div','ehItem'), sites=el('div','ehSites');
   main.append(link(g.top),el('small','',meta(g.top)+' · '+(mode==='most'?g.count+' '+(g.top.evidence==='played'?(g.count===1?'play':'plays'):(g.count===1?'open':'opens')):new Date(g.top.at).toLocaleDateString())));
   for(const e of g.links.values())if(e.service!==g.top.service)sites.append(link(e,e.service));
   row.append(main,sites);return row;
  }
  function paintFull(events){
   let key;
   for(const e of events.slice(0,dayLimit)){
    const date=new Date(e.at),day=date.toLocaleDateString();
    if(day!==key){key=day;list.append(el('h3','ehDay',day))}
    const row=el('article','ehRow'),main=el('div','ehItem');
    if(e.evidence==='app')row.classList.add('ehAppEvent24');
    main.append(link(e),el('small','',meta(e)+' · '+date.toLocaleTimeString([], {hour:'numeric',minute:'2-digit'})));
    const remove=button('Delete',()=>update(request('history:erase',{id:e.id})));remove.setAttribute('aria-label','Delete '+e.title+' from history');
    row.append(main,remove);list.append(row);
   }
   if(events.length>dayLimit)list.append(button('Show more',()=>{dayLimit+=50;render()}));
  }
  function render(){
   status.textContent=problem||(state.enabled?'Recording on this device':'Recording is paused');
   status.dataset.state=problem?'error':state.enabled?'on':'off';
   title.textContent=(kind==='watch'?'Watch':'Play')+' History';
   [...lane.children].forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.kind===kind)));
   const events=state.events.filter(inRecord);
   tabs[0].textContent=kind==='watch'?'Recently Watched':'Recent';
   tabs[1].textContent=kind==='watch'?'Most Watched':'Most Launched';
   tabs[2].hidden=kind!=='watch';
   for(const b of tabs)b.setAttribute('aria-pressed',String(b.dataset.mode===mode));
   pause.textContent=state.enabled?'Pause History':state.events.length?'Resume History':'Enable History';
   youtube.textContent=state.youtube?'Stop tracking YouTube playback':'Track YouTube playback';
   youtube.setAttribute('aria-pressed',String(state.youtube));erase.disabled=!state.events.length;
   services.hidden=manual.hidden=kind!=='watch';
   submit.disabled=!state.enabled;
   const statusLabels={counting:'Counting visible playback', 'no-title':'Player did not expose a usable title', 'not-visible':'Playback tab is hidden', 'too-short':'Video too short for automatic tracking', saved:'Playback recorded'};
   const readable={youtube:'YouTube',netflix:'Netflix',hulu:'Hulu',prime:'Prime Video'};
   signal.textContent=Object.entries(state.signals||{}).map(([id,stage])=>readable[id]+': '+statusLabels[stage]).join(' · ')||'No compatible playback seen in the last 30 minutes.';

   for(const b of streamButtons){
    b.hidden=!switchKinds;b.setAttribute('aria-pressed',String(!!state[b.dataset.provider]));
    b.textContent=b.dataset.label+(state[b.dataset.provider]?' · On':' · Off');
   }
   serviceNote.textContent=switchKinds
    ?'Playback is opt-in per service and stays in this browser. Prime asks for Amazon and Prime Video access; the helper only runs on Prime Video routes. Open a fresh player tab after enabling.'
    :'Enable Netflix, Hulu, or Prime Video from Elysium Helper in the browser toolbar.';
   hint.textContent=kind==='watch'
    ?'Visited sites and title launches are under Opened, never counted as watched. All Activity includes both.'
    :'Play records launch shortcuts, not the games started inside them.';
   list.replaceChildren();
   count.textContent=events.length?events.length+' recorded '+(events.length===1?'event':'events'):'';
   if(mode==='full'||mode==='opened'){const rows=mode==='opened'?events.filter(e=>e.evidence!=='played'):events;if(rows.length)paintFull(rows);else message(state.enabled?'No matching activity yet.':'History is paused. Enable it to begin recording.');return}
   let cards=groups(events,kind,kind==='watch');
   if(mode==='most')cards.sort((a,b)=>b.count-a.count||b.top.at-a.top.at);
   cards=cards.slice(0,mode==='recent'?12:24);
   if(!cards.length){message(state.enabled?(kind==='watch'?'No named plays yet. Turn on a supported service below, open a fresh player tab, and watch for about a minute.':'No launches yet. Open an app from Play.'):'History is paused. Enable it to begin recording.');return}
   list.append(...cards.map(groupedCard));
  }
  async function update(task){const r=await task;if(r?.ok&&Array.isArray(r.events)){state=r;problem='';render()}else{problem=r?.error||'Can’t reach Elysium Helper. Reload the extension and refresh this tab.';render()}return r}
  render();return {refresh:()=>update(request('history:read')),render};
 }
 return {el,button,request,mount,link,groups};
})();
