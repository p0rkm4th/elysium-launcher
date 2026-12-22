const assert=require('node:assert/strict'),{chromium}=require('playwright'),path=require('node:path'),{pathToFileURL}=require('node:url');
const near=(a,b,msg)=>assert.ok(Math.abs(a-b)<=1.2,msg+': '+a+' vs '+b);
const chrome=process.env.ELYSIUM_TEST_BROWSER;
const root=path.resolve(process.argv[2]);
const privateEdition=process.argv[3]==='private';
async function snapshot(page,tab){
 const id={watch:'tiles',play:'games',admin:'adminTiles'}[tab];
 return page.locator('#'+id).evaluate(g=>{
   const rect=e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.width,r.height,r.right,r.bottom]};
   return {grid:rect(g),pager:g.nextElementSibling?.matches('.elyPagerNext')?rect(g.nextElementSibling):null,pattern:g.dataset.rowLengths28,size:parseFloat(getComputedStyle(g).getPropertyValue('--i26')),overflow:[g.scrollWidth-g.clientWidth,g.scrollHeight-g.clientHeight],
   tiles:[...g.children].filter(x=>x.getClientRects().length).sort((a,b)=>Number(a.style.gridRowStart)-Number(b.style.gridRowStart)||Number(a.style.gridColumnStart)-Number(b.style.gridColumnStart)).map(e=>{
    const icon=e.matches('.ytwrap')?e.querySelector('a').firstElementChild:e.firstElementChild;
    return rect(icon);
   })};
 });
}
function check(s,total){
 assert.equal(s.tiles.length,total);
 assert.ok(s.overflow[0]<=1, 'horizontal overflow: '+s.overflow);
 if(!total)return [];
 const lens=s.pattern.split(',').map(Number);
 assert.equal(lens.reduce((a,b)=>a+b),total);
 assert.ok(Math.max(...lens)-Math.min(...lens)<=1);
 const groups=[];let at=0;
 for(const n of lens){const r=s.tiles.slice(at,at+n);at+=n;groups.push(r);
  const mid=(s.grid[0]+s.grid[4])/2;
  near((r[0][0]+r.at(-1)[4])/2,mid,'row centered');
  for(const t of r){
   near(t[1],r[0][1],'tops align');near(t[2],s.size,'tile width');near(t[3],s.size,'tile height');
   assert.ok(t[0]>=s.grid[0]-1&&t[4]<=s.grid[4]+1);
  }
 }
 // The intended icon rectangle itself is centered (not the caption rows).
 if(s.overflow[1]<=1){
  near((groups[0][0][1]+groups.at(-1)[0][5])/2,(s.grid[1]+s.grid[5])/2,'vertical icon center');
 }
 const pitch=groups.find(r=>r.length>1);
 if(pitch){
  const xPitch=pitch[1][0]-pitch[0][0];
  for(const r of groups)for(let i=1;i<r.length;i++)near(r[i][0]-r[i-1][0],xPitch,'horizontal pitch');
  for(let i=1;i<groups.length;i++)near(groups[i][0][1]-groups[i-1][0][1],xPitch,'equal vertical and horizontal pitch');
 }
 return groups;
}
async function navigate(p,tab){
 await p.locator('#'+tab).click();
 const id={watch:'tiles',play:'games',admin:'adminTiles'}[tab];
 await p.waitForFunction(id=>!!document.getElementById(id)?.dataset.rowLengths28,id);
 await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
 return snapshot(p,tab);
}
(async()=>{
const browser=await chromium.launch({executablePath:chrome,headless:true});
try{
 const p=await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
 const errors=[];p.on('pageerror',err=>errors.push(err.message));
 if(!privateEdition)await p.addInitScript(()=>{const node={id:'work',label:'Work',enabled:true,slots:{},shortcuts:Array.from({length:17},(_,i)=>({name:i%2?'Local service '+(i+1):'A much longer media server title '+(i+1),url:'https://example.com/'+i,kind:'node'}))};localStorage.setItem('elysium.public.profile.v1',JSON.stringify({format:'elysium.tabs',version:1,tabs:[node],settings:{}}))});
 await p.goto(pathToFileURL(path.join(root,'Elysium.html')).href);
 let prev;
 for(const [width,height] of [[1280,720],[1920,1080],[3840,2160],[1100,440],[390,720]]){
   await p.setViewportSize({width,height});
   // Simulate the history strip populated on Watch but empty on Play.
   await p.evaluate(()=>{
    let aside=document.querySelector('main>.ehQuick');
    if(!aside){
     aside=document.createElement('aside');aside.className='ehQuick';
     document.querySelector('main>footer').before(aside);
     const title=document.createElement('strong');title.textContent='Recently watched';aside.append(title);
     for(let i=0;i<3;i++){const item=document.createElement('a');item.className='ehLink';item.href='https://example.com';item.textContent='A recent title '+i;aside.append(item)}
     new MutationObserver(()=>aside.hidden=document.querySelector('#watch').getAttribute('aria-pressed')!=='true').observe(document.querySelector('#watch'),{attributes:true,attributeFilter:['aria-pressed']});
    }
   });
   const watch=await navigate(p,'watch'), play=await navigate(p,'play');
   const w=check(watch,10),g=check(play,10);
   for(const s of [watch,play])assert.ok(s.overflow[1]<=1);
   assert.equal(watch.pattern,play.pattern);
   assert.equal(watch.size,play.size,JSON.stringify({width,height,watch:watch.grid,play:play.grid,watchPager:watch.pager,playPager:play.pager}));
   for(let i=0;i<10;i++)for(let k=0;k<4;k++)near(watch.tiles[i][k],play.tiles[i][k],'Watch/Play icon box '+i+' coordinate '+k);
   if(width>=1100){
    assert.equal(watch.pattern,'5,5');assert.equal(play.pattern,'5,5');
    for(let i=0;i<5;i++)near(w[0][i][0]+w[0][i][2]/2,g[0][i][0]+g[0][i][2]/2,'Watch/Play column');
   }
   if(width===1920)assert.ok(prev<watch.size,'resize should enlarge icon');prev=watch.size;
   const links=p.locator('#games>a');await links.first().focus();await p.keyboard.press('ArrowRight');
   assert.equal(await p.locator('#games > a:focus').count(),1);
   assert.ok(await links.nth(1).evaluate(el=>el===document.activeElement));
   if(width>=1100){await p.keyboard.press('ArrowDown');assert.ok(await links.nth(6).evaluate(el=>el===document.activeElement))}
   const work=await navigate(p,'admin');check(work,10);
   assert.ok(work.overflow[1]<=1,'Work page should fit: '+work.overflow);
   if(width>=1100)assert.equal(work.pattern,'5,5');
   await p.locator('#adminTiles>*:visible').first().focus();await p.keyboard.press('PageDown');
   await p.waitForFunction(()=>document.querySelector('#adminTiles').dataset.elyPage==='2');
   check(await snapshot(p,'admin'),10);
   await p.keyboard.press('PageUp');await p.waitForFunction(()=>document.querySelector('#adminTiles').dataset.elyPage==='1');
   console.log('PASS',privateEdition?'private':'sanitized',width+'x'+height,'Watch',watch.pattern,'Play',play.pattern,'Work',work.pattern);
 }
 // Retain import order in a larger list; a compact pager caps each view at ten.
 await p.setViewportSize({width:390,height:420});
 await p.locator('#adminTiles').evaluate(g=>{
   const template=g.firstElementChild;
   for(let i=0;i<18;i++)g.append(template.cloneNode(true));
 });
 await p.waitForFunction(()=>[...document.querySelectorAll('#adminTiles>*')].length===35&&document.querySelector('#adminTiles').dataset.elyPageCount==='4');
 check(await snapshot(p,'admin'),10);
 for(let i=0;i<3;i++)await p.locator('#adminView .elyPagerNext').getByRole('button',{name:'Next app page'}).click();
 await p.waitForFunction(()=>document.querySelector('#adminTiles').dataset.elyPage==='4');
 check(await snapshot(p,'admin'),10);
 assert.ok(await p.locator('#adminTiles>*').last().isVisible());
 await p.setViewportSize({width:1920,height:1080});
 await navigate(p,'watch');
 await p.locator('#tiles').evaluate(g=>{g.lastElementChild.remove();g.lastElementChild.remove()});
 await p.waitForFunction(()=>document.querySelector('#tiles').dataset.rowLengths28==='5,4');
 check(await snapshot(p,'watch'),9);
 assert.deepEqual(errors,[]);
 console.log('PASS full rows, in-place resize, arrow navigation, large-catalog paging');
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
