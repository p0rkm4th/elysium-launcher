const {chromium}=require('playwright'),{pathToFileURL}=require('url'),path=require('path'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});try{
 for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')){
  const p=await b.newPage({viewport:{width:1280,height:720}}),errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.addInitScript(()=>{localStorage.setItem('elysium.couch.calibration.v1',JSON.stringify({safe:0,scale:100,dead:65,quick:null}));
   window.sceneLaunches=[];window.open=(...args)=>{window.sceneLaunches.push(args[0]);return null};
   document.addEventListener('click',e=>{const a=e.target.closest('a[href]');if(a){e.preventDefault();window.sceneLaunches.push(a.href)}},true);
  });
  const url=pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href;await p.goto(url);
  const scene=p.locator('#elyActivityScenes');
  async function open(){
   await p.locator('#setup').click();if(edition==='private')await p.getByRole('button',{name:'System',exact:true}).click();
   await p.locator((edition==='private'?'#adminSettings':'#settings')+' [data-ely-scenes]').click();await scene.waitFor();
  }
  await open();assert.equal(await scene.getByText('Lighting · Not connected.',{exact:false}).count(),1);
  assert.equal(await scene.locator('[data-scene-run=movie]').isDisabled(),true);
  await scene.getByRole('checkbox',{name:'Enable Movie Night'}).check();
  await scene.getByRole('button',{name:'Preview category / load apps'}).click();
  const app=scene.getByRole('combobox',{name:'App to open'});
  const first=await app.locator('option').nth(1).getAttribute('value');assert.ok(first);
  await app.selectOption(first);
  const theme=scene.getByRole('combobox',{name:'Color theme'});
  const wanted=await theme.locator('option').nth(2).getAttribute('value');
  await theme.selectOption(wanted);
  await scene.getByRole('combobox',{name:'Launcher layout'}).selectOption('xmb');
  await scene.getByRole('combobox',{name:'Surface texture'}).selectOption('minimal');
  await scene.getByRole('button',{name:'Save scene'}).click();
  assert.equal(await scene.locator('[data-scene-run=movie]').isDisabled(),false);
  assert.equal(await p.locator('#elyCouchQuick [data-ely-scene-shortcut=movie]').count(),1);assert.equal(await p.locator('#elyCouchQuick [data-ely-scene-shortcut=game]').count(),0);
  assert.equal(await p.evaluate(()=>sceneLaunches.length),0,'configuration must not open app');
  await p.evaluate(()=>{window.ElysiumLightingScenes={movie:'b'.repeat(64)}});
  await scene.locator('[data-scene-run=movie]').click();assert.equal(await scene.isVisible(),false);
  assert.equal(await p.locator('#watch').getAttribute('aria-pressed'),'true');
  assert.equal(await p.locator('body').getAttribute('data-theme'),wanted);
  assert.equal(await p.locator('body').getAttribute('data-elysium-layout'),'xmb');
  assert.equal(await p.locator('body').getAttribute('data-texture37'),'minimal');
  assert.ok(await p.evaluate(()=>sceneLaunches.length)>=1,'existing app launch action was intercepted');
  assert.ok(await p.evaluate(edition=>sceneLaunches.includes('elysium-helper-'+edition+'://scene/movie/'+'b'.repeat(64)),edition),'scoped lighting link requested only by manual scene run');
  const record=await p.evaluate(()=>JSON.parse(localStorage.getItem('elysium.activity.scenes.v1')));
  assert.equal(record.movie.app,first);assert.ok(!JSON.stringify(record).includes('https://'),'no URLs persisted');
  await open();await scene.locator('[data-scene-choice=game]').click();await scene.getByRole('checkbox',{name:'Enable Game Night'}).check();
  await scene.getByRole('button',{name:'Use current appearance'}).click();assert.equal(await scene.getByRole('combobox',{name:'Color theme'}).inputValue(),wanted);
  await scene.getByRole('button',{name:'Save scene'}).click();await scene.getByRole('button',{name:'Done'}).click();await p.keyboard.press('Control+Alt+e');
  await p.locator('#elyCouchQuick [data-ely-scene-shortcut=game]').click();
  assert.equal(await p.locator('#play').getAttribute('aria-pressed'),'true');
  assert.equal(await p.evaluate(()=>JSON.parse(localStorage.getItem('elysium.activity.scenes.v1')).game.enabled),true,'saved Game Night is enabled before reload');
  await p.reload();
  assert.equal(p.url(),url,'reload stays on the same local launcher URL');
  await p.waitForFunction(()=>document.getElementById('elyActivityScenes'));
  assert.equal(await p.evaluate(()=>JSON.parse(localStorage.getItem('elysium.activity.scenes.v1')).game.enabled),true,'saved Game Night survives reload');
  await open();
  await scene.locator('[data-scene-choice=game]').click();
  await p.waitForFunction(()=>document.querySelector('#elyActivityScenes [data-scene-choice=game]')?.getAttribute('aria-pressed')==='true'&&document.querySelector('#elyActivityScenes [data-scene-run=game]')?.disabled===false);
  assert.equal(await scene.locator('[data-scene-run=game]').isDisabled(),false);
  // Exercise the narrow same-tab reload recovery path without changing the
  // normal reload assertions above. A current persistent record always wins.
  await scene.getByRole('button',{name:'Save scene'}).click();
  await p.evaluate(()=>localStorage.removeItem('elysium.activity.scenes.v1'));
  await p.reload();await p.waitForFunction(()=>document.getElementById('elyActivityScenes'));
  assert.equal(await p.evaluate(()=>JSON.parse(localStorage.getItem('elysium.activity.scenes.v1')).game.enabled),true,'same-tab quick reload recovered the recent save');
  await open();
  await scene.locator('[data-scene-choice=work]').click();await scene.getByRole('checkbox',{name:'Enable Work Mode'}).check();await scene.getByRole('button',{name:'Save scene'}).click();await scene.locator('[data-scene-run=work]').click();
  if(edition==='public'){assert.ok(await scene.isVisible());assert.match(await scene.getByRole('status').innerText(),/unavailable/)}
  else{assert.equal(await p.locator('#admin').getAttribute('aria-pressed'),'true')}
  assert.deepEqual(errors,[]);console.log('PASS',edition,'scene opt-in, app reuse, theme/layout/texture, persistence, optional Work guard and opt-in lighting link');await p.close();
 }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
