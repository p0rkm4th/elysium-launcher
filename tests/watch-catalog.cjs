const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
const watch=require('../Elysium/rom-search.js').watch;
(async()=>{
 assert.equal(watch.defaults.length,11);assert.equal(watch.optional.length,16);
 const initial=new URL(watch.url('Fixture film','',watch.defaults));assert.match(initial.searchParams.get('q'),/site:youtube.com/);assert.match(initial.searchParams.get('q'),/site:peacocktv.com/);assert.match(initial.searchParams.get('q'),/site:channelsurfer.tv/);
 assert.ok(!initial.searchParams.get('q').includes('site:tubitv.com'));
 assert.equal(watch.url('Fixture','',[]),'');assert.ok(watch.allows(new URL('https://tubitv.com/movies/1'),'tubi'));assert.ok(!watch.allows(new URL('https://www.netflix.com/title/1'),'tubi'));assert.ok(!watch.allows(new URL('https://www.amazon.com/products/1'),'prime'));assert.ok(!watch.allows(new URL('https://tubitv.com.evil.com'),'tubi'));
 const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
  const p=await b.newPage({viewport:{width:1280,height:720}});await p.goto(pathToFileURL(path.join(process.argv[2],'public/Elysium/Elysium.html')).href);
  assert.equal(await p.locator('#tiles>a').count(),11);await p.locator('#setup').click();const d=p.locator('[data-watch-search]');await d.locator('summary').click();
  assert.equal(await d.getByLabel('Tubi app',{exact:true}).isChecked(),false);
  assert.equal(await d.getByLabel('Tubi search',{exact:true}).isChecked(),false);
  await d.getByLabel('Tubi app',{exact:true}).check();assert.equal(await p.locator('#tiles>a').count(),12);
  assert.equal(await d.getByLabel('Tubi search',{exact:true}).isChecked(),true);
  await d.getByLabel('Netflix search',{exact:true}).uncheck();
  await p.locator('#settings [data-close]').click();await p.reload();
  assert.equal(await p.locator('#tiles>a').count(),12);assert.equal(await p.locator('#tiles>a[aria-label="Tubi"] svg').count(),1);
  await p.locator('#scope').click();await p.locator('#term').fill('Fixture film');
  await p.context().route('https://www.google.com/search?*',route=>route.fulfill({status:200,body:'fixture'}));
  const popup=p.waitForEvent('popup');await p.locator('#term').press('Enter');const q=await popup;await q.waitForURL('https://www.google.com/search?*');
  const url=new URL(q.url());assert.ok(url.searchParams.get('providers').includes('tubi'));assert.ok(!url.searchParams.get('providers').includes('netflix'));assert.match(url.searchParams.get('q'),/site:tubitv.com/);assert.doesNotMatch(url.searchParams.get('q'),/site:netflix.com/);await q.close();
  await p.locator('#setup').click();await d.locator('summary').click();await d.getByLabel('Tubi app',{exact:true}).uncheck();assert.equal(await p.locator('#tiles>a').count(),11);
  console.log('PASS Watch defaults, optional branded tile, independent provider picks, persistence and real submitted search');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
