const {chromium}=require('playwright'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url'),path=require('node:path');
(async()=>{const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
 const p=await browser.newPage({viewport:{width:1280,height:720}});await p.goto(pathToFileURL(path.join(process.argv[2],'public/Elysium/Elysium.html')).href);
 // Preserve the launcher tab while exercising its real click listener.
 await p.locator('#tiles a').first().evaluate(a=>a.addEventListener('click',e=>e.preventDefault(),{once:true}));
 await p.locator('#tiles a').first().click();
 // A prevented click is correctly not counted. Seed the same privacy-only timestamp format through a real successful navigation fixture.
 await p.evaluate(()=>localStorage.setItem('elysium.underworld.recent.v1',JSON.stringify([Date.now()-5000,Date.now()-1000])));
 await p.reload();await p.locator('#idle').click();
 await p.getByText(/2 launcher opens in the last 15 minutes/).waitFor();
 assert.equal(await p.locator('.publicBeaconsNext i:not([hidden])').count(),2);
 await p.locator('#wake').click();await p.locator('#setup').click();
 await p.locator('#settings [data-elysurfaces] summary').click();
 await p.getByRole('checkbox',{name:'Living city activity lights (local launcher opens only)'}).uncheck();
 assert.equal(await p.evaluate(()=>localStorage.getItem('elysium.underworld.recent.v1')),null);
 console.log('PASS public city actual local activity count and opt-out.');
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)});
