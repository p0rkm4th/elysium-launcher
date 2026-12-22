const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const core=require('../Elysium/rom-search.js');
assert.deepEqual(Object.keys(core.modes),['all','roms','hacks','homebrew','guides']);
const query=(mode)=>new URL(core.url('Example Game',mode)).searchParams;
assert.equal(query().get('kind'),'all');
assert.match(query('all').get('q'),/"ROM" OR "ROM hack"/);
assert.match(query('roms').get('q'),/"game ROM"/);
assert.doesNotMatch(query('roms').get('q'),/site:romhackplaza/);
assert.match(query('hacks').get('q'),/site:romhackplaza.org/);
assert.equal(core.url('   ','roms'),'');
assert.equal(query('__proto__').get('kind'),'all');
assert.ok(core.allows(new URL('https://games.example/release'),core.modes.roms));
assert.ok(core.allows(new URL('https://games.example/release'),core.modes.all));
assert.ok(!core.allows(new URL('https://games.example/release'),core.modes.hacks));
assert.ok(core.allows(new URL('https://www.romhackplaza.org/hacks/fixture'),core.modes.hacks));
assert.ok(!core.allows(new URL('https://romhackplaza.org.example/'),core.modes.hacks));
assert.ok(!core.allows(new URL('file:///tmp/example'),core.modes.all));
assert.equal(fs.readFileSync(path.join(__dirname,'../Elysium/rom-search.js'),'utf8'),fs.readFileSync(path.join(__dirname,'../Elysium/Results/rom-search.js'),'utf8'));
console.log('PASS ROM search modes, defaults, source filtering and synchronized catalog');
if(process.argv[2]) (async()=>{
 const {chromium}=require('playwright'),{pathToFileURL}=require('node:url');
 const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
 try {
  const p=await b.newPage({viewport:{width:1280,height:720}});
  await p.goto(pathToFileURL(path.join(process.argv[2],'public/Elysium/Elysium.html')).href);
  await p.locator('#play').click();
  const scope=p.locator('#playSearch27 select');
  assert.equal(await scope.inputValue(),'all');
  await scope.selectOption('roms');
  assert.match(await p.locator('#playTerm27').getAttribute('placeholder'),/full games/);
  await p.context().route('https://www.google.com/search?*',route=>route.fulfill({status:200,body:'fixture'}));
  const popup=p.waitForEvent('popup');
  await p.locator('#playTerm27').fill('Example Game');
  await p.locator('#playTerm27').press('Enter');
  const q=await popup;await q.waitForURL('https://www.google.com/search?*');
  assert.equal(new URL(q.url()).searchParams.get('kind'),'roms');
  assert.match(new URL(q.url()).searchParams.get('q'),/"game ROM"/);
  await q.close();await p.reload();await p.locator('#play').click();
  assert.equal(await scope.inputValue(),'roms');
  console.log('PASS launcher defaults, full game scope, search submission and persistence');
  const results=await b.newPage();
  await results.addInitScript(()=>{const attach=Element.prototype.attachShadow;Element.prototype.attachShadow=function(init){return attach.call(this,{...init,mode:'open'})}});
  await results.route('https://www.google.com/search?*',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><html><body><div id="search"><a href="https://games.example/release"><h3>Example Game ROM release</h3></a><a href="https://romhackplaza.org/hacks/example"><h3>Example Game patch</h3></a><a href="https://games.example/example.zip"><h3>Example Game ZIP</h3></a></div></body></html>'}));
  for(const mode of ['all','roms','hacks']){
   await results.goto(core.url('Example Game',mode));
   await results.addScriptTag({path:path.resolve(__dirname,'../Elysium/Results/rom-search.js')});
   await results.addScriptTag({path:path.resolve(__dirname,'../Elysium/Results/results.js')});
   const links=results.locator('dialog main a');await links.first().waitFor({state:'visible'});
   const urls=await links.evaluateAll(nodes=>nodes.map(a=>a.href));
   assert.ok(urls.includes('https://romhackplaza.org/hacks/example'));
   assert.equal(urls.includes('https://games.example/release'),mode!=='hacks');
   assert.ok(!urls.includes('https://games.example/example.zip'));
  }
  console.log('PASS full-game pages in themed results, hack-only scope and direct-file exclusion');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
