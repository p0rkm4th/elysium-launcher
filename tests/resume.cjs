const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
const src=path.resolve(__dirname,'../Elysium/Results');
const events=[
 {id:'a',kind:'watch',title:'A film',url:'https://www.netflix.com/watch/1234',source:'netflix',service:'Netflix',evidence:'played',at:100,progress:{position:120,duration:3600,at:900}},
 {id:'b',kind:'watch',title:'Clip episode',url:'https://www.youtube.com/watch?v=1a2b3c4d5e6',source:'youtube',service:'YouTube',evidence:'played',at:110,progress:{position:99,duration:720,at:800}},
 {id:'c',kind:'watch',title:'Recorded manually',url:'https://www.disneyplus.com/browse/entity-test',source:'manual',service:'Disney+',evidence:'played',at:700},
 {id:'d',kind:'watch',title:'Netflix',url:'https://www.netflix.com/',source:'app',service:'Netflix',evidence:'app',at:1000},
 {id:'e',kind:'play',title:'Flashpoint Infinity',url:'elysium-flashpoint://play',source:'launcher',service:'Local client',evidence:'opened',at:1200},
 {id:'f',kind:'play',title:'Dolphin',url:'elysium://dolphin',source:'launcher',service:'Local client',evidence:'opened',at:1100},
 {id:'g',kind:'watch',title:'An open-web episode',url:'https://example.com/episodes/4',source:'results',service:'example.com',evidence:'opened',at:1001}
];
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
 try{
  for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(','))for(const viewport of [{width:390,height:720},{width:1280,height:720},{width:3840,height:2160}]){
   const p=await browser.newPage({viewport,bypassCSP:true});await p.addInitScript(rows=>{
    window.chrome=window.chrome||{};window.resumeRows=rows;window.resumeEnabled=true;
    Object.defineProperty(window.chrome,'runtime',{value:{sendMessage:async m=>{if(m.type==='history:read')return {ok:true,enabled:window.resumeEnabled,events:window.resumeRows};if(m.type==='home:state')return {ok:true,enabled:false,hosts:[]};window.resumeMessages.push(m);return {ok:true}}},configurable:true});
    window.resumeMessages=[];
   },events);
   const app=path.join(process.argv[2],edition,'Elysium','Elysium.html');
   await p.goto(pathToFileURL(app).href);
   await p.addStyleTag({path:path.join(src,'history.css')});
   await p.addScriptTag({path:path.join(src,'history-view.js')});
   await p.addScriptTag({path:path.join(src,'launcher-history.js')});
   const shelf=p.locator('.ehQuick');p.setDefaultTimeout(8000);
   await shelf.getByRole('link',{name:/Flashpoint Infinity.*Reopen app/}).waitFor();
   assert.equal(await shelf.getAttribute('aria-label'),'Last session');
   assert.equal(await shelf.locator('.ehHomeResume[data-session-kind=play]').count(),1);
   assert.equal(await shelf.locator('.ehSessionGlyph').count(),1);
   assert.equal(await shelf.locator('strong').count(),0);
   assert.equal(await shelf.locator('a.ehResumeCard').count(),1);
   assert.equal(await shelf.locator('progress').count(),0);
   assert.equal(await shelf.getByRole('link',{name:/Flashpoint Infinity/}).getAttribute('href'),'elysium-flashpoint://play');
   await p.evaluate(()=>{window.resumeRows.find(e=>e.id==='b').progress.at=1500;window.dispatchEvent(new Event('focus'))});
   await shelf.getByRole('link',{name:/Clip episode/}).waitFor();
   assert.equal(await shelf.locator('.ehHomeResume[data-session-kind=watch]').count(),1);
   assert.equal(await shelf.locator('a.ehResumeCard').count(),1);
   assert.equal(await shelf.locator('progress').count(),1);
   assert.equal(await shelf.getByRole('link',{name:/Clip episode/}).getAttribute('href'),'https://www.youtube.com/watch?v=1a2b3c4d5e6&t=99');
   await shelf.locator('a').focus();
   await p.evaluate(()=>window.dispatchEvent(new Event('focus')));
   assert.equal(await shelf.locator('a:focus').count(),1);
   const badge=p.locator('#elyHistoryEntry');
   assert.equal(await badge.locator('svg').count(),1);
   assert.equal(await badge.evaluate(e=>getComputedStyle(e,'::before').content),'none');
   assert.equal(await badge.evaluate(e=>getComputedStyle(e,'::after').content),'none');
   await p.locator('#elyHistoryEntry').click();
   const openLink=p.locator('#elyHistoryDialog').getByRole('link',{name:/An open-web episode.*Reopen link.*playback not observed/});await openLink.waitFor();
   assert.equal(await openLink.getAttribute('href'),'https://example.com/episodes/4');
   assert.equal(await p.locator('#elyHistoryDialog').getByRole('link',{name:/A film/}).getAttribute('href'),'https://www.netflix.com/watch/1234');
   await p.locator('#elyHistoryDialog').getByRole('button',{name:'Done'}).click();
   await p.locator('#play').click();
   await shelf.getByRole('link',{name:/Clip episode/}).waitFor(); // same session across tabs
   await p.evaluate(()=>{window.resumeRows.find(e=>e.id==='e').at=1600;window.dispatchEvent(new Event('focus'))});
   await shelf.getByRole('link',{name:/Flashpoint Infinity/}).waitFor();assert.equal(await shelf.getAttribute('aria-label'),'Last session');
   assert.equal(await shelf.getByRole('link',{name:/Flashpoint Infinity.*Reopen app/}).getAttribute('href'),'elysium-flashpoint://play');
   assert.equal(await shelf.locator('progress').count(),0);
   await p.evaluate(()=>document.dispatchEvent(new Event('elysium:flashpoint-launch')));
   assert.ok(await p.evaluate(()=>window.resumeMessages.some(m=>m.type==='history:record'&&m.url==='elysium-flashpoint://play')));
   const cardRect=await shelf.locator('.ehHomeResume').boundingBox();assert.ok(cardRect.x>=0&&cardRect.x+cardRect.width<=viewport.width+2);
   const rect=await shelf.evaluate(e=>e.getBoundingClientRect());
   assert.ok(rect.left>=-2&&rect.right<=viewport.width+2,'resume shelf fits viewport');
   await p.locator('#elyHistoryEntry').click();
   await p.locator('#elyHistoryDialog').getByRole('button',{name:'Reopen apps'}).waitFor();
   await p.locator('#elyHistoryDialog').getByRole('link',{name:/Dolphin.*Reopen app/}).focus();
   await p.keyboard.press('Tab');
   assert.ok(await p.locator('#elyHistoryDialog :focus').count());
   await p.locator('#elyHistoryDialog').getByRole('button',{name:'Done'}).click();
   await p.evaluate(()=>{document.body.dataset.elyLastLocalGame=JSON.stringify({title:'Fixture local game',at:2000,cap:'a'.repeat(64)});document.dispatchEvent(new Event('elysium:local-game-updated'))});
   const native=shelf.getByRole('link',{name:/Fixture local game.*Reopen local game/});await native.waitFor();
   assert.equal(await native.getAttribute('href'),'elysium-helper-'+edition+'://game-resume/'+'a'.repeat(64));
   await p.evaluate(()=>{delete document.body.dataset.elyLastLocalGame;document.dispatchEvent(new Event('elysium:local-game-updated'))});
   await shelf.getByRole('link',{name:/Flashpoint Infinity/}).waitFor();
   await p.evaluate(()=>{window.resumeEnabled=false;window.dispatchEvent(new Event('focus'))});
   await shelf.waitFor({state:'hidden'});
   await p.close();console.log('PASS',edition,viewport.width,'resume cards, truthful Play actions, exact links and focus');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
