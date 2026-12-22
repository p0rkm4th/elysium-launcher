const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
 for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')){
  const p=await b.newPage({viewport:{width:1280,height:720}});
  await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href);
  const saved=await p.evaluate(()=>({theme:document.body.dataset.theme,wall:getComputedStyle(document.body).backgroundImage}));
  const dialog=p.locator(edition==='private'?'#adminSettings':'#settings');
  async function open(){await p.locator('#setup').click();if(edition==='private')await p.getByRole('button',{name:'Appearance',exact:true}).click()}
  await open();const quick=dialog.locator('[data-ely-quick-look]');await quick.locator('summary').click();
  const select=quick.getByRole('combobox',{name:'Quick look preset'});
  for(const [preset,layout,texture] of [['hoenn','xmb','game-emerald'],['cyber','dashboard','game-cyber-red'],['next','dock','desktop-windowmaker']]){
   await select.selectOption(preset);await quick.getByRole('button',{name:'Apply look'}).click();
   assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),layout);
   assert.equal(await p.locator('body').getAttribute('data-texture37'),texture);
   assert.equal(await p.locator('body').getAttribute('data-theme'),saved.theme);
   assert.equal(await p.evaluate(()=>getComputedStyle(document.body).backgroundImage),saved.wall);
  }
  await p.reload();assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),'dock');
  assert.equal(await p.locator('body').getAttribute('data-texture37'),'desktop-windowmaker');
  await open();const texture=dialog.locator('[data-elysurfaces]');await texture.locator('summary').click();
  await texture.getByRole('combobox',{name:'Texture collection'}).selectOption('core');await texture.getByRole('button',{name:'Dark Aero',exact:true}).click();
  assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),'dock');assert.equal(await p.locator('body').getAttribute('data-texture37'),'dark-aero');
  console.log('PASS',edition,'Quick looks preserve wallpaper and theme; layout and texture independently adjustable.');await p.close();
 }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
