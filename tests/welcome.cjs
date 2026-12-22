const {chromium}=require('playwright'), assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({executablePath:process.env.ELYSIUM_TEST_BROWSER,headless:true});
try{
 const dir=process.argv[2],base='http://127.0.0.1:17660'; const ctx=await b.newContext();const p=await ctx.newPage();
 await p.goto(base+'/welcome');
 await p.getByRole('heading',{name:'Welcome to Elysium'}).waitFor();
 await p.getByRole('button',{name:'Quick start (recommended)'}).click();
 await p.getByText('Setup saved.',{exact:false}).waitFor();
 assert.ok(!fs.existsSync(path.join(dir,'.elysium-welcome.pending')));
 const quick=fs.readFileSync(path.join(dir,'Elysium/setup-profile.js'),'utf8');
 assert.ok(quick.includes('abyss')&&!quick.includes('ElysiumFirstRunCalibration'));
 assert.ok(!quick.includes('Lab Dashboard'));
 // Reset only the CI fixture for the optional custom-flow regression.
 fs.writeFileSync(path.join(dir,'Elysium/setup-profile.js'),'window.ElysiumSetup = null;\n');
 fs.writeFileSync(path.join(dir,'.elysium-welcome.pending'),'');
 await p.goto(base+'/welcome');

 await p.getByLabel('Default theme').selectOption('seafoam');
 await p.getByRole('checkbox',{name:'Enable the optional Work tab'}).check();
 await p.getByRole('checkbox',{name:'Prepare Elysium Helper and open setup instructions'}).check();
 await p.getByRole('combobox',{name:'Tab',exact:true}).first().selectOption('work');
 await p.getByRole('textbox',{name:'Name',exact:true}).first().fill('Lab Dashboard');
 await p.getByRole('textbox',{name:'Address',exact:true}).first().fill('https://lab.example.test:8443/web?token=not-saved');
 await p.getByRole('button',{name:'Finish setup and open Elysium'}).click();
 await p.getByText('Setup saved.',{exact:false}).waitFor();
 assert.ok(!fs.existsSync(path.join(dir,'.elysium-welcome.pending')));
 assert.ok(!fs.readFileSync(path.join(dir,'Elysium/setup-profile.js'),'utf8').includes('not-saved'));
 await p.getByRole('heading',{name:'Elysium Helper'}).waitFor();
 await p.getByText('Helper setup instructions opened; use the Brave Extensions address shown below.',{exact:false}).waitFor();
 const main=await ctx.newPage();await main.goto(pathToFileURL(path.join(dir,'Elysium/Elysium.html')).href);
 assert.equal(await main.locator('body').getAttribute('data-theme'),'seafoam');
 await main.getByRole('dialog',{name:'TV and controller calibration'}).getByRole('button',{name:'Save',exact:true}).click();
 await main.locator('#admin').click();
 assert.equal(await main.getByRole('link',{name:'Lab Dashboard',exact:true}).getAttribute('href'),'https://lab.example.test:8443/web');
 assert.equal(await p.getByRole('button',{name:'Finish setup and open Elysium'}).count(),0);
 assert.equal((await ctx.request.post(base+'/welcome-save',{headers:{Origin:'http://example.test'},form:{token:'bad'}})).status(),403);
 console.log('PASS browser first-run wizard seeded the theme and Work shortcut, displayed extension steps, and refused duplicate setup.');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
