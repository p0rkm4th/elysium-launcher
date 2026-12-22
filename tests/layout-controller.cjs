const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
 for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(','))for(const layout of ['xmb','dashboard','dock']){
  const p=await b.newPage({viewport:{width:1280,height:720}});
  await p.addInitScript(({layout})=>{
   localStorage.setItem('elysium.layout.v1',layout);localStorage.setItem('elysium.surface.v1','game-cyber-red');
   const pad={id:'Standard fixture',mapping:'standard',index:0,connected:true,buttons:Array.from({length:17},()=>({pressed:false,value:0})),axes:[0,0,0,0]};
   window.trialPad=pad;Object.defineProperty(navigator,'getGamepads',{value:()=>[pad]});
  },{layout});
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href);await p.bringToFront();
  await p.evaluate(()=>window.dispatchEvent(new Event('gamepadconnected')));await p.locator('#play').click();
  await p.waitForFunction(()=>document.querySelector('#games')?.dataset.rowLengths28);
  await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  const apps=p.locator('#games>a');await apps.first().focus();
  const index=layout==='xmb'?13:15;
  await p.evaluate(i=>Object.assign(window.trialPad.buttons[i],{pressed:true,value:1}),index);await p.waitForTimeout(170);
  await p.evaluate(i=>Object.assign(window.trialPad.buttons[i],{pressed:false,value:0}),index);
  await p.waitForFunction(()=>document.querySelectorAll('#games>a')[1]===document.activeElement,{},{timeout:4000});
  if(layout==='xmb'){
   await p.waitForTimeout(140);
   const press=async i=>{await p.evaluate(i=>Object.assign(window.trialPad.buttons[i],{pressed:true,value:1}),i);await p.waitForTimeout(180);await p.evaluate(i=>Object.assign(window.trialPad.buttons[i],{pressed:false,value:0}),i);await p.waitForTimeout(140)};
   await press(14);await p.waitForFunction(()=>document.getElementById('watch').getAttribute('aria-pressed')==='true');
   assert.ok(await p.evaluate(()=>document.querySelector('#tiles').contains(document.activeElement)));
   await press(15);await p.waitForFunction(()=>document.getElementById('play').getAttribute('aria-pressed')==='true');
   assert.equal(await apps.nth(1).evaluate(el=>el===document.activeElement),true,'XMB category switch retains app focus');
  }
  assert.equal(await p.locator('body').getAttribute('data-texture37'),'game-cyber-red');
  assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),layout);
  assert.deepEqual(errors,[]);
  console.log('PASS',edition,layout,'standard controller navigation with independent HUD texture');await p.close();
 }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
