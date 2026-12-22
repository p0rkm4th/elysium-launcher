const {chromium}=require('playwright'),{pathToFileURL}=require('url'),path=require('path'),assert=require('assert');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});try{for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')){
 const p=await b.newPage({viewport:{width:1280,height:720}});let errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.addInitScript(()=>{localStorage.setItem('elysium.surface.v1','game-cyber-red');localStorage.setItem('elysium.layout.v1','dashboard')});
 const url=pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href;await p.goto(url);
 const before=await p.locator('#games').locator('a,button').count();
 await p.evaluate(()=>{window._opened=[];window.open=(...args)=>window._opened.push(args)});
 await p.locator('#setup').click();if(edition==='private')await p.getByRole('button',{name:'System',exact:true}).click();
 const buttons=p.locator('[data-ely-htpc]');await buttons.first().waitFor();assert.equal(await buttons.count(),2);
 for(const route of ['htpc','remote-play'])await p.locator('[data-ely-htpc="'+route+'"]').click();
 const opened=await p.evaluate(()=>window._opened);
 for(const [i,route] of ['htpc','remote-play'].entries()){const u=new URL(opened[i][0]);assert.equal(u.origin,'http://127.0.0.1:'+(edition==='private'?17661:17660));assert.equal(u.pathname,'/'+route);assert.match(u.searchParams.get('accent'),/^[0-9a-f]{6}$/);assert.match(u.searchParams.get('look'),/^(?:[0-9a-f]{6}-){4}[0-9a-f]{6};game-cyber-red;dashboard$/);}
 assert.equal(await p.locator('#games').locator('a,button').count(),before);assert.deepEqual(errors,[]);
 console.log('PASS',edition);await p.close();
 }}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
