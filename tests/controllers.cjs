const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});
try{
 for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')) for(const mapping of ['standard','']){
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  const errs=[];page.on('pageerror',e=>errs.push(e.message));
  await page.addInitScript(mapping=>{
   const p={id:'Trial pad',index:0,mapping,connected:true,buttons:Array.from({length:17},()=>({pressed:false,value:0})),axes:[0,0,0,0]};
   window.trialPad=p;Object.defineProperty(navigator,'getGamepads',{value:()=>[p]});
  },mapping);
  await page.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href);
  await page.bringToFront();
  const toggle=async(i,v)=>{await page.evaluate(([i,v])=>Object.assign(window.trialPad.buttons[i],{pressed:v,value:v?1:0}),[i,v]);await page.waitForTimeout(170)};
  const tap=async i=>{await toggle(i,true);await toggle(i,false)};
  await page.evaluate(()=>window.dispatchEvent(new Event('gamepadconnected')));
  if(mapping===''){
   await page.locator('#setup').click();if(edition==='private')await page.getByRole('button',{name:'System',exact:true}).click();
   await page.getByRole('button',{name:'Controller setup',exact:true}).click();
   await page.getByRole('button',{name:'Map controller',exact:true}).click();
   for(let i=0;i<6;i++){
    await page.getByText('Press the control for '+['Up','Down','Left','Right','Select','Back'][i]+'.',{exact:true}).waitFor();
    await tap(i);
   }
   await page.getByText('Custom controller ready.',{exact:true}).waitFor();
   await page.locator('#elyControllerNext').getByRole('button',{name:'Done',exact:true}).click();
   const d=page.locator(edition==='private'?'#adminSettings':'#settings');await d.getByRole('button',{name:'Done',exact:true}).click();
  }
  await page.locator('#play').click();
  await page.waitForFunction(()=>document.querySelector('#games')?.dataset.rowLengths28);
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  const links=page.locator('#games>a');await links.first().focus();
  await tap(mapping==='standard'?15:3);
  await page.waitForFunction(()=>document.querySelectorAll('#games>a')[1]===document.activeElement,{},{timeout:3000});
  assert.ok(await links.nth(1).evaluate(e=>e===document.activeElement),edition+' '+mapping+' right navigation');
  if(mapping==='standard'){
   await page.evaluate(()=>window.trialPad.axes[0]=-.95);await page.waitForTimeout(180);await page.evaluate(()=>window.trialPad.axes[0]=0);await page.waitForTimeout(120);
   assert.ok(await links.first().evaluate(e=>e===document.activeElement),edition+' stick navigation');
  }
  const keyboardButton=page.getByRole('button',{name:'On-screen keyboard',exact:true});
  await keyboardButton.focus();await tap(mapping==='standard'?0:4);
  const keyboard=page.locator('#elyKeyboardNext');await keyboard.waitFor();
  await tap(mapping==='standard'?15:3);
  await tap(mapping==='standard'?0:4);
  assert.equal(await keyboard.locator('output').innerText(),'2',edition+' controller couch keyboard');
  await tap(mapping==='standard'?1:5);assert.equal(await keyboard.isVisible(),false,edition+' controller Back from keyboard');
  await page.locator('#setup').click();await tap(mapping==='standard'?1:5);
  assert.ok(!(await page.locator(edition==='private'?'#adminSettings':'#settings').isVisible()),edition+' Back closes modal');
  assert.deepEqual(errs,[]);
  console.log(edition,mapping||'custom','navigation and Back passed');await page.close();
 }
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)});
