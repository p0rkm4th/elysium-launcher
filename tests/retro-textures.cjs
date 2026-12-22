const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
 for(const [edition,viewport] of [['public',{width:3840,height:2160}],['public',{width:390,height:720}],['private',{width:1280,height:720}]].filter(x=>(process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',').includes(x[0]))){
  const dir=path.join(process.argv[2],edition,'Elysium'),p=await browser.newPage({viewport});
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.goto(pathToFileURL(path.join(dir,'Elysium.html')).href);
  const wall=await p.evaluate(()=>getComputedStyle(document.body).backgroundImage),theme=await p.locator('body').getAttribute('data-theme');
  const dialog=p.locator(edition==='private'?'#adminSettings':'#picker'),panel=dialog.locator('[data-elysurfaces]');
  async function open(){await p.locator(edition==='private'?'#setup':'#theme').click();await panel.locator('summary').click();await panel.getByRole('combobox',{name:'Texture collection'}).waitFor();await panel.locator('[data-surface37]').first().waitFor();}
  await open();const choose=panel.getByRole('combobox',{name:'Texture collection'});
  assert.equal(await panel.locator('[data-surface37]').count(),10);
  await choose.selectOption('handheld');assert.equal(await panel.locator('[data-surface37]').count(),20);
  const borderSet=new Set();
  for(let i=1;i<=20;i++){
   const b=panel.locator('[data-surface37="handheld-'+i+'"]');await b.click();
   const border=await dialog.evaluate(el=>getComputedStyle(el).borderImageSource);
   assert.match(border,/data:image\/svg\+xml/);borderSet.add(border);
   assert.equal(await b.getAttribute('aria-pressed'),'true');
   assert.equal(await p.locator('body').getAttribute('data-theme'),theme);
  }
  assert.equal(borderSet.size,20);
  await panel.locator('[data-surface37="handheld-5"]').click();
  if(viewport.width===1280)await p.screenshot({path:path.join(process.argv[2],'retro-handheld.png')});
  await p.reload();assert.equal(await p.locator('body').getAttribute('data-texture37'),'handheld-5');
  await open();assert.equal(await choose.inputValue(),'handheld');
  await choose.selectOption('player');assert.equal(await panel.locator('[data-surface37]').count(),12);
  const faces=new Set();for(const b of await panel.locator('[data-surface37]').all()){await b.click();faces.add(await dialog.evaluate(el=>getComputedStyle(el).backgroundImage));assert.equal(await p.locator('body').getAttribute('data-theme'),theme)}
  assert.equal(faces.size,12);
  await panel.locator('[data-surface37="player-radiance"]').click();
  if(viewport.width===1280)await p.screenshot({path:path.join(process.argv[2],'retro-player.png')});
  await p.reload();assert.equal(await p.locator('body').getAttribute('data-texture37'),'player-radiance');await open();assert.equal(await choose.inputValue(),'player');
  for(const [group,count] of [['desktop',18],['console',10],['game',12]]){
   await choose.selectOption(group);assert.equal(await panel.locator('[data-surface37]').count(),count);
   const appearances=new Set();
   for(const b of await panel.locator('[data-surface37]').all()){
    await b.click();
    appearances.add(await dialog.evaluate(el=>getComputedStyle(el).backgroundImage+'|'+getComputedStyle(el).borderImageSource));
    assert.equal(await p.locator('body').getAttribute('data-theme'),theme);
   }
   assert.equal(appearances.size,count);
  }
  await panel.locator('[data-surface37="game-cyber-red"]').click();
  if(viewport.width===1280)await p.screenshot({path:path.join(process.argv[2],'retro-game.png')});
  await p.reload();assert.equal(await p.locator('body').getAttribute('data-texture37'),'game-cyber-red');await open();assert.equal(await choose.inputValue(),'game');
  await choose.selectOption('core');await panel.getByRole('button',{name:'Dark Aero',exact:true}).focus();await p.keyboard.press('Enter');
  assert.equal(await p.locator('body').getAttribute('data-texture37'),'dark-aero');assert.equal(await p.evaluate(()=>getComputedStyle(document.body).backgroundImage),wall);
  assert.ok(await dialog.evaluate(el=>el.scrollWidth<=el.clientWidth+1));assert.deepEqual(errors,[]);
  console.log('PASS',edition,viewport.width,'82 textures, separate groups, distinct frames/skins, persistence, reset and no wallpaper changes.');await p.close();
 }
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)});
