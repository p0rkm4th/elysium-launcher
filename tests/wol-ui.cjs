const {chromium}=require('playwright'),{pathToFileURL}=require('url'),path=require('path'),assert=require('assert');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});try{for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')){
 const p=await b.newPage({viewport:{width:1280,height:720}});let errors=[];p.on('pageerror',e=>errors.push(e.message));
 const url=pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href;await p.goto(url);
 await p.locator('#play').click();const tile=p.locator('[data-ely-wol-tile]');await tile.waitFor();
 assert.equal(await tile.getAttribute('href'),'http://127.0.0.1:'+(edition==='private'?17661:17660)+'/wol');
 assert.equal(await tile.count(),1);await p.locator('#watch').click();await p.locator('#play').click();await tile.waitFor();assert.equal(await tile.count(),1);
 await p.locator('#setup').click();if(edition==='private')await p.getByRole('button',{name:'System',exact:true}).click();
 const button=p.locator('[data-ely-wol]');await button.waitFor();assert.equal(await button.innerText(),'Wake gaming PC');
 assert.deepEqual(errors,[]);console.log('PASS',edition);await p.close();
 }}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
