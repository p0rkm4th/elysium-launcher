const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
 try{
  for(const edition of (process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',')){
   const ctx=await browser.newContext({viewport:{width:1280,height:720},acceptDownloads:true});
   const p=await ctx.newPage(),errors=[];p.on('pageerror',e=>errors.push(e.message));
   await p.addInitScript(({edition})=>{
    const key=edition==='public'?'elysium.public.profile.v1':'hauntTV';
    if(!localStorage.getItem(key)){
     const privateLink={name:'Fixture service',url:'https://private.example.invalid:8443',icon:'',kind:'node'};
     if(edition==='public')localStorage.setItem(key,JSON.stringify({format:'elysium.tabs',version:1,tabs:[{id:'work',label:'Work',enabled:true,shortcuts:[privateLink]}],settings:{theme:'abyss',effects:'adaptive'}}));
     else localStorage.setItem(key,JSON.stringify({shortcuts:[{...privateLink,id:'fixture-work',tab:'work'}],theme:'abyss'}));
    }
   },{edition});
   await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium','Elysium.html')).href);
   const settings=edition==='private'?'#adminSettings':'#settings';
   async function open(){
    await p.locator('#setup').click();if(edition==='private')await p.getByRole('button',{name:'Appearance',exact:true}).click();
    const workshop=p.locator(settings+' [data-ely-workshop]');await workshop.waitFor();if(await workshop.getAttribute('open')===null)await workshop.locator('summary').click();
    await workshop.getByRole('button',{name:'Open theme workshop'}).click();await p.getByRole('dialog',{name:'Theme workshop'}).waitFor();
   }
   await open();const dlg=p.getByRole('dialog',{name:'Theme workshop'});
   await dlg.getByLabel('Appearance name').fill('Fixture dark look');
   const [download]=await Promise.all([p.waitForEvent('download'),dlg.getByRole('button',{name:'Export appearance'}).click()]);
   const content=JSON.parse(fs.readFileSync(await download.path(),'utf8'));
   assert.equal(content.format,'elysium.appearance.v1');assert.equal(content.name,'Fixture dark look');
   assert.ok(!JSON.stringify(content).includes('private.example.invalid'));
   const picture=await p.evaluate(()=>{const c=document.createElement('canvas');c.width=60;c.height=40;const x=c.getContext('2d');x.fillStyle='#345678';x.fillRect(0,0,60,40);return c.toDataURL('image/webp',.8)});
   const valid={format:'elysium.appearance.v1',version:1,name:'Night City fixture',look:{theme:'unavailable-theme-example',palette:{base:'#102030',left:'#223344',right:'#405060',ice:'#dbeeff',glow:'#9cbad4'},texture:'game-cyber-red',layout:'dashboard',effects:'low'},wallpaper:{mode:'image',image:picture,adaptive:false}};
   const input=dlg.locator('input[type=file]');await input.setInputFiles({name:'bad.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...valid,wallpaper:{mode:'image',image:'data:image/svg+xml;base64,PHN2Zz4='}}))});
   await dlg.getByRole('status').getByText(/Import stopped/).waitFor();
   assert.equal(await dlg.getByRole('button',{name:'Apply appearance & reload'}).count(),0);
   await input.setInputFiles({name:'look.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(valid))});
   const apply=dlg.getByRole('button',{name:'Apply appearance & reload'});await apply.waitFor();
   assert.equal(await dlg.locator('.workshopSwatches i').count(),5);
   await Promise.all([p.waitForEvent('load'),apply.click()]);
   await p.waitForFunction(()=>document.body.dataset.elysiumLayout==='dashboard'&&document.body.dataset.texture37==='game-cyber-red'&&document.body.dataset.elyWorkshopPalette==='on');
   assert.equal(await p.evaluate(()=>getComputedStyle(document.body).getPropertyValue('--ice').trim()),'#dbeeff');
   assert.equal(await p.evaluate(()=>localStorage.getItem('elysium.wallpaper.source.v1')),'image');
   assert.ok(await p.evaluate(key=>localStorage.getItem(key).includes('private.example.invalid'),edition==='public'?'elysium.public.profile.v1':'hauntTV'));
   await open();await dlg.getByRole('button',{name:'Use original palette'}).click();assert.equal(await p.locator('body').getAttribute('data-ely-workshop-palette'),null);
   assert.deepEqual(errors,[]);await ctx.close();
   console.log('PASS',edition,'appearance-only export, unsafe image refusal, portable palette fallback, image/layout/texture import, Work preservation and palette reset');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
