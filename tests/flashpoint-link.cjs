const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});try{
const root=process.argv[2];for(const [kind,port] of [['public',17660],['private',17661]]){
 const p=await b.newPage({viewport:{width:1280,height:720}});
 const file=pathToFileURL(path.join(root,kind,'Elysium/Elysium.html')).href;
 await p.goto(file); await p.locator('#play').click();
 const a=p.locator('#games a[href="https://flashpointarchive.org/downloads"]');await a.click();
 const dialog=p.locator('#elyFlashpoint27');await dialog.waitFor();
 const open=p.waitForEvent('popup');await dialog.getByRole('link',{name:'Find / link installed Flashpoint'}).click();const q=await open;
 await q.waitForURL('http://127.0.0.1:'+port+'/flashpoint');
 if(await q.getByRole('button',{name:'Find and link installed Flashpoint'}).isVisible())await q.getByRole('button',{name:'Find and link installed Flashpoint'}).click();
 await q.getByText(/Flashpoint is linked at/).waitFor();
 await q.getByRole('button',{name:'Launch Flashpoint',exact:true}).click();
 await q.getByText('Launch requested.',{exact:false}).waitFor();
 for(let j=0;j<10&&!fs.existsSync(path.join(root,'home/launch-proof'));j++)await new Promise(r=>setTimeout(r,100));
 assert.ok(fs.existsSync(path.join(root,'home/launch-proof')));
 fs.unlinkSync(path.join(root,'home/launch-proof'));await q.close();
 await p.reload();await p.locator('#play').click();
 // Status probe is local. Wait for the old dialog copy to reflect the marker.
 await p.waitForFunction(()=>document.querySelector('#elyFlashpoint27 p')?.textContent.startsWith('Flashpoint is installed'));
 // Custom protocols cannot be dispatched by headless Chromium; the local
 // helper's Launch button above verified the actual fixture process.
 await a.click();assert.equal(await dialog.isVisible(),false);
 console.log(kind,'existing install linked, native launch executed, tile bypasses manual options');
 await p.close()
}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)})
