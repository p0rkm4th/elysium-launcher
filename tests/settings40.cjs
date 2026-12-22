const {chromium}=require('playwright'), assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const root=process.argv[2], browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});
 try{
  for(const [edition,port] of [['public',17660],['private',17661]].filter(x=>(process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',').includes(x[0])))for(const viewport of [{width:390,height:720},{width:1280,height:720},{width:3840,height:2160}]){
   const p=await browser.newPage({viewport});const errors=[];p.on('pageerror',e=>errors.push(e.message));
   await p.goto(pathToFileURL(path.join(root,edition,'Elysium/Elysium.html')).href);
   await p.locator('#setup').click();
   if(edition==='private')await p.getByRole('button',{name:'System',exact:true}).click();
   const panel=p.locator('[data-settings-tools40]');await panel.waitFor();
   assert.equal(await panel.count(),1);
   const dialog=p.locator(edition==='private'?'#adminSettings':'#settings');
   const bounds=await dialog.evaluate(d=>({scroll:d.scrollWidth,client:d.clientWidth}));
   assert.ok(bounds.scroll<=bounds.client+2,JSON.stringify(bounds));
   if(viewport.width===1280)await p.screenshot({path:path.join(root,edition+'-settings.png')});
   const open=p.waitForEvent('popup');await panel.getByRole('button',{name:'Browser extensions'}).click();
   const q=await open;await q.waitForURL('http://127.0.0.1:'+port+'/extensions');
   await q.getByRole('heading',{name:'Browser extensions'}).waitFor();
   if(await q.getByRole('button',{name:'Restore missing stylesheet'}).isVisible()){
    await q.getByRole('button',{name:'Restore missing stylesheet'}).click();
    await q.getByText('Stylesheet restored.',{exact:false}).waitFor();
   }
   await q.getByText('All manifest-referenced files are present.').waitFor();
   assert.ok((await q.locator('#helperFolder').inputValue()).endsWith('Results'));
   await q.getByRole('button',{name:'Copy Helper folder'}).click();
   await q.getByText(/Folder (copied|selected)/).waitFor();
   await q.getByRole('button',{name:'Open Brave Extensions'}).click();
   await q.getByText('Brave Extensions opened.',{exact:true}).waitFor();
   for(let n=0;n<15&&!fs.existsSync(path.join(root,'home/brave-proof'));n++)await new Promise(r=>setTimeout(r,100));
   assert.equal(fs.readFileSync(path.join(root,'home/brave-proof'),'utf8').trim(),'brave://extensions');
   fs.unlinkSync(path.join(root,'home/brave-proof'));
   assert.deepEqual(errors,[]);
   console.log(edition,viewport.width,'settings and native extension setup OK');await q.close();await p.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
