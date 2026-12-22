const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
 const p=await b.newPage({viewport:{width:1280,height:720}}),errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.route('https://api.artic.edu/**',r=>r.abort());
 await p.goto(pathToFileURL(path.join(process.argv[2],'public/Elysium/Elysium.html')).href);
 async function select(id,caption){await p.locator('#setup').click();const d=p.locator('[data-idle-studio-panel]');if(!await d.evaluate(e=>e.open))await d.locator('summary').click();await d.getByLabel('Idle scene').selectOption(id);if(caption!==undefined)await d.getByLabel('Show artwork credit').setChecked(caption);await d.getByRole('button',{name:'Preview selected idle scene'}).click();await p.locator('#elyIdleStudio').waitFor()}
 assert.equal(await p.locator('#elyIdleStudio').count(),0);
 await select('pokemon');const scene=p.locator('#elyIdleStudio canvas');await scene.waitFor();assert.equal(await scene.evaluate(c=>c.width),480);
 const first=await scene.evaluate(c=>c.toDataURL());await p.waitForTimeout(700);assert.notEqual(await scene.evaluate(c=>c.toDataURL()),first);
 await p.keyboard.press('Escape');await p.locator('#elyIdleStudio').waitFor({state:'detached'});
 // Real local GIF asset, supplied by the fixture, not a network mock.
 const cache=path.join(process.argv[2],'public/Elysium/idle-loops');fs.mkdirSync(cache,{recursive:true});
 fs.writeFileSync(path.join(cache,'index.js'),'window.ElysiumIdleLoopIndex={"zelda-master":"gif"};');
 fs.writeFileSync(path.join(cache,'zelda-master.gif'),Buffer.from('R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7','base64'));
 await select('source-zelda-master');
 await p.locator('#elyIdleStudio img.sourcedLoop').waitFor({state:'visible'});
 assert.match(await p.locator('#elyIdleStudio img.sourcedLoop').getAttribute('src'),/idle-loops\/zelda-master.gif$/);
 assert.match(await p.locator('#elyIdleStudio .sceneLabel').innerText(),/Sweezy Wallpapers/);
 await p.emulateMedia({reducedMotion:'reduce'});await p.locator('#elyIdleStudio canvas.sourcedLoop').waitFor({state:'visible'});
 assert.equal(await p.locator('#elyIdleStudio img.sourcedLoop').count(),0);
 await p.keyboard.press('Escape');await p.locator('#elyIdleStudio').waitFor({state:'detached'});
 await p.emulateMedia({reducedMotion:'no-preference'});
 await select('source-totoro-stars');await p.locator('#elyIdleStudio canvas.sceneIdle').waitFor();
 assert.match(await p.locator('#elyIdleStudio .sceneLabel').innerText(),/not installed/);
 await p.keyboard.press('Escape');
 await select('lunar');await p.locator('.scienceReadout p').filter({hasText:'Illumination estimate'}).waitFor();await p.keyboard.press('Escape');
 await p.locator('#setup').click();const artPanel=p.locator('[data-idle-studio-panel]');if(!await artPanel.evaluate(e=>e.open))await artPanel.locator('summary').click();
 const starting=artPanel.getByLabel('Starting artwork');
 assert.equal(await starting.locator('option').count(),40);
 assert.match(await starting.locator('option').last().innerText(),/Water Lily Pond.*Claude Monet/);
 await starting.selectOption('39');
 await artPanel.getByLabel('Art rotation').selectOption('10');
 await artPanel.getByLabel('Idle scene').selectOption('gallery');await artPanel.getByLabel('Show artwork credit').setChecked(true);
 await artPanel.getByRole('button',{name:'Preview selected idle scene'}).click();await p.locator('#elyIdleStudio').waitFor();await p.locator('.artFrame img').waitFor();assert.ok(await p.locator('.artFrame img').evaluate(img=>img.src.startsWith('data:image/svg+xml,')));
 // Exercise intrinsic sizing of landscape and portrait artwork in the actual
 // gallery preview, including short windows, 4K, and the caption's own row.
 for(const [width,height] of [[1280,720],[3840,2160],[768,1024],[1440,500]]){
  await p.setViewportSize({width,height});
  for(const [w,h] of [[3840,2160],[1000,2160]]){
   const result=await p.evaluate(async({w,h})=>{
    const im=document.querySelector('.artFrame img'),frame=im.parentElement,credit=document.querySelector('.artCredit'),wall=frame.parentElement;
    const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;canvas.getContext('2d').fillRect(0,0,w,h);im.src=canvas.toDataURL();await im.decode();
    credit.textContent='Fixture painting · A long descriptive artwork credit with artist, title and museum provenance.';
    const box=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,w:r.width,h:r.height}};
    return {im:box(im),frame:box(frame),credit:box(credit),wall:box(wall),fit:getComputedStyle(im).objectFit};
   },{w,h});
   const inside=(a,b)=>a.x>=b.x-1&&a.y>=b.y-1&&a.right<=b.right+1&&a.bottom<=b.bottom+1&&a.w>0&&a.h>0;
   assert.ok(inside(result.frame,result.wall)&&inside(result.im,result.frame)&&inside(result.credit,result.wall),JSON.stringify({width,height,w,h,result}));
   assert.ok(result.wall.bottom<=height+1&&result.wall.right<=width+1&&result.frame.bottom<=result.credit.y+1);
   assert.equal(result.fit,'contain');
  }
 }
 await p.setViewportSize({width:1280,height:720});await p.keyboard.press('Escape');
 await select('gallery',false);await p.locator('.artFrame img').waitFor();assert.ok(await p.locator('.artCredit').isHidden());assert.ok(await p.locator('.artFrame').evaluate(f=>f.getBoundingClientRect().bottom<=innerHeight));await p.keyboard.press('Escape');
 await p.reload();await p.locator('#idle').click();await p.locator('.artFrame img').waitFor();
 await p.keyboard.press('Escape');await p.unroute('https://api.artic.edu/**');
 let requestedArtwork;await p.route('https://api.artic.edu/**',r=>{requestedArtwork=new URL(r.request().url()).pathname;return r.fulfill({json:{data:{is_public_domain:true,image_id:'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',title:'Fixture painting',artist_display:'Fixture artist'}},headers:{'access-control-allow-origin':'*'}})});
 await p.route('https://www.artic.edu/**',r=>r.fulfill({status:200,contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+Wz3sAAAAASUVORK5CYII=','base64')}));
 await p.locator('#idle').click();await p.waitForFunction(()=>document.querySelector('.artFrame img')?.src.startsWith('https://www.artic.edu/'));assert.equal(requestedArtwork,'/api/v1/artworks/87088');

 await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))});await p.locator('#elyIdleStudio').waitFor({state:'detached'});
 assert.deepEqual(errors,[]);console.log('PASS Idle Studio category, live pixel movement, science, offline art, persistence and visibility stop');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
