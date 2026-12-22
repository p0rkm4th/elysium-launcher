const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
 const p=await b.newPage({viewport:{width:1280,height:720}}),errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.route('https://api.artic.edu/**',r=>r.abort());
 await p.goto(pathToFileURL(path.join(process.argv[2],'public/Elysium/Elysium.html')).href);
 async function select(id){await p.locator('#setup').click();const d=p.locator('[data-idle-studio-panel]');if(!await d.evaluate(e=>e.open))await d.locator('summary').click();await d.getByLabel('Idle scene').selectOption(id);await d.getByRole('button',{name:'Preview selected idle scene'}).click();await p.locator('#elyIdleStudio').waitFor()}
 assert.equal(await p.locator('#elyIdleStudio').count(),0);
 await select('pokemon');const scene=p.locator('#elyIdleStudio canvas');await scene.waitFor();assert.equal(await scene.evaluate(c=>c.width),480);
 const first=await scene.evaluate(c=>c.toDataURL());await p.waitForTimeout(700);assert.notEqual(await scene.evaluate(c=>c.toDataURL()),first);
 await p.keyboard.press('Escape');await p.locator('#elyIdleStudio').waitFor({state:'detached'});
 await select('lunar');await p.locator('.scienceReadout p').filter({hasText:'Illumination estimate'}).waitFor();await p.keyboard.press('Escape');
 await select('gallery');await p.locator('.artFrame img').waitFor();assert.ok(await p.locator('.artFrame img').evaluate(img=>img.src.startsWith('data:image/svg+xml,')));await p.keyboard.press('Escape');
 await p.reload();await p.locator('#idle').click();await p.locator('.artFrame img').waitFor();
 await p.keyboard.press('Escape');await p.unroute('https://api.artic.edu/**');
 await p.route('https://api.artic.edu/**',r=>r.fulfill({json:{data:{is_public_domain:true,image_id:'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',title:'Fixture painting',artist_display:'Fixture artist'}},headers:{'access-control-allow-origin':'*'}}));
 await p.route('https://www.artic.edu/**',r=>r.fulfill({status:200,contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+Wz3sAAAAASUVORK5CYII=','base64')}));
 await p.locator('#idle').click();await p.waitForFunction(()=>document.querySelector('.artFrame img')?.src.startsWith('https://www.artic.edu/'));

 await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))});await p.locator('#elyIdleStudio').waitFor({state:'detached'});
 assert.deepEqual(errors,[]);console.log('PASS Idle Studio category, live pixel movement, science, offline art, persistence and visibility stop');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
