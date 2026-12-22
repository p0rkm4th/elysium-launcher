/* Same small view in the toolbar popup and trusted local launcher page. */
'use strict';
const HistoryView=(()=>{
 const el=(tag,css,text)=>{const n=document.createElement(tag);if(css)n.className=css;if(text)n.textContent=text;return n};
 const button=(name,fn)=>{const b=el('button','',name);b.type='button';b.onclick=fn;return b};
 const request=async(type,data={})=>{
  const safe=type==='history:read';let last;
  for(let attempt=0;attempt<(safe?2:1);attempt++){
   try{const result=await chrome.runtime.sendMessage({type,...data});if(result)return result}
   catch(err){last=String(err?.message||err);if(/context invalidated|extension context/i.test(last))return {ok:false,code:'invalidated',error:'Helper was updated. Reload this Elysium tab to reconnect.'}}
   if(safe&&attempt===0)await new Promise(resolve=>setTimeout(resolve,300));
  }
  return {ok:false,code:'offline',error:'Helper did not respond. Retry, or reload this tab if it was recently updated.'};
 };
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
 function observation(event){
  const p=event?.progress;
  if(event?.evidence!=='played'||!p||!Number.isFinite(p.position)||!Number.isFinite(p.duration)||p.position<0||p.duration<1||p.duration>86400||p.position>p.duration)return null;
  return p;
 }
 function partial(event){const p=observation(event);return !!(p&&p.position>=1&&p.position/p.duration<.95)}
 function namedOpen(e){
  if(e.evidence!=='opened'||!['results','launcher'].includes(e.source)||!e.title||e.title.trim().toLowerCase()===e.service?.toLowerCase())return false;
  try{const u=new URL(e.url);if(!['http:','https:'].includes(u.protocol)||u.username||u.password)return false;return (u.origin==='https://www.youtube.com'&&u.pathname==='/watch'&&/^[A-Za-z0-9_-]{11}$/.test(u.searchParams.get('v')||''))||!/^\/(?:home|browse|watch|tv)?\/?$/i.test(u.pathname)}catch{return false}
 }
 function resumeEvents(events,kind){
  // Keep the exact latest link for every episode or app. Don't conflate episodes
  // just because their provider exposes the same series title. Opened search
  // results are useful return links but are never promoted to playback evidence.
  const sorted=events.filter(e=>e.kind===kind&&(kind==='watch'?(named(e)||namedOpen(e)):e.evidence==='opened')).sort((a,b)=>(observation(b)?.at||b.at)-(observation(a)?.at||a.at));
  const unique=new Map();
  for(const event of sorted){
   const previous=unique.get(event.url);
   if(!previous||(kind==='watch'&&named(event)&&!named(previous)))unique.set(event.url,event);
  }
  const rows=[...unique.values()];
  const rank=e=>partial(e)?2:named(e)?1:0;
  return kind==='watch'?rows.sort((a,b)=>rank(b)-rank(a)||(observation(b)?.at||b.at)-(observation(a)?.at||a.at)):rows;
 }
 // One cross-tab continuation, ranked by actual session recency rather than
 // the largest play count or an older unfinished title. Preserve the best
 // observed playback evidence if that exact title was opened again later.
 function universalContinue(events){
  if(!Array.isArray(events))return null;
  const valid=e=>{
   if(!e||typeof e.title!=='string'||!e.title.trim()||!Number.isFinite(e.at)||typeof e.url!=='string')return false;
   if(e.kind==='watch')return (named(e)&&e.source!=='manual'||namedOpen(e))&&namedOpen({...e,evidence:'opened',source:'results'});
   if(e.kind!=='play'||e.evidence!=='opened')return false;
   try{const u=new URL(e.url);return !u.username&&!u.password&&(['http:','https:'].includes(u.protocol)||/^elysium:\/\/(?:ps5|steam|moon|retro|dolphin|ps2|psp)$/.test(e.url)||e.url==='elysium-flashpoint://play')}catch{return false}
  };
  const rows=events.filter(valid);
  const when=e=>Math.max(e.at,Number.isFinite(observation(e)?.at)?observation(e).at:0);
  const recent=rows.reduce((best,e)=>!best||when(e)>when(best)?e:best,null);
  if(!recent)return null;
  // Reopening an exact title must not replace its known player position.
  if(recent.kind==='watch'){
   const played=rows.filter(e=>e.url===recent.url&&e.kind==='watch'&&named(e))
     .reduce((best,e)=>!best||when(e)>when(best)?e:best,null);
   if(played)return played;
  }
  return recent;
 }
 function resumeURL(event){
  if(event.source==='youtube'&&partial(event)){
   try{const u=new URL(event.url);if(u.origin==='https://www.youtube.com'&&u.pathname==='/watch'&&/^[A-Za-z0-9_-]{11}$/.test(u.searchParams.get('v')||'')){u.searchParams.set('t',String(Math.floor(event.progress.position)));return u.href}}catch{}
  }
  return event.url;
 }
 function clock(seconds){
  const s=Math.floor(seconds),h=Math.floor(s/3600),m=Math.floor(s%3600/60),r=String(s%60).padStart(2,'0');
  return h?h+':'+String(m).padStart(2,'0')+':'+r:m+':'+r;
 }
 function detail(event){
  if(event.kind==='play')return 'Reopen app · '+event.service;
  if(event.evidence==='opened')return 'Reopen link · '+event.service+' · playback not observed';
  const p=observation(event);
  if(!p)return 'Reopen title · '+event.service;
  const time='Last seen '+clock(p.position)+' / '+clock(p.duration);
  return (partial(event)?'Continue':'Reopen title')+' · '+event.service+' · '+time;
 }
 function meter(event){
  const p=observation(event);if(!p)return null;
  const bar=el('progress','ehResumeMeter');bar.max=p.duration;bar.value=p.position;
  bar.setAttribute('aria-label','Last observed player position: '+clock(p.position)+' of '+clock(p.duration));return bar;
 }
 function link(event,caption,resume=false){
  const a=el('a','ehLink',caption||event.title);a.href=resume?resumeURL(event):event.url;a.target='_blank';a.rel='noopener noreferrer';
  if(/^(?:elysium:|elysium-flashpoint:\/\/play$)/.test(event.url))a.removeAttribute('target');
  const log=()=>request('history:record',{kind:event.kind,title:event.title,url:event.url,app:event.evidence==='app'});
  a.addEventListener('click',log);a.addEventListener('auxclick',e=>{if(e.button===1)log()});
  return a;
 }
 function resumeLink(event){
  const a=link(event,event.title,true);a.classList.add('ehResumeCard');a.textContent='';
  a.append(el('span','ehResumeName',event.title),el('small','ehResumeMeta',detail(event)));
  const p=meter(event);if(p)a.append(p);
  a.setAttribute('aria-label',event.title+' · '+detail(event));return a;
 }
 // Local-title roulette, with explicit modes. Only exact named title links from
 // this device are candidates; app opens and title-less player events are excluded.
 function queueTitles(){
  const raw=document.getElementById('elyCompanionQueueButton')?.dataset.elyQueue;
  if(typeof raw!=='string'||raw.length>35000)return [];
  try{
   const items=JSON.parse(raw);if(!Array.isArray(items))return [];
   return items.slice(0,20).flatMap(q=>{
    if(!q||typeof q.id!=='string'||!q.title||typeof q.title!=='string'||q.title.length>100)return [];
    let url='';if(q.url){const u=new URL(q.url);if(!['http:','https:'].includes(u.protocol)||u.username||u.password)return [];url=u.href}
    return [{kind:'watch',title:q.title,url,service:'Companion queue',evidence:'queued',source:'companion',queueId:q.id}];
   });
  }catch{return []}
 }
 const rouletteId=e=>e?.url||('queue:'+e?.queueId);
 function roulettePool(events,scope='unfinished',queue=[]){
  const rows=resumeEvents(events,'watch').filter(e=>namedOpen({...e,evidence:'opened',source:'results'}));
  if(scope==='queued')return queue;
  if(scope==='unfinished')return rows.filter(partial);
  if(scope==='mix'){const seen=new Set(rows.map(rouletteId));return [...rows,...queue.filter(e=>!seen.has(rouletteId(e)))]}
  return [];
 }
 function roulettePick(rows,previous='',random=Math.random){
  if(!rows.length)return null;
  const available=rows.filter(e=>rouletteId(e)!==previous);
  const choices=available.length?available:rows;
  return choices[Math.min(choices.length-1,Math.max(0,Math.floor(random()*choices.length)))]||null;
 }
 function rouletteDetail(e){
  if(e.evidence==='queued')return 'Queued on this TV · playback not observed';
  if(e.evidence==='opened')return 'Opened here · playback not observed · '+e.service;
  if(e.source==='manual')return 'Marked watched manually · '+e.service;
  const observed=observation(e);
  if(observed)return (partial(e)?'Unfinished playback observed':'Playback observed')+' · '+e.service+' · '+clock(observed.position)+' / '+clock(observed.duration);
  return 'Named playback observed · '+e.service;
 }
 function mount(root,kind,{close=null,switchKinds=false}={}){
  let state={enabled:false,youtube:false,netflix:false,hulu:false,prime:false,events:[]},mode='resume',filter='',dayLimit=50,problem='',rouletteScope='unfinished',rouletteChoice=null,rouletteKey='';
  function message(text){list.replaceChildren(el('p','ehEmpty',text))}
  const title=el('h2','','History'),header=el('header','ehHead');header.append(title);
  if(close)header.append(button('Done',close));
  const status=el('p','ehStatus24','Checking recording…');status.setAttribute('role','status');
  const recovery=el('div','ehControls');recovery.hidden=true;recovery.append(button('Retry connection',()=>update(request('history:read'))),button('Reload this tab',()=>location.reload()));
  const lane=el('div','ehControls'), controls=el('div','ehControls'),list=el('div','ehList'), settings=el('div','ehSettings');
  const search=el('input','ehFilter');search.type='search';search.placeholder='Find a title or service';search.setAttribute('aria-label','Filter history');
  const count=el('small','ehCount');
  if(switchKinds){for(const k of ['watch','play']){const b=button(k==='watch'?'Watch':'Play',()=>{kind=k;mode='resume';filter='';search.value='';render()});b.dataset.kind=k;lane.append(b)}}
  const tabs=['resume','recent','most','opened','full','roulette'].map(k=>{const b=button({resume:'Resume',recent:'Recent',most:'Most Watched',opened:'Opened',full:'All Activity',roulette:'Roulette'}[k],()=>{mode=k;dayLimit=50;render()});b.dataset.mode=k;controls.append(b);return b});
  const roulettePanel=el('section','ehRoulette'),rouletteModes=el('div','ehControls'),rouletteActions=el('div','ehControls');
  roulettePanel.setAttribute('aria-label','Media roulette');
  const rouletteDescription=el('p','ehHint','Pick from the phone’s media queue or titles already recorded on this device. Unfinished uses observed incomplete playback; Mix includes queued, played, manually marked or opened titles. Nothing opens until you choose it.');
  const scopeButtons=[['unfinished','Unfinished'],['queued','Queued'],['mix','Mix']].map(([id,label])=>{
   const b=button(label,()=>{if(rouletteScope!==id){rouletteScope=id;rouletteChoice=null}paintRoulette()});b.dataset.scope=id;return b;
  });
  const rouletteResult=el('div','ehRouletteResult');rouletteResult.setAttribute('aria-live','polite');
  const draw=button('Draw a title',()=>{const chosen=roulettePick(roulettePool(state.events,rouletteScope,queueTitles()),rouletteChoice?rouletteId(rouletteChoice):'');rouletteChoice=chosen;paintRoulette()});
  rouletteModes.append(...scopeButtons);rouletteActions.append(draw);
  roulettePanel.append(rouletteDescription,rouletteModes,rouletteActions,rouletteResult);
  function paintRoulette(){
   const pool=roulettePool(state.events,rouletteScope,queueTitles()),choice=pool.find(e=>rouletteChoice&&rouletteId(e)===rouletteId(rouletteChoice))||null;
   rouletteChoice=choice;
   scopeButtons.forEach(b=>{b.setAttribute('aria-pressed',String(b.dataset.scope===rouletteScope));if(b.dataset.scope==='queued')b.hidden=!document.getElementById('elyCompanionQueueButton')});
   draw.textContent=choice?'Draw again':'Draw a title';
   draw.disabled=!pool.length||!!choice&&pool.length===1;
   const key=JSON.stringify([rouletteScope,pool.length,choice]);
   if(key===rouletteKey)return;
   rouletteKey=key;rouletteResult.replaceChildren();
   if(!pool.length){
    rouletteResult.append(el('p','ehEmpty',rouletteScope==='unfinished'?'No observed unfinished titles. Track a compatible player or choose Mix.':rouletteScope==='queued'?'No titles in the companion queue. Add one from your phone, then select Queued again.':'No named local titles. Play a compatible video, open a search result or add a title to your queue.'));
    return;
   }
   rouletteResult.append(el('small','ehCount',pool.length+' eligible '+(pool.length===1?'title':'titles')));
   if(!choice){rouletteResult.append(el('p','ehEmpty','Ready when you are. Draw once to reveal a title.'));return}
   const title=el('h3','ehRouletteTitle',choice.title),detail=el('p','ehRouletteMeta',rouletteDetail(choice));
   rouletteResult.append(title,detail);
   const progress=meter(choice);if(progress)rouletteResult.append(progress);
   const open=choice.evidence==='queued'&&!choice.url?button('Search selected title',()=>document.dispatchEvent(new CustomEvent('elysium:companion-search',{detail:choice.title}))):link(choice,partial(choice)?'Continue selected title':'Open selected title',true);
   open.classList.add('ehRouletteLaunch');open.setAttribute('aria-label',open.textContent+': '+choice.title);
   rouletteResult.append(open);
   if(pool.length===1)rouletteResult.append(el('small','ehHint','Only one eligible title right now.'));
  }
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
  root.append(header,status,recovery,lane,controls,search,list,count,roulettePanel,settings,services,manual,hint);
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
   status.dataset.state=problem?'error':state.enabled?'on':'off';recovery.hidden=!problem;
   title.textContent=(kind==='watch'?'Watch':'Play')+' History';
   [...lane.children].forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.kind===kind)));
   const events=state.events.filter(inRecord);
   tabs[0].textContent=kind==='watch'?'Resume titles':'Reopen apps';
   tabs[1].textContent=kind==='watch'?'Recently Watched':'Recent launches';
   tabs[2].textContent=kind==='watch'?'Most Watched':'Most Launched';
   tabs[3].hidden=tabs[5].hidden=kind!=='watch';
   const rouletteActive=kind==='watch'&&mode==='roulette';
   roulettePanel.hidden=!rouletteActive;search.hidden=list.hidden=count.hidden=rouletteActive;
   if(!rouletteActive){rouletteChoice=null;rouletteKey='';}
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
    ?'Positions reflect visible playback on this device. YouTube opens at its observed timestamp; other services manage their own resume. Reopen links from searches are never counted as watched.'
    :'Play reopens saved launch shortcuts. Game titles, save states and progress are not observed inside external clients.';
   list.replaceChildren();
   count.textContent=events.length?events.length+' recorded '+(events.length===1?'event':'events'):'';
   if(rouletteActive){paintRoulette();return}
   if(mode==='resume'){
    const items=resumeEvents(events,kind).slice(0,12);
    if(!items.length){message(state.enabled?(kind==='watch'?'Nothing to resume yet. Enable a compatible service and watch a named video.':'No apps launched yet. Select an app from Play.'):'History is paused. Enable recording to begin.');return}
    list.append(...items.map(resumeLink));return;
   }
   if(mode==='full'||mode==='opened'){const rows=mode==='opened'?events.filter(e=>e.evidence!=='played'):events;if(rows.length)paintFull(rows);else message(state.enabled?'No matching activity yet.':'History is paused. Enable it to begin recording.');return}
   let cards=groups(events,kind,kind==='watch');
   if(mode==='most')cards.sort((a,b)=>b.count-a.count||b.top.at-a.top.at);
   cards=cards.slice(0,mode==='recent'?12:24);
   if(!cards.length){message(state.enabled?(kind==='watch'?'No named plays yet. Turn on a supported service below, open a fresh player tab, and watch for about a minute.':'No launches yet. Open an app from Play.'):'History is paused. Enable it to begin recording.');return}
   list.append(...cards.map(groupedCard));
  }
  async function update(task){const r=await task;if(r?.ok&&Array.isArray(r.events)){state=r;problem='';render()}else{problem=r?.error||'Helper did not respond. Retry connection.';render()}return r}
  render();return {refresh:()=>update(request('history:read')),render};
 }
 return {el,button,request,mount,link,groups,resumeEvents,resumeLink,resumeURL,partial,detail,roulettePool,roulettePick,rouletteDetail,universalContinue};
})();
