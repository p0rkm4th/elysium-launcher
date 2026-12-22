const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
const src=path.resolve(__dirname,'../Elysium/Results');
const make=(id,title,url,source,evidence,at,progress,kind='watch',service='Netflix')=>({id,title,url,source,evidence,at,progress,kind,service});
const events=[
 make('a','Unfinished A','https://www.netflix.com/watch/123','netflix','played',100,{position:10,duration:900,at:200}),
 make('b','Unfinished B','https://www.youtube.com/watch?v=1a2b3c4d5e6','youtube','played',110,{position:120,duration:600,at:210},'watch','YouTube'),
 make('c-old','Completed C','https://www.netflix.com/watch/456','netflix','played',90,{position:10,duration:400,at:100}),
 make('c','Completed C','https://www.netflix.com/watch/456','netflix','played',120,{position:399,duration:400,at:250}),
 make('d','Opened D','https://example.com/episodes/4','results','opened',130,undefined,'watch','example.com'),
 make('e','Manual E','https://www.disneyplus.com/browse/entity-abc','manual','played',140,undefined,'watch','Disney+'),
 make('f','Netflix','https://www.netflix.com/browse','app','app',150),
 make('g','Netflix video 789','https://www.netflix.com/watch/789','netflix','played',160,{position:100,duration:600,at:160}),
 make('h','Steam','elysium://steam','launcher','opened',170,undefined,'play','Local client'),
 make('i','Bogus URL','javascript:alert(1)','launcher','opened',180),
 make('j','Home page','https://example.com/','results','opened',190,undefined,'watch','example.com')
];
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
 try{
  for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(','))for(const viewport of [{width:390,height:720},{width:1280,height:720},{width:3840,height:2160}]){
   const p=await browser.newPage({viewport,bypassCSP:true});
   await p.route(/^https?:\/\//,r=>r.abort());
   await p.addInitScript(rows=>{
    window.chrome=window.chrome||{};window.rouletteMessages=[];window.rouletteEvents=rows;
    Object.defineProperty(window.chrome,'runtime',{value:{sendMessage:async m=>{
     if(m.type==='history:read')return{ok:true,enabled:true,events:window.rouletteEvents};
     if(m.type==='home:state')return{ok:true,enabled:false,hosts:[]};
     window.rouletteMessages.push(m);return{ok:true,enabled:true,events:window.rouletteEvents}
    }},configurable:true});
    Math.random=()=>0;
   },events);
   await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium','Elysium.html')).href);
   await p.addStyleTag({path:path.join(src,'history.css')});
   await p.addScriptTag({path:path.join(src,'history-view.js')});
   await p.addScriptTag({path:path.join(src,'launcher-history.js')});
   const modal=p.locator('#elyHistoryDialog');
   await p.locator('#elyHistoryEntry').click();await modal.getByRole('button',{name:'Roulette'}).click();
   const panel=modal.locator('.ehRoulette');await panel.getByText('2 eligible titles').waitFor();
   assert.equal(await panel.locator('.ehRouletteLaunch').count(),0); // no automatic draw
   const pools=await p.evaluate(()=>['unfinished','mix'].map(mode=>HistoryView.roulettePool(window.rouletteEvents,mode).map(e=>e.id)));
   assert.deepEqual(pools[0].sort(),['a','b']);assert.deepEqual(pools[1].sort(),['a','b','c','d','e']);
   await panel.getByRole('button',{name:'Draw a title'}).focus();await p.keyboard.press('Enter');
   await panel.getByText('Unfinished B',{exact:true}).waitFor();
   assert.equal(await panel.locator('.ehRouletteLaunch').getAttribute('href'),'https://www.youtube.com/watch?v=1a2b3c4d5e6&t=120');
   assert.equal(await panel.locator('progress').count(),1);
   await panel.getByRole('button',{name:'Draw again'}).click();await panel.getByText('Unfinished A',{exact:true}).waitFor();
   assert.equal(await panel.locator('.ehRouletteLaunch').getAttribute('href'),'https://www.netflix.com/watch/123');
   assert.equal(await p.evaluate(()=>window.rouletteMessages.length),0);
   await panel.getByRole('button',{name:'Mix',exact:true}).click();await panel.getByText('5 eligible titles').waitFor();
   assert.equal(await panel.locator('.ehRouletteLaunch').count(),0);
   await p.evaluate(()=>Math.random=()=>.9999);await panel.getByRole('button',{name:'Draw a title'}).click();
   await panel.getByText('Opened D',{exact:true}).waitFor();
   assert.match(await panel.locator('.ehRouletteMeta').textContent(),/playback not observed/);
   assert.equal(await panel.locator('.ehRouletteLaunch').getAttribute('href'),'https://example.com/episodes/4');
   const bounds=await panel.locator('.ehRouletteResult').boundingBox();assert.ok(bounds.x>=0&&bounds.x+bounds.width<=viewport.width+1);
   // Explicit launch only logs the selected exact link, no native or external access.
   await panel.locator('.ehRouletteLaunch').evaluate(a=>{a.addEventListener('click',e=>e.preventDefault(),{once:true});a.click()});
   assert.deepEqual(await p.evaluate(()=>window.rouletteMessages.map(m=>[m.type,m.url])),[['history:record','https://example.com/episodes/4']]);
   for(const texture of ['industrial','dark-aero']){
    await p.evaluate(t=>document.body.dataset.texture37=t,texture);assert.ok(await panel.locator('.ehRouletteLaunch').isVisible());
   }
   await p.evaluate(()=>{document.getElementById('elyCompanionQueueButton').dataset.elyQueue=JSON.stringify([{id:'local-link',title:'Queued title',url:'https://example.com/queued'},{id:'search-only',title:'Queue search',url:''}]);Math.random=()=>0});
   await panel.getByRole('button',{name:'Queued',exact:true}).click();await panel.getByText('2 eligible titles').waitFor();
   await panel.getByRole('button',{name:'Draw a title'}).click();await panel.getByText('Queued title',{exact:true}).waitFor();assert.match(await panel.locator('.ehRouletteMeta').textContent(),/playback not observed/);
   assert.equal(await panel.locator('.ehRouletteLaunch').getAttribute('href'),'https://example.com/queued');
   await panel.getByRole('button',{name:'Draw again'}).click();await panel.getByRole('button',{name:/Search selected title/}).waitFor();
   await p.evaluate(()=>document.getElementById('elyCompanionQueueButton').dataset.elyQueue='[]');
   await panel.getByRole('button',{name:'Mix',exact:true}).click();
   await p.evaluate(()=>{window.rouletteEvents=[];window.dispatchEvent(new Event('focus'))});
   await panel.getByText('No named local titles.',{exact:false}).waitFor();
   assert.equal(await panel.locator('.ehRouletteLaunch').count(),0);
   assert.ok(await panel.getByRole('button',{name:'Draw a title'}).isDisabled());
   await modal.getByRole('button',{name:'Done'}).click();await p.locator('#play').click();await p.locator('#elyHistoryEntry').click();
   assert.equal(await modal.getByRole('button',{name:'Roulette'}).count(),0);
   await p.close();console.log('PASS',edition,viewport.width,'roulette pools, explicit draw/redraw, evidence labels, opt-in launch, empty state and Play exclusion');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
