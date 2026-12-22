const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});
try{
for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(','))for(const viewport of [{width:390,height:720},{width:1280,height:720},{width:3840,height:2160}]){
 const p=await b.newPage({viewport});const errs=[];p.on('pageerror',e=>errs.push(e.message));
 const url=pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href;
 await p.goto(url);await p.waitForFunction(()=>document.body.dataset.elysiumLayout==='tablet');
 const initial=await p.evaluate(()=>({theme:document.body.dataset.theme,texture:document.body.dataset.texture37,wall:getComputedStyle(document.body).backgroundImage}));
 const inventory=()=>p.locator('#tiles>a[href]').evaluateAll(xs=>xs.map(a=>[a.getAttribute('aria-label'),a.href]));
 const watch=await inventory();
 const utilities=await p.locator('main>footer>button').evaluateAll(xs=>xs.map(a=>a.id));
 // Test appearance picker rather than editing local storage manually.
 const menu=edition==='private'?'#adminSettings':'#settings';
 async function setLayout(id){
  await p.locator('#setup').click();
  if(edition==='private')await p.getByRole('button',{name:'Appearance',exact:true}).click();
  const panel=p.locator(menu+' [data-ely-layout-picker]');await panel.waitFor();
  if(await panel.getAttribute('open')===null)await panel.locator('summary').click();
  await panel.locator('[data-layout-option="'+id+'"]').click();
  assert.equal(await panel.locator('[data-layout-option="'+id+'"]').getAttribute('aria-pressed'),'true');
  await p.keyboard.press('Escape');if(await p.locator(menu).isVisible()){
    const close=p.locator(menu).getByRole('button',{name:/^(Done|Close)$/i}).last();if(await close.count())await close.click();
  }
  assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),id);
 }
 const grid=p.locator('#tiles');
 assert.equal(await grid.evaluate(e=>getComputedStyle(e).display),'grid');
 for(const mode of ['xmb','dashboard']){
  await setLayout(mode);
  await p.waitForFunction(()=>Array.from(document.querySelectorAll('#tiles>a[href]')).every(a=>a.dataset.layoutCaption));
  assert.deepEqual(await inventory(),watch);
  const links=p.locator('#tiles>a[href]');
  assert.ok(await links.count()>=5,'watch tiles');
  const geometry=await p.evaluate(()=>{const g=document.getElementById('tiles'), e=[...g.children].filter(a=>a.getClientRects().length);return {children:e.slice(0,3).map(a=>{let r=a.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]}),w:g.scrollWidth,cw:g.clientWidth,h:g.clientHeight,doc:document.documentElement.scrollWidth,view:innerWidth,cols:getComputedStyle(g).gridTemplateColumns}});
  assert.ok(geometry.h>80,JSON.stringify(geometry));
  assert.ok(geometry.w<=geometry.cw+1,JSON.stringify(geometry));
  assert.ok(geometry.doc<=geometry.view+1,JSON.stringify(geometry));
  const cols=geometry.cols.split(' ').length;
  assert.equal(cols,mode==='xmb'||viewport.width===390?1:viewport.width>=1750?3:2,JSON.stringify(geometry));
  assert.ok(geometry.children[1][1]!==geometry.children[0][1]||mode==='dashboard'&&viewport.width!==390,JSON.stringify(geometry));
  await links.first().focus();
  await p.keyboard.press(mode==='xmb'||viewport.width===390?'ArrowDown':'ArrowRight');
  assert.equal(await links.nth(1).evaluate(el=>el===document.activeElement),true,edition+' '+viewport.width+' '+mode+' keyboard movement');
  await p.locator('#play').click();
  const games=p.locator('#games>a[href]');await games.first().waitFor();assert.ok(await games.first().getAttribute('data-layout-caption'));
  await games.first().focus();await p.keyboard.press(mode==='xmb'||viewport.width===390?'ArrowDown':'ArrowRight');
  assert.equal(await games.nth(1).evaluate(el=>el===document.activeElement),true,edition+' '+viewport.width+' '+mode+' play navigation');
  if(mode==='xmb'){
   await p.keyboard.press('ArrowLeft');await p.waitForFunction(()=>document.querySelector('#watch').getAttribute('aria-pressed')==='true');
   assert.ok(await links.nth(1).evaluate(el=>el===document.activeElement),'XMB restored previous Watch focus');
   await p.keyboard.press('ArrowRight');await p.waitForFunction(()=>document.querySelector('#play').getAttribute('aria-pressed')==='true');
   assert.ok(await games.nth(1).evaluate(el=>el===document.activeElement),'XMB restored previous Play focus');
   // A pointer hovering an app is an XMB origin even when the last click
   // left focus elsewhere. Repeated arrows use keyboard focus, not stale hover.
   await p.locator('main>footer>button:visible').first().focus();
   await games.nth(1).hover();
   await p.keyboard.press('ArrowLeft');
   await p.waitForFunction(()=>document.getElementById('watch').getAttribute('aria-pressed')==='true');
   assert.ok(await p.evaluate(()=>document.querySelector('#tiles').contains(document.activeElement)),'hover crosses category and focuses app');
   await p.keyboard.press('ArrowRight');
   await p.waitForFunction(()=>document.getElementById('play').getAttribute('aria-pressed')==='true');
   assert.ok(await games.nth(1).evaluate(el=>el===document.activeElement),'stationary pointer does not strand XMB navigation');
  }
  if(mode==='dashboard'&&viewport.width>=760){
   await games.first().focus();await p.keyboard.press('ArrowLeft');
   assert.equal(await p.locator('#play').evaluate(el=>el===document.activeElement),true,'dashboard left enters category rail');
   await p.keyboard.press('ArrowRight');assert.equal(await games.first().evaluate(el=>el===document.activeElement),true,'dashboard right restores app focus');
  }
  await p.locator('#watch').click();
  assert.deepEqual(await inventory(),watch);
  await p.reload();assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),mode);
  assert.deepEqual(await p.evaluate(()=>({theme:document.body.dataset.theme,texture:document.body.dataset.texture37,wall:getComputedStyle(document.body).backgroundImage})),initial);
  if(mode==='xmb'&&viewport.width===1280)await p.screenshot({path:'/tmp/layout-xmb-'+edition+'.png'});
  if(mode==='dashboard'&&viewport.width===1280)await p.screenshot({path:'/tmp/layout-dashboard-'+edition+'.png'});
 }
 await setLayout('dock');
 assert.deepEqual(await inventory(),watch);
 assert.deepEqual(await p.locator('main>footer>button').evaluateAll(xs=>xs.map(a=>a.id)),utilities);
 const dock=await p.evaluate(()=>{const footer=document.querySelector('main>footer'),grid=document.getElementById('tiles'),f=footer.getBoundingClientRect(),g=grid.getBoundingClientRect(),buttons=[...footer.querySelectorAll('button')].filter(b=>b.getClientRects().length).map(b=>{const z=b.getBoundingClientRect();return [z.x,z.y,z.width,z.height]});return {f:{x:f.x,y:f.y,w:f.width,h:f.height},g:{x:g.x,y:g.y,w:g.width,h:g.height},buttons,doc:document.documentElement.scrollWidth,view:innerWidth,fh:footer.scrollHeight,fc:footer.clientHeight}});
 assert.ok(dock.doc<=dock.view+1,JSON.stringify(dock));
 assert.ok(dock.buttons.length>=4,JSON.stringify(dock));
 if(viewport.width>=760){
   assert.ok(dock.f.x>=dock.g.x+dock.g.w-1,JSON.stringify(dock));assert.ok(dock.buttons.every(x=>Math.abs(x[0]-dock.buttons[0][0])<2),JSON.stringify(dock));
   assert.ok(dock.fh<=dock.fc+2,JSON.stringify(dock));
 }else{
   assert.ok(dock.f.y>=dock.g.y+dock.g.h-1,JSON.stringify(dock));assert.ok(dock.buttons[1][0]>dock.buttons[0][0],JSON.stringify(dock));
 }
 const control=p.locator('main>footer>button:visible');await control.first().focus();
 await p.keyboard.press(viewport.width>=760?'ArrowDown':'ArrowRight');
 assert.equal(await control.nth(1).evaluate(e=>e===document.activeElement),true,edition+' dock keyboard navigation');
 if(viewport.width===1280)await p.screenshot({path:'/tmp/layout-dock-'+edition+'.png'});
 await p.reload();assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),'dock');
 assert.deepEqual(await p.evaluate(()=>({theme:document.body.dataset.theme,texture:document.body.dataset.texture37,wall:getComputedStyle(document.body).backgroundImage})),initial);
 await setLayout('tablet');await p.reload();assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),'tablet');
 assert.deepEqual(await inventory(),watch);assert.deepEqual(errs,[]);
 console.log('PASS',edition,viewport.width+'x'+viewport.height,'XMB, dashboard & workstation dock layouts, no viewport overflow, arrow navigation, persistence, palette/texture independence + exact stock grid reset');
 await p.close();
}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
