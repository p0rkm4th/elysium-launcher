const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
const P=require('../Elysium/profiles.js');
assert.equal(P.BUILTIN.watch.length,11);
assert.deepEqual(P.BUILTIN.watch.filter(x=>x[0]==='channelsurfer').map(x=>x.slice(1,3)),[['Channel Surfer','https://channelsurfer.tv/']]);
assert.equal(P.BUILTIN.watch.some(x=>x[0]==='peacock'),true);
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
 try{
  for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(','))for(const custom of [false,true]){
   const p=await browser.newPage({viewport:{width:1280,height:720},bypassCSP:true});
   await p.route(/^https?:\/\//,r=>r.abort()); // no actual external service requests
   await p.addInitScript(({edition,custom,profile})=>{
    const oldUrl='https://www.peacocktv.com/watch/home',surfer='https://channelsurfer.tv/';
    const customShortcut={name:'Personal Peacock',url:oldUrl,icon:'P',hidden:false,kind:'link'};
    if(edition==='public'){
     if(custom)profile.tabs[0].shortcuts.push(customShortcut);
     localStorage.setItem('elysium.public.profile.v1',JSON.stringify(profile));
     localStorage.setItem('elysium.public.usage.v1',JSON.stringify({'Peacock':12,'Channel Surfer':9,'Netflix':6}));
    }else{
     localStorage.setItem('hauntTV',JSON.stringify({shortcuts:custom?[{...customShortcut,tab:'watch',id:'personal-peacock-test'}]:[]}));
     localStorage.setItem('elysiumUsage18',JSON.stringify({[JSON.stringify(['watch',oldUrl])]:12,[JSON.stringify(['watch',surfer])]:9,[JSON.stringify(['watch','https://www.netflix.com/browse'])]:6}));
    }
   },{edition,custom,profile:P.newProfile(false)});
   await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium','Elysium.html')).href);
   const grid=p.locator('#tiles'),fresh=grid.locator('a[href="https://channelsurfer.tv/"]');
   await fresh.waitFor();assert.equal(await fresh.count(),1);
   assert.equal(await fresh.getAttribute('aria-label'),'Channel Surfer');
   assert.equal(await fresh.locator('svg path').count(),1);
   assert.equal(await grid.locator('a[href="https://www.peacocktv.com/watch/home"]').count(),custom?2:1);
   if(custom)assert.equal(await grid.getByLabel('Personal Peacock',{exact:true}).count(),1);
   const childrenAt=()=>grid.evaluate(g=>Array.from(g.children).filter(a=>a.matches('a[href],.ytwrap')));
   assert.equal((await childrenAt()).length,11+Number(custom));
   const peacock=grid.getByLabel('Peacock',{exact:true});
   assert.equal(await peacock.isVisible(),false);
   await p.locator('.elyPagerNext:visible').getByRole('button',{name:'Next app page'}).click();
   await p.waitForFunction(()=>document.querySelector('#tiles').dataset.elyPage==='2');
   assert.equal(await peacock.isVisible(),true);
   assert.equal(await grid.locator('>:visible').count(),10);
   assert.equal(await peacock.evaluate(e=>getComputedStyle(e).gridColumnStart),'1');
   assert.equal(await peacock.evaluate(e=>getComputedStyle(e).gridRowStart),'1');
   assert.equal((await childrenAt()).length,11+Number(custom));
   await p.locator('.elyPagerNext:visible').getByRole('button',{name:'Previous app page'}).click();
   for(let i=0;i<3;i++){await p.locator('#play').click();await p.locator('#watch').click()}
   assert.equal(await fresh.count(),1);assert.equal((await childrenAt()).length,11+Number(custom));
   const saved=await p.evaluate(e=>JSON.parse(localStorage.getItem(e==='public'?'elysium.public.usage.v1':'elysiumUsage18')),edition);
   assert.equal(saved[edition==='public'?'Peacock':JSON.stringify(['watch','https://www.peacocktv.com/watch/home'])],12);
   assert.equal(saved[edition==='public'?'Channel Surfer':JSON.stringify(['watch','https://channelsurfer.tv/'])],9);
   await p.close();console.log('PASS',edition,custom?'custom Peacock preserved':'11 defaults','new Channel Surfer SVG, usage preserved, no rerender duplication');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
