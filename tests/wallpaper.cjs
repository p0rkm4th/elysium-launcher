const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
for(const kind of ['public','private']){
 const root=path.join(process.argv[2],kind,'Elysium');
 const p=await b.newPage({userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/151.0.0.0 Safari/537.36',viewport:{width:1280,height:720}});
 await p.goto(pathToFileURL(path.join(root,'Elysium.html')).href);
 const sel=kind==='private'?'#adminSettings':'#picker';
 await p.locator(kind==='private'?'#setup':'#theme').click();
 const panel=p.locator(sel+' .wallSources37');
 await panel.locator('summary').click();
 await panel.getByRole('button',{name:'Use Wallpaper Engine still'}).click();
 await panel.getByText('Wallpaper Engine still applied.').waitFor();
 assert.equal(await p.locator('body').getAttribute('data-wall-source37'),'engine');
 assert.match(await p.locator('body').evaluate(e=>getComputedStyle(e).backgroundImage),/wallpaper-engine-preview37/);
 await panel.locator('input[type=file]').setInputFiles(path.join(root,'manual.png'));
 await panel.getByText('Local still applied.').waitFor();
 assert.equal(await p.locator('body').getAttribute('data-wall-source37'),'image');
 await p.reload();
 assert.equal(await p.locator('body').getAttribute('data-wall-source37'),'image');
 await p.locator(kind==='private'?'#setup':'#theme').click();await panel.locator('summary').click();
 await panel.getByRole('button',{name:'Use theme wallpaper'}).click();
 assert.equal(await p.locator('body').getAttribute('data-wall-source37'),null);
 console.log('PASS '+kind+': poster fixture, local image, persistence, restore default.');
 await p.close();
}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
