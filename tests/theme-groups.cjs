const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.ELYSIUM_TEST_BROWSER,headless:true});
 try{
 for(const size of [{width:1280,height:720},{width:390,height:720}]){
 const p=await b.newPage({viewport:size,offline:true}),errs=[];
 p.on('pageerror',e=>errs.push(e.message));
 await p.goto(pathToFileURL(path.resolve('Elysium/Elysium.html')).href);
 await p.locator('#theme').click();
 assert.equal(await p.locator('#palettes button').count(),305);
 const group=p.getByRole('combobox',{name:'Franchise'});
 const options=await group.locator('option').evaluateAll(els=>els.map(e=>e.value));
 const counts=[];
 for(const n of options.slice(2)){await group.selectOption(n);counts.push(await p.locator('#palettes button').count())}
 assert.equal(options.length-2,24);assert.equal(Math.min(...counts),10);assert.equal(counts.reduce((a,b)=>a+b,0),287);
 await group.selectOption('Tomb Raider');
 await p.getByRole('searchbox',{name:'Find a palette'}).fill('moonlit descent');
 await p.getByRole('button',{name:/Moonlit Descent/}).click();
 const selected=await p.locator('body').getAttribute('data-theme'); assert.match(selected,/^theme37-/);
 await p.reload();assert.equal(await p.locator('body').getAttribute('data-theme'),selected);
 await p.locator('#theme').click();assert.equal(await group.inputValue(),'Tomb Raider');
 assert.deepEqual(errs,[]);console.log(size.width+'px: 24 groups, 287 franchise palettes, previous v37 theme ID retained.');
 await p.close()
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
