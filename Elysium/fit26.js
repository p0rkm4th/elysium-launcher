(function(){
'use strict';
const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
function layout(count,width,height,scale){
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
 const candidates=[];
 for(let cols=1;cols<=Math.min(count,Math.max(1,Math.floor((rawWidth+gap)/48)));cols++){
  const rows=Math.ceil(count/cols);
  if(cols!==Math.ceil(count/rows))continue;
  // A long single strip is not a balanced grid. Still allow it on very short windows.
  const cell=Math.floor((rawWidth-gap*(cols-1))/cols);
  const icon=Math.floor(Math.min(maxIcon,cell/1.22,
    (rawHeight-gapY*(rows-1))/rows-text));
  if(icon>=1&&cell>=cellFor(icon))candidates.push({cols,rows,cell,icon});
 }
 const full=c=>count%c.rows===0;
 const strip=c=>count>=7&&(c.rows===1||c.cols===1);
 const orientation=c=>(width>=height?c.cols>=c.rows:c.rows>=c.cols)?0:.18;
 const shape=c=>Math.abs(Math.log(c.cols/c.rows))+orientation(c);
 const largest=Math.max(0,...candidates.map(c=>c.icon));
 const normal=candidates.filter(c=>!strip(c)&&c.icon>=floor);
 const viable=normal.length?normal:candidates.filter(c=>c.icon>=floor);
 let chosen;
 if(viable.length){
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
  const cols=clamp(Math.floor((rawWidth-16+gap)/(cell+gap)),1,count);
  chosen={cols,rows:Math.ceil(count/cols),icon:Math.min(floor,rawWidth),cell};
 }
 const {cols,rows,icon}=chosen;
 const cell=Math.min(chosen.cell,cellFor(icon),rawWidth);
 return {cols,rows,icon,cell,pad,gap,gapY,font,captionGap,labelHeight,badge,row:icon+text};
}
function fit(grid,kind){
 grid.classList.add('autoTiles26','alignedTiles28');
 grid.dataset.fitKind28=kind;
 let lastKey='',lastTiles=[];
 function measure(){
  const w=grid.offsetWidth,h=grid.clientHeight;if(!w||!h)return;
  const tiles=[...grid.children].filter(e=>!e.hidden&&e.matches('a,button,.ytwrap'));
  if(!tiles.length)return;
  const scale=Math.min(innerWidth,innerHeight),key=[w,h,scale,tiles.length].join(':');
  if(key===lastKey&&tiles.every((e,i)=>e===lastTiles[i]))return;
  lastKey=key;lastTiles=tiles;
  const f=layout(tiles.length,w,h,scale);
  const pixels={'--i26':f.icon,'--r26':f.row,'--c26':f.cell,'--p26':f.pad,
   '--half28':(f.cell+f.gap)/2,'--rowGap28':f.gapY,'--font28':f.font,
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
  const pattern=lengths.join(',');if(grid.dataset.rowLengths28!==pattern)grid.dataset.rowLengths28=pattern;
 }
 let pending=false;
 function queue(){if(!pending){pending=true;requestAnimationFrame(()=>{pending=false;measure()})}}
 new ResizeObserver(queue).observe(grid);
 new MutationObserver(queue).observe(grid,{childList:true});
 queue();
}
window.ElysiumTileFit=fit;
})();
