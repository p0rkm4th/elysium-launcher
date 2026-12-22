/* Real MV3 worker wakeup with a clean, isolated Chromium profile. */
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
(async()=>{
 const folder=fs.mkdtempSync(path.join(os.tmpdir(),'ely-extension-')),extension=path.resolve(__dirname,'../Elysium/Results');
 let c;
 try{
  c=await chromium.launchPersistentContext(folder,{channel:'chromium',headless:true,args:['--disable-extensions-except='+extension,'--load-extension='+extension]});
  let worker=c.serviceWorkers()[0]||await c.waitForEvent('serviceworker',{timeout:15000});
  const id=new URL(worker.url()).hostname;
  const p=await c.newPage();await p.goto('chrome-extension://'+id+'/history.html');
  const before=await p.evaluate(()=>HistoryView.request('history:read'));assert.equal(before.ok,true);
  await p.evaluate(()=>HistoryView.request('history:settings',{enabled:true}));
  const session=await c.newCDPSession(p);await session.send('ServiceWorker.enable');
  await session.send('ServiceWorker.stopAllWorkers');
  await p.waitForTimeout(800);
  const after=await p.evaluate(()=>HistoryView.request('history:read'));
  assert.equal(after.ok,true);assert.equal(after.enabled,true);
  console.log('PASS actual MV3 worker termination/reconnection retains history settings');
  await p.evaluate(()=>chrome.runtime.sendMessage({type:'home:settings',enabled:true}));
  await c.route('https://www.youtube.com/**',r=>r.fulfill({status:200,contentType:'text/html',body:'<!doctype html><html><body><h1>Streaming fixture</h1></body></html>'}));
  const normal=await c.newPage();await normal.goto('https://www.youtube.com/');
  assert.equal(await normal.locator('#elysium-stream-home-v1').count(),0,'ordinary streaming tab has no overlay');
  const launched=await c.newPage();await launched.goto('https://www.youtube.com/?fixture=elysium');await launched.bringToFront();
  worker=c.serviceWorkers()[0]||await c.waitForEvent('serviceworker',{timeout:15000});
  await worker.evaluate(async()=>{const t=(await chrome.tabs.query({url:'https://www.youtube.com/*'})).find(x=>x.url.includes('fixture=elysium'));await chrome.storage.session.set({['elysiumHomeTab:'+t.id]:{launcherId:999999,launcherURL:'file:///fixture/Elysium/Elysium.html'}});await maybeInjectHome(t.id,t.url)});
  const home=launched.locator('#elysium-stream-home-v1');await home.waitFor({state:'visible'});
  await launched.evaluate(()=>history.pushState({},'', '/watch?v=abcdefghijk'));await home.waitFor({state:'hidden'});
  await launched.evaluate(()=>history.pushState({},'', '/'));await home.waitFor({state:'visible'});
  await p.evaluate(()=>chrome.runtime.sendMessage({type:'home:settings',enabled:false}));await home.waitFor({state:'detached'});
  assert.equal(await normal.locator('#elysium-stream-home-v1').count(),0);
  console.log('PASS actual extension Home overlay only on registered tab, SPA player hide, browse restore and disable');
 }finally{if(c)await c.close();fs.rmSync(folder,{recursive:true,force:true,maxRetries:5,retryDelay:200})}
})().catch(e=>{console.error(e);process.exit(1)});
