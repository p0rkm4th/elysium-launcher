const {chromium}=require('playwright'), assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url'),fs=require('node:fs');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
try{
  for(const [kind,dir,viewport] of [['public',process.cwd(),{width:3840,height:2160}],['public',process.cwd(),{width:390,height:720}],['private',process.argv[2],{width:1280,height:720}]]){
    const app=path.join(dir,'Elysium','Elysium.html'),page=await b.newPage({viewport}),errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(pathToFileURL(app).href);
    const originalTheme=await page.locator('body').getAttribute('data-theme');
    const originalWallpaper=await page.locator('body').evaluate(e=>getComputedStyle(e).backgroundImage);
    const imgCount=await page.locator('main img').count();
    const root=kind==='public'?'#picker':'#adminSettings';
    const first=kind==='public'?'#theme':'#setup';
    const open=async()=>{await page.locator(first).click();await page.locator(root+' [data-elysurfaces] summary').click();};
    await open();
    const list=page.locator(root+' [data-elysurfaces]');
    await list.getByRole("button",{name:"Dark Aero",exact:true}).waitFor();
    assert.equal(await list.getByRole('button').count(),10);
    assert.equal(await list.getByRole('button',{name:'Dark Aero',exact:true}).getAttribute('aria-pressed'),'true');
    const got=new Set();
    for(const n of ['Minimal Matte','Industrial','Classic Deck','Silverline','Carbon Bento','Aqua Capsules','Blue Luna','Oxygen Graphite','Amber Ambiance']){
      await list.getByRole('button',{name:n,exact:true}).click();
      assert.equal(await list.getByRole('button',{name:n,exact:true}).getAttribute('aria-pressed'),'true');
      assert.equal(await page.locator('body').getAttribute('data-theme'), originalTheme);
      assert.equal(await page.locator('body').evaluate(e=>getComputedStyle(e).backgroundImage), originalWallpaper);
      got.add(await page.locator(root).evaluate(e=>getComputedStyle(e).backgroundImage));
    }
    assert.equal(got.size,9);
    await page.reload();
    assert.equal(await page.locator('body').getAttribute('data-texture37'),'ambiance');
    assert.equal(await page.locator('main img').count(),imgCount);
    await open();
    await list.getByRole('button',{name:'Dark Aero',exact:true}).focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('body').getAttribute('data-texture37'),'dark-aero');
    assert.deepEqual(errors,[]);
    const edge=await list.evaluate(e=>e.scrollWidth<=e.clientWidth+1);
    assert.ok(edge);
    await page.close();
    console.log('PASS '+kind+' '+viewport.width+'px: ten options, nine distinct surfaces, keyboard reset, persistence, no wallpaper or theme changes.');
  }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
