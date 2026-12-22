const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});try{
 for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')){
  const p=await b.newPage({viewport:{width:1280,height:720}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.addInitScript(()=>{
   const pad={id:'Standard fixture',mapping:'standard',index:0,connected:true,buttons:Array.from({length:17},()=>({pressed:false,value:0})),axes:[0,0,0,0]};
   window.trialPad=pad;Object.defineProperty(navigator,'getGamepads',{value:()=>[pad]});
  });
  await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href);await p.bringToFront();
  await p.keyboard.press('Control+Alt+e');
  const menu=p.getByRole('dialog',{name:'Couch quick menu'});await menu.waitFor();
  await menu.getByRole('button',{name:'Display calibration'}).click();
  const cal=p.getByRole('dialog',{name:'TV and controller calibration'});await cal.waitFor();
  for(const [label,value] of [['Safe area (% per edge)','3'],['Interface scale (%)','110'],['Stick dead zone (%)','80']]){
   await cal.getByLabel(label).evaluate((el,value)=>{el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}))},value);
  }
  await cal.getByRole('button',{name:'Save',exact:true}).click();
  assert.equal(await cal.isVisible(),false);
  assert.equal(await p.locator('body').getAttribute('data-couch-deadzone'),'0.8');
  const saved=await p.evaluate(()=>JSON.parse(localStorage.getItem('elysium.couch.calibration.v1')));
  assert.deepEqual(saved,{safe:3,scale:110,dead:80,quick:null});
  const rect=await p.locator('body>main').boundingBox();
  assert.ok(rect.height<=724&&rect.width<=1284,JSON.stringify(rect));
  await p.reload();await p.bringToFront();
  assert.equal(await p.locator('body').getAttribute('data-couch-deadzone'),'0.8');
  await p.evaluate(()=>window.dispatchEvent(new Event('gamepadconnected')));
  await p.evaluate(()=>Object.assign(window.trialPad.buttons[9],{pressed:true,value:1}));await menu.waitFor({timeout:2500});
  await p.evaluate(()=>Object.assign(window.trialPad.buttons[9],{pressed:false,value:0}));
  await menu.getByRole('button',{name:'Display calibration'}).click();
  await cal.getByRole('button',{name:'Reset'}).click();
  await cal.getByRole('button',{name:'Save',exact:true}).click();
  assert.equal(await p.locator('body').getAttribute('data-couch-calibrated'),null);
  await p.locator('#setup').click();if(edition==='private')await p.getByRole('button',{name:'System',exact:true}).click();
  await p.getByRole('button',{name:'TV & controller calibration'}).waitFor();
  await p.getByRole('button',{name:'Repair Center',exact:true}).waitFor();
  assert.deepEqual(errors,[]);
  console.log('PASS',edition,'TV safe area/scale/dead zone, long hold, persistence, settings and repair');await p.close();
 }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
