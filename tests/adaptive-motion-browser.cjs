/* Verify integration against actual launcher draw calls. A synthetic slow canvas
 * in this fixture exercises downshifting; it is not a GPU/power benchmark. */
const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});
 try{
  for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')){
   const ctx=await b.newContext({viewport:{width:1280,height:720},reducedMotion:'no-preference'});
   try{
    const p=await ctx.newPage(),errors=[];p.on('pageerror',e=>errors.push(e.message));
    await p.addInitScript(()=>{
     window.motionFixture={frames:0,slow:false};
     const clear=CanvasRenderingContext2D.prototype.clearRect;
     CanvasRenderingContext2D.prototype.clearRect=function(...args){
      if(this.canvas.id==='city'||this.canvas.classList.contains('cityArt18')){
       motionFixture.frames++;
       if(motionFixture.slow){const until=performance.now()+15;while(performance.now()<until){}}
      }
      return clear.apply(this,args);
     };
    });
    const app=path.join(process.argv[2],edition,'Elysium','Elysium.html');
    const scene=edition==='private'?'private-city':'public-city';
    await p.goto(pathToFileURL(app).href);
    await p.waitForTimeout(500);
    assert.equal(await p.evaluate(()=>motionFixture.frames),0,'idle UI remains dormant');
    assert.equal(await p.evaluate(scene=>ElysiumGlance.motionBudget.inspect(scene),scene),null);
    const show=async()=>{
     if(edition==='private')await p.evaluate(()=>{prefs.mode=9;prefs.effects='adaptive';document.body.dataset.effects='adaptive';show()});
     else await p.locator('#idle').click()
    };
    await p.evaluate(()=>motionFixture.slow=true);
    await show();
    await p.waitForFunction(scene=>ElysiumGlance.motionBudget.inspect(scene)?.tier==='low',scene,{timeout:18000});
    if(edition==='private'){
     assert.equal(await p.evaluate(()=>document.body.dataset.effects),'low');
     assert.equal(await p.evaluate(()=>prefs.effects),'adaptive');
    }
    // The actual visible canvas cadence continues rather than becoming still.
    let n=await p.evaluate(()=>motionFixture.frames);await p.waitForTimeout(1200);
    assert.ok(await p.evaluate(()=>motionFixture.frames)>n);
    await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))});
    await p.waitForTimeout(200);
    n=await p.evaluate(()=>motionFixture.frames);await p.waitForTimeout(1100);
    assert.equal(await p.evaluate(()=>motionFixture.frames),n,'hidden preview issues zero new city draws');
    assert.equal(await p.evaluate(scene=>ElysiumGlance.motionBudget.inspect(scene),scene),null);
    if(edition==='private')assert.equal(await p.evaluate(()=>document.body.dataset.effects),'adaptive');
    // New page with an explicit full-motion choice is never automatically lowered.
    await p.reload();await p.evaluate(()=>motionFixture.slow=true);
    if(edition==='private'){
     await p.evaluate(()=>{prefs.mode=9;prefs.effects='balanced';document.body.dataset.effects='balanced';show()});
    }else{
     await p.locator('#setup').click();
     await p.getByLabel('Motion quality').selectOption('balanced');
     await p.locator('#settings [data-close]').click();
     await p.locator('#idle').click();
    }
    await p.waitForTimeout(2200);
    assert.equal(await p.evaluate(scene=>ElysiumGlance.motionBudget.inspect(scene),scene),null,'manual mode not sampled');
    if(edition==='private')assert.equal(await p.evaluate(()=>document.body.dataset.effects),'balanced');
    // Reduced motion stops recurring painting independent of existing preference.
    await p.emulateMedia({reducedMotion:'reduce'});await p.waitForTimeout(300);
    n=await p.evaluate(()=>motionFixture.frames);await p.waitForTimeout(1100);
    assert.equal(await p.evaluate(()=>motionFixture.frames),n,'reduced mode is static');
    assert.equal(await p.evaluate(scene=>ElysiumGlance.motionBudget.inspect(scene),scene),null);
    assert.deepEqual(errors,[]);
    console.log('PASS',edition,'visible actual draw measurement, sustained load downshift, hidden/off/manual/reduced motion');
   }finally{await ctx.close()}
  }
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
