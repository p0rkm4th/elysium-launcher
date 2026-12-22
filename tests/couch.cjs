const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
(async()=>{const tv=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});const phone=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});
try{
 for(const [edition,port] of [['public',17660],['private',17661]].filter(x=>(process.env.ELYSIUM_TEST_EDITIONS||'public,private').split(',').includes(x[0]))){
  const p=await tv.newPage({viewport:{width:1280,height:720}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.goto(pathToFileURL(path.join(process.argv[2],edition,'Elysium/Elysium.html')).href);
  await p.locator('#setup').click();if(edition==='private')await p.getByRole('button',{name:'System',exact:true}).click();
  const popup=p.waitForEvent('popup');await p.getByRole('button',{name:'Phone remote',exact:true}).click();const setup=await popup;
  await setup.getByRole('button',{name:'Start phone remote and display QR'}).click();
  await setup.getByText('Pairing is ready.',{exact:true}).waitFor();
  assert.equal(await setup.getByRole('img',{name:'Phone remote pairing QR code'}).count(),1);
  const remoteURL=await setup.locator('main code').innerText();
  assert.match(remoteURL,/^http:\/\/127\.0\.0\.1:\d+\/p\//);
  await setup.close();await p.bringToFront();
  await p.locator(edition==='private'?'#adminSettings':'#settings').getByRole('button',{name:'Done',exact:true}).click();
  await p.locator('#play').click();const first=p.locator('#games>a').first();await first.focus();
  // Two separate Chromium instances represent the focused TV and the phone.
  await p.evaluate(()=>window.dispatchEvent(new Event('focus')));
  const q=await phone.newPage({viewport:{width:390,height:720}});
  await q.goto(remoteURL);
  await p.evaluate(()=>{window.remoteTrace=[];document.addEventListener('elysium:remote-action',e=>window.remoteTrace.push({action:e.detail,focus:document.hasFocus(),hidden:document.hidden,idle:!!document.querySelector('#idleOverlay:not([hidden]),#screen:not([hidden])')}))});
  const tvSession=await p.context().newCDPSession(p);
  await tvSession.send('Emulation.setFocusEmulationEnabled',{enabled:true});
  // A real phone never takes OS window focus away from the TV. Playwright
  // mouse clicks in the second Chromium instance can foreground it on
  // Windows, pausing the TV's deliberately focus-gated remote polling.
  // Activate the real phone form buttons without moving desktop focus.
  async function phoneTap(label){
    const button=q.getByRole('button',{name:label,exact:true});
    await button.waitFor({state:'visible'});
    await p.bringToFront();
    await p.waitForFunction(()=>document.hasFocus()&&!document.hidden);
    const [response]=await Promise.all([q.waitForResponse(r=>r.request().method()==='POST'&&r.url().endsWith('/command')),button.evaluate(el=>el.click())]);
    assert.equal(response.status(),303,label+' accepted by remote server');
    await q.locator('#nav[aria-busy="false"]').waitFor();
    const state=JSON.parse(fs.readFileSync(path.join(process.argv[2],edition,'Elysium/phone-remote-state.js'),'utf8').split(' = ')[1].trim().replace(/;$/,''));
    assert.equal(state.commands.at(-1).action,label==='→'?'right':'keyboard');
  }
  await phoneTap('→');
  await p.waitForFunction(()=>document.querySelectorAll('#games>a')[1]===document.activeElement);
  await phoneTap('Keyboard');
  const k=p.locator('#elyKeyboardNext');
  try{await k.waitFor({timeout:5000})}catch(err){console.error('Remote diagnostic',await p.evaluate(()=>({events:window.remoteTrace,focus:document.hasFocus(),hidden:document.hidden,idle:!!document.querySelector('#idleOverlay:not([hidden]),#screen:not([hidden])'),focused:document.activeElement?.id})));throw err}
  await p.bringToFront();
  await k.getByRole('button',{name:'q',exact:true}).click();
  await k.getByRole('button',{name:'w',exact:true}).click();
  assert.equal(await k.locator('output').innerText(),'qw');
  await k.getByRole('button',{name:'Delete',exact:true}).click();
  assert.equal(await k.locator('output').innerText(),'q');
  await p.keyboard.press('Escape');assert.equal(await k.isVisible(),false);
  // Disabling pairing revokes the phone endpoint and clears the local state.
  await q.close();const stop=await tv.newPage();await stop.goto('http://127.0.0.1:'+port+'/remote');await stop.getByRole('button',{name:'Stop phone remote'}).click();
  await stop.getByText('Phone remote stopped.',{exact:true}).waitFor();await stop.close();
  assert.deepEqual(errors,[]);
  await p.close();console.log(edition,'QR pair, independent phone navigation, couch keyboard, and stop OK');
 }
}finally{await phone.close();await tv.close()}})().catch(e=>{console.error(e);process.exit(1)});
