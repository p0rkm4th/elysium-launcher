const {chromium}=require('playwright'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url'),path=require('node:path');
(async()=>{
  const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});
  try{
    const page=await b.newPage();
    for(const port of process.argv.slice(2)){
      await page.goto('http://127.0.0.1:'+port+'/play');
      await page.getByRole('button',{name:'Install and link Play apps'}).click();
      await page.getByText('Setup is running. Status updates automatically.').waitFor();
      await page.waitForURL('**/play');
      await page.getByText('Fixture: downloading and installing…',{exact:true}).waitFor();
      await page.getByText('Fixture: ready',{exact:true}).waitFor();
      assert.equal(await page.locator('meta[http-equiv=refresh]').count(),0);
      await page.getByRole('button',{name:'Install and link Play apps'}).waitFor();
      await page.getByText('Setup finished.',{exact:false}).waitFor();
      console.log('Progress and completion on '+port+' without resubmitting.');
    }
    await page.goto(pathToFileURL(path.resolve('Elysium/Elysium.html')).href);
    await page.locator('#theme').click();
    assert.equal(await page.locator('#palettes button').count(),305);
    await page.getByRole('searchbox',{name:'Find a palette'}).fill('no-face');
    const theme=page.getByRole('button',{name:/No-Face’s Feast/});
    await theme.click();
    const id=await page.locator('body').getAttribute('data-theme');
    assert.match(id,/^theme37-\d+$/);
    await page.reload();
    assert.equal(await page.locator('body').getAttribute('data-theme'),id);
    console.log('305 public palettes, search and profile persistence passed.');
  } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
