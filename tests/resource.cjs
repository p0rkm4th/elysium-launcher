/* Compare public builds in 4K Chromium; no gamepad, network or user profile. */
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');
const assert=require('node:assert/strict');
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const measure=async cdp=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
async function check(browser,root,post){
 const ctx=await browser.newContext({viewport:{width:3840,height:2160}});
 try{
 const page=await ctx.newPage(),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>{
  const m=window.fixture={frames:0,px:0,scheduled:0,nowHidden:false};
  const native=window.setTimeout;window.setTimeout=function(...a){m.scheduled++;return native.apply(this,a)};
  const clear=CanvasRenderingContext2D.prototype.clearRect;
  CanvasRenderingContext2D.prototype.clearRect=function(...a){
    if(this.canvas.id==='city'){m.frames++;m.px+=this.canvas.width*this.canvas.height}
    return clear.apply(this,a);
  };
 });
 const cdp=await ctx.newCDPSession(page);await cdp.send('Performance.enable');
 await page.goto(pathToFileURL(resolve(root,'Elysium/Elysium.html')).href);
 await page.locator('#tiles a').first().waitFor();
 const trial=async ms=>{
   const t0=await measure(cdp), f0=await page.evaluate(()=>({...fixture}));
   await delay(ms);
   const t1=await measure(cdp), f1=await page.evaluate(()=>({...fixture}));
   return {taskMs:Math.round((t1.TaskDuration-t0.TaskDuration)*1000*10)/10,
     jsMiB:+(t1.JSHeapUsedSize/1048576).toFixed(2),frames:f1.frames-f0.frames,pixels:f1.px-f0.px};
 };
 const idle=await trial(2500);
 const pointerTimers=await page.evaluate(()=>{const n=fixture.scheduled;for(let i=0;i<250;i++)document.dispatchEvent(new Event('pointermove'));return fixture.scheduled-n});
 if(post){
   const fav=await page.locator('#elysium-favicon').getAttribute('href');
   await page.locator('#theme').click();await page.locator('#palettes button').nth(2).click();
   assert.notEqual(await page.locator('#elysium-favicon').getAttribute('href'),fav);
   await page.locator('#theme').click();await page.locator('#palettes button').first().click();
 }
 await page.locator('#idle').click();
 await delay(1300);
 const motion=await trial(4600);
 await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))});
 const hidden=await trial(1600);
 assert.equal(idle.frames,0);assert.equal(hidden.frames,0);assert.ok(motion.frames>=20);
 assert.deepEqual(errors,[]);
 return {idle,pointerTimers,motion,hidden};
 }finally{await ctx.close()}
}
(async()=>{
 const b=await chromium.launch({headless:true, executablePath:process.env.ELYSIUM_TEST_BROWSER});
 try{
  const base=[],newer=[];
  for(let i=0;i<3;i++){
   if(i%2){newer.push(await check(b,process.argv[3],true));base.push(await check(b,process.argv[2],false))}
   else{base.push(await check(b,process.argv[2],false));newer.push(await check(b,process.argv[3],true))}
  }
  console.log(JSON.stringify({base,newer},null,2));
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
