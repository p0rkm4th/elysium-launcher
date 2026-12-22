const {chromium}=require('playwright'), assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url'), path=require('node:path');
(async()=>{
 const [root,version='37']=process.argv.slice(2);
 const browser=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
 try {
  for(const [edition,wide] of [['public',false],['public',true],['private',true]].filter(x=>(process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',').includes(x[0]))){
   const page=await browser.newPage({offline:true,viewport:wide?{width:3840,height:2160}:{width:390,height:720}});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.goto(pathToFileURL(path.resolve(root,edition,'Elysium','Elysium.html')).href);
   const personal=edition==='private';
   await page.locator('#setup').click();
   if(personal)await page.getByRole('button',{name:'System',exact:true}).click();
   const about=page.locator('[data-elysium-about]');
   if(version==='none'){
    assert.equal(await about.count(),0);
   }else{
    await about.locator('summary').focus();await page.keyboard.press('Enter');
    await about.getByText('Installed version: v'+version+' · '+(personal?'Personal edition':'Public edition'),{exact:true}).waitFor();
    assert.match(await about.getByRole('link',{name:'Release notes'}).getAttribute('href'),new RegExp('/tag/v'+version+'$'));
    assert.ok(await about.getByRole('link',{name:'Project & support'}).isVisible());
    if(personal){
     await page.getByRole('button',{name:'Appearance',exact:true}).click();
     assert.equal(await about.count(),0);
     await page.getByRole('button',{name:'System',exact:true}).click();
     assert.equal(await about.count(),1);
     assert.equal(await about.getAttribute('open'),null);
    }
   }
   assert.deepEqual(errors,[]);
   console.log(edition+' '+(wide?'4K':'390px')+': offline About '+version);
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
