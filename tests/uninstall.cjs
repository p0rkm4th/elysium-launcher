const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
(async()=>{const home=process.argv[2],root=path.join(home,'Elysium-TV'),browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});try{
 const p=await browser.newPage({viewport:{width:1280,height:720},acceptDownloads:true});
 await p.goto(pathToFileURL(path.join(root,'Elysium/Elysium.html')).href);
 await p.evaluate(()=>localStorage.setItem('elysium.surface.v1','industrial'));
 await p.locator('#setup').click();await p.locator('[data-elysium-about] summary').click();
 const download=p.waitForEvent('download'),popup=p.waitForEvent('popup');
 await p.getByRole('button',{name:'Export settings & uninstall',exact:true}).click();
 const d=await download;await d.saveAs(path.join(home,'Downloads',d.suggestedFilename()));
 const q=await popup;await q.getByRole('heading',{name:'Uninstall Elysium'}).waitFor();
 await q.getByRole('checkbox').check();await q.getByRole('button',{name:'Back up & remove Elysium'}).click();
 await q.getByText(/Backup verified at/).waitFor();
 await p.close();await q.close();
 const log=path.join(home,'.elysium-backups/public-Elysium-TV/uninstall-status.txt');
 for(let n=0;n<50&&!fs.existsSync(log);n++)await new Promise(r=>setTimeout(r,200));
 assert.match(fs.readFileSync(log,'utf8'),/Removed Elysium/);assert.ok(!fs.existsSync(root));
 console.log('PASS actual browser export and confirmed native removal; local backup present.');
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)});
