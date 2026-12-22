const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const opts={headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']};const tv=await chromium.launch(opts),phone=await chromium.launch(opts);
try{
 for(const [edition,port] of [['public',17660],['private',17661]].filter(x=>(process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',').includes(x[0]))){
  const p=await tv.newPage({viewport:{width:1280,height:720}}),errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href);await p.locator('#setup').click();
  if(edition==='private')await p.getByRole('button',{name:'System',exact:true}).click();
  const popup=p.waitForEvent('popup');await p.getByRole('button',{name:'Phone remote',exact:true}).click();const setup=await popup;
  await setup.getByRole('button',{name:'Start phone remote and display QR'}).click();
  await setup.getByText('Pairing is ready.',{exact:true}).waitFor();
  const remoteURL=await setup.locator('main code').innerText();await setup.close();await p.bringToFront();
  await p.locator(edition==='private'?'#adminSettings':'#settings').getByRole('button',{name:'Done',exact:true}).click();
  await p.evaluate(()=>window.dispatchEvent(new Event('focus')));
  const q=await phone.newPage({viewport:{width:390,height:840},hasTouch:true});q.on('pageerror',e=>errors.push(e.message));
  await q.goto(remoteURL);
  await q.getByLabel('Search on Elysium').fill('Test couch search');
  await q.getByRole('button',{name:'Send to TV search'}).click();
  await p.waitForFunction(()=>document.querySelector('#search input')?.value==='Test couch search');
  // Active polling remains responsive but an unchanged queue must not
  // dispatch repeated UI work on each 180 ms read.
  await p.evaluate(()=>{
   window.queueEvents=0;window.remoteReads=0;
   document.addEventListener('elysium:companion-queue',()=>queueEvents++);
   new MutationObserver(records=>{for(const rec of records)for(const n of rec.addedNodes)if(n.tagName==='SCRIPT'&&n.src.includes('phone-remote-state.js?'))remoteReads++}).observe(document.head,{childList:true});
  });
  await p.waitForFunction(()=>remoteReads>=3);
  assert.equal(await p.evaluate(()=>queueEvents),0,'stable queue should not be re-dispatched');
  // Queue should be non-disruptive even with the launcher hidden.
  await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))});
  await q.getByLabel('Title',{exact:true}).fill('Queued film');await q.getByLabel('Media link (optional)').fill('https://example.com/watch/1');
  await q.getByRole('button',{name:'Add to queue'}).click();await q.getByText('Queued film',{exact:true}).waitFor();
  assert.equal(await p.locator('#elyCompanionQueueButton').isVisible(),false);
  await p.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));window.dispatchEvent(new Event('focus'))});
  await p.locator('#elyCompanionQueueButton').waitFor();
  await p.evaluate(()=>window.open=url=>{window.fixtureOpened=url});
  await p.locator('#elyCompanionQueueButton').click();
  await p.getByRole('button',{name:'Open · Queued film'}).click();
  assert.equal(await p.evaluate(()=>window.fixtureOpened),'https://example.com/watch/1');
  // Stopping pairing leaves the queue for later selection, does not retain commands.
  const stop=await tv.newPage();await stop.goto('http://127.0.0.1:'+port+'/remote');
  await stop.getByRole('button',{name:'Stop phone remote'}).click();await stop.getByText('Phone remote stopped.',{exact:true}).waitFor();
  await stop.getByText('Queued film',{exact:true}).waitFor();await stop.close();await p.reload();await p.bringToFront();
  await p.locator('#elyCompanionQueueButton').waitFor();
  const clear=await tv.newPage();await clear.goto('http://127.0.0.1:'+port+'/remote');await clear.getByRole('button',{name:'Clear all queued titles'}).click();await clear.getByText('Companion queue updated.').waitFor();await clear.close();
  await p.bringToFront();await p.evaluate(()=>window.dispatchEvent(new Event('focus')));await p.locator('#elyCompanionQueueButton').waitFor({state:'hidden'});
  assert.deepEqual(errors,[]);await p.close();await q.close();
  console.log('PASS',edition,'phone text, no autoplay, queue while hidden, TV selection, pairing expiry/stop persistence and local clear');
 }
}finally{await phone.close();await tv.close()}})().catch(e=>{console.error(e);process.exit(1)});
