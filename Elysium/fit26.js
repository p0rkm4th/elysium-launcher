(function(){
'use strict';
const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
function layout(count,width,height,scale,tablet=false){
 const pad=Math.round(clamp(scale*.012,6,26));
 const gap=Math.round(clamp(scale*.021,10,45));
 const gapY=Math.round(clamp(scale*.020,8,43));
 const font=Math.round(clamp(scale*.017,12,36));
 const captionGap=Math.round(clamp(scale*.009,4,15));
 const labelHeight=Math.ceil(font*2.36);
 const badge=Math.ceil(font*1.07);
 const text=captionGap+labelHeight+badge;
 const maxIcon=Math.round(clamp(scale*.30,60,560));
 const floor=Math.round(clamp(scale*.082,44,180));
 const rawWidth=Math.max(1,width-pad*2),rawHeight=height-pad*2;
 const cellFor=icon=>Math.ceil(Math.max(font*4.5,icon*1.22));
 // Tablet tiles share one center-to-center pitch on both axes, including
 // the caption/badge reservation below each icon.
 const pitchFor=icon=>Math.max(cellFor(icon),icon+text)+gap;
 const candidates=[];
 for(let cols=1;cols<=Math.min(count,Math.max(1,Math.floor((rawWidth+gap)/48)));cols++){
  const rows=Math.ceil(count/cols);
  if(cols!==Math.ceil(count/rows))continue;
  // A long single strip is not a balanced grid. Still allow it on very short windows.
  if(tablet){
   // Reserve equal space above the visible icons and below for captions.
   // Binary search for the largest icon that fits the available rectangle.
   let lo=1,hi=maxIcon,icon=0;
   while(lo<=hi){
    const mid=Math.floor((lo+hi)/2),pitch=pitchFor(mid);
    if(cellFor(mid)+(cols-1)*pitch<=rawWidth && mid+(rows-1)*pitch+2*text<=rawHeight){icon=mid;lo=mid+1}
    else hi=mid-1;
   }
   if(icon)candidates.push({cols,rows,cell:cellFor(icon),icon});
  }else{
   const cell=Math.floor((rawWidth-gap*(cols-1))/cols);
   const icon=Math.floor(Math.min(maxIcon,cell/1.22,
     (rawHeight-gapY*(rows-1))/rows-text));
   if(icon>=1&&cell>=cellFor(icon))candidates.push({cols,rows,cell,icon});
  }
 }
 const full=c=>count%c.rows===0;
 const strip=c=>count>=7&&(c.rows===1||c.cols===1);
 const orientation=c=>(width>=height?c.cols>=c.rows:c.rows>=c.cols)?0:.18;
 const shape=c=>Math.abs(Math.log(c.cols/c.rows))+orientation(c);
 const largest=Math.max(0,...candidates.map(c=>c.icon));
 const normal=candidates.filter(c=>!strip(c)&&c.icon>=floor);
 const viable=normal.length?normal:candidates.filter(c=>c.icon>=floor);
 let chosen;
 // Keep a physical TV tablet grid at no more than five columns/two rows.
 // Very narrow screens retain the existing responsive arrangement.
 const desired=count<=5?count:Math.ceil(count/2);
 const tv=tablet&&innerWidth>=850&&innerWidth>=innerHeight;
 const fixed=tv&&candidates.find(c=>c.cols===desired&&c.rows===Math.ceil(count/desired));
 if(fixed){chosen=fixed;}else if(viable.length){
  const best=Math.max(...viable.map(c=>c.icon));
  const equal=viable.filter(c=>full(c)&&(width<540&&width<height&&c.cols>3
   ?c.icon>=best*.88:(c.icon>=best*.72||c.icon>=floor*1.45)));
  const pool=equal.length?equal:viable.filter(c=>c.icon>=best*.86);
  pool.sort((a,b)=>(shape(a)-shape(b))+(b.icon-a.icon)/best*.75||b.cols-a.cols);
  chosen=pool[0];
 }else if(largest>=floor*.95){
  chosen=candidates.find(c=>c.icon===largest);
 }else{
  // Keep icons legible when an unusually short viewport or imported catalog needs scrolling.
  const cell=cellFor(floor);
  const pitch=tablet?pitchFor(floor):cell+gap;
  const cols=clamp(tablet?Math.floor((rawWidth-16-cell)/pitch)+1:Math.floor((rawWidth-16+gap)/(cell+gap)),1,count);
  chosen={cols,rows:Math.ceil(count/cols),icon:Math.min(floor,rawWidth),cell};
 }
 const {cols,rows,icon}=chosen;
 const cell=Math.min(chosen.cell,cellFor(icon),rawWidth);
 const row=icon+text;
 // Preserve mobile scrolling if the viewport cannot fit even the minimum.
 // Otherwise center the visible icon rectangle, not the invisible caption slots.
 const pitch=tablet?pitchFor(icon):cell+gap;
 const centerPad=tablet?Math.min(text,Math.max(0,rawHeight-row-(rows-1)*pitch)):0;
 return {cols,rows,icon,cell,pad,padTop:pad+centerPad,gap:pitch-cell,gapY:tablet?pitch-row:gapY,font,captionGap,labelHeight,badge,row};
}
const controllers=new Map();
function tablet(){return !document.body.dataset.elysiumLayout||document.body.dataset.elysiumLayout==='tablet'}
function tileFocus(tile){return tile?.matches('.ytwrap')?tile.querySelector('a[href]'):tile}
function activePager(){return [...controllers.values()].find(c=>c.visible())}
window.ElysiumTabletPages={move(direction){return activePager()?.edge(direction)||false},page(direction){return activePager()?.turn(direction,true)||false}};
const style=document.createElement('style');
style.textContent=`
 [data-ely-page-hidden]{display:none!important}
 body:is(:not([data-elysium-layout]),[data-elysium-layout="tablet"]) main :is(#tiles,#games).alignedTiles28,
 body:is(:not([data-elysium-layout]),[data-elysium-layout="tablet"]) #adminTiles.alignedTiles28{
  padding-top:var(--padTop28,var(--p26));
 }
 .elyPagerNext{display:flex;flex:none!important;align-items:center;justify-content:center;gap:clamp(6px,1.2vmin,14px);align-self:center;max-width:100%;margin:0 auto;padding:3px 6px;border:1px solid var(--aeroEdge,#9edbef55);border-radius:12px;background:linear-gradient(150deg,#ffffff15,transparent 70%);font-size:clamp(12px,1.45vmin,20px);color:var(--aeroInk,#f1f8ff)}
 .elyPagerNext[hidden]{display:none!important}
 .elyPagerNext[data-ely-pager-placeholder]{visibility:hidden!important;pointer-events:none}
 /* The old five-row media grid auto-placed a visible Watch pager after
    the footer when the history shelf occupied row 4, while hidden Play
    history let its placeholder land inside row 4. Use one explicit pager
    track on both media tabs; auto collapses to zero if no pager is shown. */
 body:is(:not([data-elysium-layout]),[data-elysium-layout="tablet"]) main:has(>.alignedTiles28){
  grid-template-rows:auto var(--elySearch30,42px) minmax(0,1fr) auto var(--elyHistory30,0px) auto
 }
 body:is(:not([data-elysium-layout]),[data-elysium-layout="tablet"]) main:has(>.alignedTiles28)>.elyPagerNext{grid-row:4;grid-column:1;justify-self:center}
 body:is(:not([data-elysium-layout]),[data-elysium-layout="tablet"]) main:has(>.alignedTiles28)>.ehQuick{grid-row:5}
 body:is(:not([data-elysium-layout]),[data-elysium-layout="tablet"]) main:has(>.alignedTiles28)>footer{grid-row:6}
 body:is(:not([data-elysium-layout]),[data-elysium-layout="tablet"]) main:has(>.alignedTiles28)>#adminView{grid-row:2/6}
 .elyPagerNext button{min-width:clamp(38px,5vmin,62px);min-height:clamp(30px,4.1vmin,46px);font-size:clamp(16px,2vmin,24px);padding:3px 10px;border-radius:8px;border:1px solid var(--aeroEdge,#a5dcf466);background:linear-gradient(#ffffff25,#ffffff05 49%,#0003 50%,#0002);color:inherit}
 .elyPagerNext button:disabled{opacity:.38}
 .elyPagerNext button:focus-visible{outline:2px solid var(--ice,#b0e7f0)!important;outline-offset:-3px!important}
 body[data-elysium-layout="tablet"] :is(#tiles,#games,#adminTiles){touch-action:pan-y}
 `;document.head.append(style);
document.addEventListener('keydown',e=>{
 if(!['PageUp','PageDown'].includes(e.key)||e.target.matches?.('input,select,textarea')||document.querySelector('dialog:modal'))return;
 if(window.ElysiumTabletPages.page(e.key==='PageDown'?1:-1)){e.preventDefault();e.stopImmediatePropagation()}
},true);
if(document.querySelector('#adminSettings')&&typeof window.move==='function'){
 const old=window.move;window.move=function(key,...args){if(window.ElysiumLayoutNav?.move(key))return;if((key==='Left'||key==='Right')&&window.ElysiumTabletPages.move(key==='Right'?1:-1))return;return old.call(this,key,...args)};
}
function fit(grid,kind){
 grid.classList.add('autoTiles26','alignedTiles28');
 grid.dataset.fitKind28=kind;
 let lastKey='',lastTiles=[],logical=[],page=0,pageCount=1,shown=[],rowLengths=[];
 const pager=document.createElement('div');pager.className='elyPagerNext';pager.hidden=true;pager.setAttribute('role','group');pager.setAttribute('aria-label','App pages');
 const label=document.createElement('span');label.setAttribute('aria-live','polite');
 const arrow=(text,name,delta)=>{const b=document.createElement('button');b.type='button';b.textContent=text;b.setAttribute('aria-label',name);b.onclick=()=>turn(delta,true);return b};
 const prev=arrow('‹','Previous app page',-1),next=arrow('›','Next app page',1);pager.append(prev,label,next);grid.after(pager);
 const visible=()=>tablet()&&pageCount>1&&!!grid.getClientRects().length&&!grid.closest('[hidden],[inert]')&&!document.querySelector('dialog:modal');
 function updatePage(){
  const all=[...grid.children].filter(e=>!e.hidden&&e.matches('a,button,.ytwrap'));
  // Re-rendering/re-sorting a whole tab starts at its most-used first page.
  if(logical.length&&all.length&&!all.some(e=>logical.includes(e)))page=0;
  logical=all;pageCount=tablet()?Math.max(1,Math.ceil(all.length/10)):1;
  page=Math.max(0,Math.min(pageCount-1,page));
  shown=tablet()?all.slice(page*10,page*10+10):all;
  // A short final page starts with its own titles and borrows the beginning
  // of the preceding page for the remaining slots. Reuse real nodes so links,
  // usage/history handlers and YouTube controls keep their identities.
  if(tablet()&&page>0&&shown.length<10)shown=shown.concat(all.slice((page-1)*10,(page-1)*10+10-shown.length));
  const set=new Set(shown);for(const e of grid.children)e.toggleAttribute('data-ely-page-hidden',tablet()&&all.includes(e)&&!set.has(e));
  // Reserve the matching page-control height on Watch/Play when either has
  // pagination, so a full ten-tile page still uses identical TV-sized cells.
  const peer=kind==='watch'?document.getElementById('games'):kind==='play'?document.getElementById('tiles'):null;
  const reserve=!!peer&&[...peer.children].filter(e=>!e.hidden&&e.matches('a,button,.ytwrap')).length>10;
  const hide=!tablet()||(!reserve&&pageCount<=1)||!grid.getClientRects().length||!!grid.closest('[hidden]');
  if(pager.hidden!==hide)pager.hidden=hide;
  pager.toggleAttribute('data-ely-pager-placeholder',!hide&&pageCount<=1);
  if(pageCount<=1)pager.setAttribute('aria-hidden','true');else pager.removeAttribute('aria-hidden');
  const text='Page '+(page+1)+' of '+pageCount;if(label.textContent!==text)label.textContent=text;
  if(prev.disabled!==(page===0))prev.disabled=page===0;if(next.disabled!==(page===pageCount-1))next.disabled=page===pageCount-1;
  for(const [name,value] of Object.entries({elyPage:page+1,elyPageCount:pageCount,elyPageVisible:shown.length}))if(grid.dataset[name]!==String(value))grid.dataset[name]=String(value);
 }
 function turn(delta,focus,row=0){
  if(!visible()||page+delta<0||page+delta>=pageCount)return false;
  page+=delta;measure();
  const index=Math.min(row,Math.max(0,rowLengths.length-1));
  const from=rowLengths.slice(0,index).reduce((a,b)=>a+b,0),len=rowLengths[index]||shown.length;
  const target=shown[Math.min(shown.length-1,delta>0?from:from+len-1)];
  if(focus)tileFocus(target)?.focus({preventScroll:true});
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches&&grid.getClientRects().length&&typeof grid.animate==='function')
   grid.animate([{transform:'translateX('+(delta>0?14:-14)+'px)',opacity:.68},{transform:'none',opacity:1}],{duration:130,easing:'ease-out'});
  return true;
 }
 function edge(delta){
  if(!visible())return false;
  const current=document.activeElement,index=shown.findIndex(e=>e===current||e.contains(current));if(index<0)return false;
  let from=0;for(let row=0;row<rowLengths.length;row++){
   const len=rowLengths[row];if(index<from+len){if(delta>0&&index===from+len-1||delta<0&&index===from)return turn(delta,true,row);return false}from+=len;
  }return false;
 }
 let touch=null,suppress=0;
 grid.addEventListener('pointerdown',e=>{if(e.pointerType==='touch')touch=[e.clientX,e.clientY]},{passive:true});
 grid.addEventListener('pointerup',e=>{if(!touch)return;const dx=e.clientX-touch[0],dy=e.clientY-touch[1];touch=null;if(Math.abs(dx)>48&&Math.abs(dx)>Math.abs(dy)*1.5&&turn(dx<0?1:-1,false))suppress=performance.now()+350});
 grid.addEventListener('pointercancel',()=>touch=null);
 grid.addEventListener('click',e=>{if(performance.now()<suppress){e.preventDefault();e.stopImmediatePropagation()}},true);
 controllers.set(grid,{visible,turn,edge});
 function measure(){
  updatePage();
  const w=grid.offsetWidth,h=grid.clientHeight;if(!w||!h)return;
  const tiles=shown;
  if(!tiles.length)return;
  const scale=Math.min(innerWidth,innerHeight),key=[w,h,scale,tiles.length,tablet()].join(':');
  if(key===lastKey&&tiles.every((e,i)=>e===lastTiles[i]))return;
  lastKey=key;lastTiles=tiles;
  const f=layout(tiles.length,w,h,scale,tablet());
  const pixels={'--i26':f.icon,'--r26':f.row,'--c26':f.cell,'--p26':f.pad,
   '--padTop28':f.padTop,'--half28':(f.cell+f.gap)/2,'--rowGap28':f.gapY,'--font28':f.font,
   '--captionGap28':f.captionGap,'--label28':f.labelHeight,'--badge28':f.badge};
  for(const [k,v] of Object.entries(pixels)){const s=v+'px';if(grid.style.getPropertyValue(k)!==s)grid.style.setProperty(k,s)}
  if(grid.style.getPropertyValue('--tracks28')!==String(f.cols*2-1))grid.style.setProperty('--tracks28',f.cols*2-1);
  const lengths=[];
  let i=0;
  for(let row=0;row<f.rows;row++){
   // Distribute leftovers instead of leaving one orphan (e.g. 6/6/5, not 8/8/1).
   const cells=Math.floor(tiles.length/f.rows)+(row<tiles.length%f.rows?1:0);
   lengths.push(cells);
   for(let col=0;col<cells;col++){
    const e=tiles[i++];
    const start=String(f.cols-cells+1+2*col),line=String(row+1);
    if(e.style.gridColumnStart!==start)e.style.gridColumnStart=start;
    if(e.style.gridRowStart!==line)e.style.gridRowStart=line;
    if(kind==='play'&&!e.classList.contains('tile26')&&!e.querySelector('.tileLabel28')){
     const parts=[...e.childNodes].filter(x=>x.nodeType===Node.TEXT_NODE&&x.textContent.trim());
     if(parts.length){const label=document.createElement('span');label.className='tileLabel28';label.textContent=parts.map(x=>x.textContent).join(' ').trim();parts.forEach(x=>x.remove());e.append(label)}
    }
   }
  }
  rowLengths=lengths;const pattern=lengths.join(',');if(grid.dataset.rowLengths28!==pattern)grid.dataset.rowLengths28=pattern;
 }
 let pending=false;
 function queue(){if(!pending){pending=true;requestAnimationFrame(()=>{pending=false;measure()})}}
 new ResizeObserver(queue).observe(grid);
 new MutationObserver(queue).observe(grid,{childList:true,attributes:true,attributeFilter:['hidden']});
 if(grid.parentElement)new MutationObserver(queue).observe(grid.parentElement,{attributes:true,attributeFilter:['hidden']});
 new MutationObserver(queue).observe(document.body,{attributes:true,attributeFilter:['data-elysium-layout']});
 queue();
}
window.ElysiumTileFit=fit;
})();
