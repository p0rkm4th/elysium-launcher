const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});try{
 for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')){
  const p=await b.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
  await p.addInitScript(({edition})=>{
   const pad={id:'Standard fixture',mapping:'standard',index:0,connected:true,buttons:Array.from({length:17},()=>({pressed:false,value:0})),axes:[0,0,0,0]};
   window.trialPad=pad;Object.defineProperty(navigator,'getGamepads',{value:()=>[pad]});
   if(edition==='public')localStorage.setItem('elysium.public.profile.v1',JSON.stringify({format:'elysium.tabs',version:1,tabs:[{id:'work',label:'Work',enabled:true,slots:{},shortcuts:Array.from({length:17},(_,i)=>({name:'Node '+i,url:'https://example.com/'+i,kind:'node',icon:''}))}],settings:{}}));
  },{edition});
  const errors=[];p.on('pageerror',e=>errors.push(e.message));await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href);await p.bringToFront();await p.locator('#admin').click();
  const grid=p.locator('#adminTiles');await p.waitForFunction(()=>document.querySelector('#adminTiles').dataset.elyPageCount==='2');
  assert.equal(await grid.locator('>:visible').count(),10);
  await p.evaluate(()=>window.dispatchEvent(new Event('gamepadconnected')));
  await grid.locator('>:visible').nth(4).focus();
  async function press(i){await p.evaluate(i=>Object.assign(window.trialPad.buttons[i],{pressed:true,value:1}),i);await p.waitForTimeout(160);await p.evaluate(i=>Object.assign(window.trialPad.buttons[i],{pressed:false,value:0}),i);await p.waitForTimeout(130)}
  await press(15);await p.waitForFunction(()=>document.querySelector('#adminTiles').dataset.elyPage==='2');
  assert.equal(await grid.locator('>:visible').count(),10);
  assert.equal(await grid.evaluate(g=>{const e=document.activeElement;return g.contains(e)&&e.style.gridRowStart==='1'&&e.style.gridColumnStart==='1'}),true);
  await press(14);await p.waitForFunction(()=>document.querySelector('#adminTiles').dataset.elyPage==='1');
  assert.equal(await grid.locator('>:visible').nth(4).evaluate(e=>e===document.activeElement),true);
  await p.evaluate(()=>document.dispatchEvent(new CustomEvent('elysium:set-layout',{detail:'xmb'})));
  await p.waitForFunction(()=>document.querySelector('#adminTiles').dataset.elyPageCount==='1');
  assert.equal(await grid.locator('>:visible').count(),17);
  assert.equal(await p.locator('#adminView .elyPagerNext').isVisible(),false);
  await p.evaluate(()=>document.dispatchEvent(new CustomEvent('elysium:set-layout',{detail:'tablet'})));
  await p.waitForFunction(()=>document.querySelector('#adminTiles').dataset.elyPageCount==='2');
  assert.equal(await grid.locator('>:visible').count(),10);
  assert.deepEqual(errors,[]);await p.close();console.log('PASS',edition,'D-pad page edge, same-row focus and uncapped alternative layout');
 }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
