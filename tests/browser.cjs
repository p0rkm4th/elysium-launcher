/* Run after npm install playwright; supply the path to an installed Elysium folder.
   Set CHROMIUM_EXECUTABLE to a locally available test Chromium if needed. */
const {chromium}=require('playwright'),path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]||'Elysium');
const uri='file://'+root+'/Elysium.html';
const stamp=Date.now(),mock=[
 {id:'1',title:'Prime Video',kind:'watch',service:'Prime Video',url:'https://www.amazon.com/gp/video/storefront',evidence:'app',at:stamp},
 {id:'2',title:'Named fixture episode',kind:'watch',service:'Hulu',url:'https://www.hulu.com/watch/abcdef12-1234-abcd-1234-1234567890ef',evidence:'played',at:stamp-1}
];
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE,headless:true});
 try{
  for(const [width,height] of [[390,720],[620,800],[1280,720],[2048,1163],[3840,2160]]){
   const p=await b.newPage({viewport:{width,height},acceptDownloads:true});const issues=[];
   p.on('pageerror',e=>issues.push(e.message));p.on('console',m=>{if(m.type()==='error')issues.push(m.text())});
   await p.goto(uri);
   await p.getByRole('link',{name:'Netflix',exact:true}).waitFor();
   assert.equal(await p.locator('#tiles>a').count(),11);
   assert.equal(await p.getByRole('button',{name:'Work',exact:true}).count(),0);
   await p.getByRole('button',{name:'Play',exact:true}).click();
   assert.equal(await p.locator('#games>a').count(),10);
   await p.getByRole('button',{name:'Settings',exact:true}).click();
   await p.getByLabel('Enable Work').check();
   await p.getByLabel('Tab to edit').selectOption('work');
   await p.getByLabel('Shortcut name').fill('Fixture Node');
   await p.getByLabel('Shortcut URL').fill('https://node.example.test:9090/');
   await p.getByRole('button',{name:'Add shortcut'}).click();
   await p.getByRole('button',{name:'Done'}).click();
   await p.getByRole('button',{name:'Work'}).click();
   await p.waitForFunction(()=>document.querySelector('#adminTiles').style.getPropertyValue('--i26')!=='');
   await p.getByRole('link',{name:'Fixture Node'}).waitFor();
   const balance=await p.locator('#adminTiles').evaluate(el=>{const a=el.getBoundingClientRect(),t=el.querySelector('a').getBoundingClientRect();return Math.abs((a.left+a.right-t.left-t.right)/2)});
   assert.ok(balance<=1.5,'single icon not centered: '+balance);
   assert.equal(await p.locator('main').evaluate(e=>e.scrollWidth-e.clientWidth),0);
   await p.getByRole('button',{name:'Settings',exact:true}).click();
   const [download]=await Promise.all([p.waitForEvent('download'),p.getByRole('button',{name:'Export all tabs'}).click()]);
   const exported=JSON.parse(fs.readFileSync(await download.path(),'utf8'));
   assert.equal(exported.tabs.find(t=>t.id==='work').shortcuts[0].name,'Fixture Node');
   await p.getByRole('button',{name:'Done'}).click();
   if(width===2048){
    await p.emulateMedia({reducedMotion:'reduce'});
    async function idleHash(){
     await p.getByRole('button',{name:'Idle preview'}).click();
     await p.waitForFunction(()=>{const c=document.getElementById('city');return c.getContext('2d').getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v>0)});
     const data=await p.locator('#city').evaluate(c=>c.toDataURL());await p.getByRole('button',{name:'Exit idle preview'}).click();return data;
    }
    const first=await idleHash();await p.getByRole('button',{name:'Theme',exact:true}).click();await p.getByRole('button',{name:'Stygian',exact:true}).click();
    const next=await idleHash();assert.notEqual(first,next);await p.screenshot({path:'/tmp/elysium-release-checked.jpg',quality:76});
   }
   assert.deepEqual(issues,[]);await p.close();
  }
  const popup=await b.newPage({viewport:{width:390,height:700}});
  await popup.addInitScript(events=>{
   window.chrome ||= {};window.chrome.runtime={sendMessage:async msg=>({ok:true,enabled:true,events,signals:{hulu:'saved'}})};
  },mock);
  await popup.goto('file://'+root+'/Results/history.html');
  await popup.getByRole('link',{name:'Named fixture episode'}).waitFor();
  assert.equal(await popup.getByRole('link',{name:'Prime Video'}).count(),0);
  await popup.getByRole('button',{name:'Opened',exact:true}).click();
  await popup.getByRole('link',{name:'Prime Video'}).waitFor();
  assert.equal(await popup.getByRole('link',{name:'Named fixture episode'}).count(),0);
  await popup.getByText('Playback tracking',{exact:true}).click();
  await popup.getByText('Hulu: Playback recorded').waitFor();
  await popup.getByText('Mark a title watched',{exact:true}).click();
  await popup.getByLabel('Title watched').waitFor();
  console.log('PASS: fresh install, five viewports, no default Work tile, setup/export, two palette renders, playback/open UI');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
