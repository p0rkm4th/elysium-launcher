const {chromium}=require('playwright'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url'),path=require('node:path');
(async()=>{const b=await chromium.launch({executablePath:process.env.ELYSIUM_TEST_BROWSER,headless:true});
try{
 for(const [width,height] of [[390,720],[1280,720],[3840,2160]]){
  const p=await b.newPage({viewport:{width,height}}), e=[];p.on('pageerror',x=>e.push(x.message));
  await p.goto(pathToFileURL(path.resolve('Elysium/Elysium.html')).href);
  assert.equal(await p.locator('#tiles .tileGlyph36').count(),11);
  await p.locator('#play').click();
  assert.equal(await p.locator('#games .tileGlyph36').count(),10);
  assert.equal(await p.locator('#games img[alt=""]').count(),1);
  await p.locator('#theme').click();
  assert.equal(await p.locator('#palettes button').count(),18);
  const before=await p.locator('#elysium-favicon').getAttribute('href');
  await p.getByRole('button',{name:'Sea Glass',exact:true}).click();
  const after=await p.locator('#elysium-favicon').getAttribute('href');
  assert.notEqual(after,before);
  await p.locator('#setup').click();
  await p.getByRole('button',{name:'Set up Work tab',exact:true}).click();
  await p.getByRole('button',{name:'Storage / NAS',exact:true}).click();
  await p.getByRole('button',{name:'Monitoring',exact:true}).click();
  await p.getByRole('button',{name:'Continue',exact:true}).click();
  await p.getByRole('textbox',{name:'Storage / NAS URL',exact:true}).fill('https://nas.example.test/');
  await p.getByRole('textbox',{name:'Monitoring URL',exact:true}).fill('https://status.example.test/view?token=discarded');
  await p.getByRole('button',{name:'Continue',exact:true}).click();
  assert.equal(await p.getByRole('link',{name:'NAS',exact:true}).count(),0);
  await p.getByRole('button',{name:'Add to Work',exact:true}).click();
  await p.getByRole('link',{name:'NAS',exact:true}).waitFor();
  assert.equal(await p.locator('#adminTiles .tileGlyph36').count(),2);
  assert.equal(await p.getByRole('link',{name:'Uptime monitor',exact:true}).getAttribute('href'),'https://status.example.test/view');
  await p.reload();
  await p.locator('#admin').click();
  assert.equal(await p.locator('#adminTiles .tileGlyph36').count(),2);
  assert.equal(await p.locator('#elysium-favicon').getAttribute('href'),after);
  assert.deepEqual(e,[]);
  console.log('PASS '+width+'×'+height+': full catalog, theme persistence, Work wizard sets two distinct icons, no credentials');
  await p.close();
 }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
