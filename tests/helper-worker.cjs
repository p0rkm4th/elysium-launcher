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
 }finally{if(c)await c.close();fs.rmSync(folder,{recursive:true,force:true,maxRetries:5,retryDelay:200})}
})().catch(e=>{console.error(e);process.exit(1)});
