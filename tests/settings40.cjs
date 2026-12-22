const {chromium}=require('playwright'), assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const root=process.argv[2], browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});
 try{
  for(const [edition,port] of [['public',17660],['private',17661]].filter(x=>(process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',').includes(x[0])))for(const viewport of [{width:390,height:720},{width:1280,height:720},{width:3840,height:2160}]){
   const p=await browser.newPage({viewport});const errors=[];p.on('pageerror',e=>errors.push(e.message));
   fs.writeFileSync(path.join(root,edition,'Elysium/startup-status.js'),'window.ElysiumStartupStatus='+JSON.stringify({state:'degraded',message:'Fixture startup check needs attention.',at:Math.floor(Date.now()/1000)})+';');
   await p.goto(pathToFileURL(path.join(root,edition,'Elysium/Elysium.html')).href);
   await p.locator('#setup').click();
   if(edition==='private')await p.getByRole('button',{name:'System',exact:true}).click();
   const panel=p.locator('[data-settings-tools40]');await panel.waitFor();
   assert.equal(await panel.count(),1);
   const dialog=p.locator(edition==='private'?'#adminSettings':'#settings');
   const bounds=await dialog.evaluate(d=>({scroll:d.scrollWidth,client:d.clientWidth}));
   assert.ok(bounds.scroll<=bounds.client+2,JSON.stringify(bounds));
   if(viewport.width===1280)await p.screenshot({path:path.join(root,edition+'-settings.png')});
   assert.equal(await panel.locator('[data-startup-status]').isVisible(),false);
   await panel.locator('[data-helper-recovery] summary').click();
   await panel.getByText(/Last startup needs attention.*Fixture startup check needs attention/).waitFor();
   // Simulate OS protocol invocation, not a fake browser navigation.
   await p.evaluate(()=>{const original=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=function(){if(this.href.startsWith('elysium-helper-')){const request=this.href.split('/').filter(Boolean).at(-1);window.recoveryLink=this.href;window.ElysiumHelperRecovery={request,state:'ready',message:'Local helper restarted and verified.'};return}return original.call(this)}});
   const before=p.url();await panel.getByRole('button',{name:'Restart local helper',exact:true}).click();
   await panel.getByText('Local helper restarted and verified.',{exact:true}).waitFor();
   assert.equal(p.url(),before);assert.match(await p.evaluate(()=>recoveryLink),new RegExp('elysium-helper-'+edition+'://recover/[a-f0-9]{32}'));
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
   assert.equal(await q.locator('#extensionAddress').inputValue(),'brave://extensions/');
   await q.getByRole('button',{name:'Copy Brave Extensions address'}).click();
   await q.getByText(/Address (copied|selected)/).waitFor();
   assert.equal(fs.existsSync(path.join(root,'home/brave-proof')),false,'never launch restricted internal URL');
   assert.deepEqual(errors,[]);
   console.log(edition,viewport.width,'settings and native extension setup OK');await q.close();await p.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
