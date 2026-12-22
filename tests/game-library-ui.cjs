const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
 try{
  for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(','))for(const viewport of [{width:390,height:720},{width:1280,height:720},{width:3840,height:2160}]){
   const p=await browser.newPage({viewport,bypassCSP:true});await p.addInitScript(()=>{window.open=(url)=>{window.gameLibraryTarget=url}});
   await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium','Elysium.html')).href);
   if(process.env.ELYSIUM_LIBRARY_UI_SOURCE)await p.addScriptTag({path:process.env.ELYSIUM_LIBRARY_UI_SOURCE});
   const btn=p.locator('#elyGameLibrary');await btn.waitFor({state:'attached'});
   assert.equal(await btn.isVisible(),false);
   await p.locator('#play').click();await btn.waitFor({state:'visible'});
   const bounds=await btn.boundingBox();assert.ok(bounds.x>=0&&bounds.x+bounds.width<=viewport.width+1);
   await btn.focus();await p.keyboard.press('Enter');
   assert.equal(await p.evaluate(()=>window.gameLibraryTarget),'http://127.0.0.1:'+(edition==='private'?17661:17660)+'/library');
   await p.locator('#watch').click();await btn.waitFor({state:'hidden'});
   await p.close();console.log('PASS',edition,viewport.width,'Play-only library icon, keyboard activation and edition-specific local route');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
