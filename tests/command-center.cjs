const {chromium}=require('playwright'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url'),path=require('node:path');
(async()=>{const base=process.argv[2],b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER,args:['--no-sandbox']});
try{
for(const viewport of [{width:1280,height:720},{width:390,height:720},{width:3840,height:2160}]){
 const p=await b.newPage({viewport});const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.goto(pathToFileURL(path.join(base,'private/Elysium/Elysium.html')).href);await p.locator('#admin').click();
 const tile=p.getByRole('button',{name:'Haunt Command Center',exact:true});await tile.waitFor();
 await tile.click();const hud=p.locator('#health');await hud.getByText('Waiting for the monitoring bridge.',{exact:true}).waitFor();
 const old=Date.now()-1000,report={at:old,Monitors:{up:10,down:1,other:0},Herd:{online:7,total:7,active:3},Gateway:'Reachable',Kuma:'Timeout',client:'test launcher',via:'test route',inventory:{'Node A':'10.0.0.1'}};
 await p.evaluate(h=>window.reportHealth(h),report);
 await hud.getByText('10 up · 1 down',{exact:true}).waitFor();
 await hud.getByText('7 / 7 online',{exact:true}).waitFor();
 await hud.getByText('Active requests (aggregate, not agents or GPU load)',{exact:true}).waitFor();
 await hud.getByText(/Launcher: test launcher · Monitoring via: test route/).waitFor();
 await hud.getByRole('button',{name:'Nodes & agents',exact:true}).click();
 await hud.getByText('Discovered · status unknown',{exact:true}).waitFor();
 await hud.getByText(/Node request counts and GPU utilization are not provided/).waitFor();
 await hud.getByText(/Individual agent status and workload are not provided/).waitFor();
 assert.equal(await hud.getByText('10.0.0.1',{exact:true}).count(),0);
 await p.evaluate(h=>window.reportHealth({...h,at:h.at+1,telemetry:{nodes:[{name:'Compute',status:'online',requests_active:2,gpu_utilization_percent:33}],agents:[{name:'Agent A',status:'idle',tasks_active:0}]}}),report);
 await hud.getByText(/GPU utilization: 33%/).waitFor();
 await hud.getByText('Active tasks: 0',{exact:true}).waitFor();
 assert.ok(await hud.getByRole('button',{name:'Nodes & agents',exact:true}).isVisible());
 assert.equal(await hud.evaluate(e=>e.scrollWidth<=e.clientWidth+1),true,'horizontal viewport overflow');
 await hud.getByRole('button',{name:'Close',exact:true}).click();
 await p.evaluate(()=>{window.reportHealth({at:Date.now(),Monitors:{up:3,down:0,other:0},Herd:{online:2,total:2,active:3}});});
 assert.equal(await p.locator('.commandSkyNext i[data-lit="1"]').count(),3);
 assert.equal(await p.locator('.commandSignalNext').textContent(),'Herd · 3 active requests · city beacons reflect aggregate activity');
 // Simulate time advancing without inventing telemetry: invoke the same existing paint callback.
 await p.evaluate(()=>{const now=Date.now;Date.now=()=>now()+360000;paintAdmin()});
 assert.equal(await p.locator('.commandSkyNext i[data-lit="1"]').count(),0);
 assert.match(await p.locator('.commandSignalNext').textContent(),/snapshot stale/);
 assert.deepEqual(errors,[]);console.log('PASS private '+viewport.width+'x'+viewport.height+' dashboard status/freshness/unknown telemetry, bounded city beacons, controller-friendly viewport');await p.close();
}
const pub=await b.newPage();await pub.goto(pathToFileURL(path.join(base,'public/Elysium/Elysium.html')).href);
assert.equal(await pub.locator('[data-command-next]').count(),0);assert.equal(await pub.locator('.commandSkyNext').count(),0);console.log('PASS public edition has no private UI');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
