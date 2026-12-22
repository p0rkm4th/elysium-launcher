/* Deterministic tests of the measured controller + legacy adapter, no simulated
 * GPU claims. Run: node tests/adaptive-motion.cjs [path to shared or snippet]. */
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const source=fs.readFileSync(process.argv[2]||path.join(__dirname,'../Elysium/glance-palette.js'),'utf8');
const a=source.indexOf('function createElysiumMotionBudget('),b=source.indexOf('\nwindow.ElysiumGlance=',a);
const isolated=source.slice(a,b<0?source.length:b);
assert.ok(a>=0&&isolated.includes('function installPersonalCityBudget'));
let time=0;
const bare=vm.createContext({performance:{now:()=>time}});
vm.runInContext(isolated,bare);
const make=vm.runInContext('createElysiumMotionBudget',bare);
const budget=make(()=>time);
function frame({scene='city',requested='adaptive',cost=2,lag=0,delay=166}={}){
 const s=budget.start(scene,requested);time+=cost;
 if(s)budget.finish(s,delay);
 time+=delay+lag;
 return budget.inspect(scene)?.tier;
}
for(let i=0;i<60;i++)assert.equal(frame(),'adaptive','healthy steady frames stay adaptive');
for(let i=0;i<18;i++)assert.equal(frame({cost:i===1?80:2}),'adaptive','one slow draw is not a sustained regression');
let down=false;
for(let i=0;i<12;i++)down ||= frame({cost:14})==='low';
assert.equal(down,true,'real sustained draw cost reduces quality');
const first=budget.inspect('city');assert.equal(first.tier,'low');assert.ok(first.cost>10);
let recovered=false;
for(let i=0;i<70;i++){if(frame({delay:500})==='adaptive'){recovered=true;break}}
assert.equal(recovered,true,'long healthy streak restores default quality');
assert.equal(budget.inspect('city').tier,'adaptive');
// Timer drift independent of render CPU duration also counts. Ignore the
// intentionally early repaint from a resize when a timer is re-armed.
budget.reset('city');
for(let i=0;i<12;i++)frame({lag:i%2?-80:0});
assert.equal(budget.inspect('city').tier,'adaptive');
for(let i=0;i<16;i++)frame({cost:1,lag:65});
assert.equal(budget.inspect('city').tier,'low');
assert.ok(budget.inspect('city').cost<6);assert.ok(budget.inspect('city').late>45);
assert.equal(frame({requested:'balanced'}),undefined);
assert.equal(budget.inspect('city'),null,'manual full quality clears automatic measurements');
assert.equal(frame({requested:'still'}),undefined);
for(let i=0;i<12;i++)frame({cost:18});
assert.equal(budget.inspect('city').tier,'low');
time+=10000;assert.equal(frame(),'adaptive','suspended preview does not cause a false slow frame');
budget.reset('city');assert.equal(budget.inspect('city'),null);
// Legacy private adapter: a real draw entry queues exactly one completion
// microtask; simulated caller completes draw before flushing that microtask.
let changed=0,observer,callbacks=[],oldCalls=0;
const saver={hidden:false,querySelector:()=>glance},glance={hidden:false};
const data=new Proxy({effects:'adaptive'},{set(o,k,v){if(o[k]!==v)changed++;o[k]=v;return true}});
const media={matches:false,addEventListener(type,cb){this.changed=cb}};
const doc={hidden:false,body:{dataset:data},querySelector(s){return s==='#screen'?saver:s==='#adminSettings'?{}:null},addEventListener(type,cb){this.visibility=cb}};
const legacy=vm.createContext({performance:{now:()=>time},document:doc,prefs:{effects:'adaptive'},matchMedia:()=>media,MutationObserver:class{constructor(fn){observer=fn}observe(){}},queueMicrotask:cb=>callbacks.push(cb),window:{ElysiumGlance:{getLayers(){oldCalls++;return [{}]}}}});
vm.runInContext(isolated+'\nwindow.ElysiumGlance.motionBudget=createElysiumMotionBudget();installPersonalCityBudget();',legacy);
function legacyFrame(cost=2,lag=0){
 const delay=data.effects==='low'?500:166;
 const n=callbacks.length;legacy.window.ElysiumGlance.getLayers();
 if(doc.hidden||saver.hidden||glance.hidden||media.matches||legacy.prefs.effects!=='adaptive')assert.equal(callbacks.length,n,'no sampling microtask when inactive/manual');
 else assert.equal(callbacks.length,n+1);
 time+=cost;for(const cb of callbacks.splice(0))cb();observer();
 time+=delay+lag;
}
for(let i=0;i<20;i++)legacyFrame(15);
assert.equal(data.effects,'low');assert.equal(legacy.prefs.effects,'adaptive');assert.equal(changed,1,'one runtime mutation, no feedback loop');
saver.hidden=true;observer();assert.equal(data.effects,'adaptive');assert.equal(changed,2);
legacyFrame();assert.equal(legacy.window.ElysiumGlance.motionBudget.inspect('private-city'),null);
saver.hidden=false;for(let i=0;i<20;i++)legacyFrame(15);assert.equal(data.effects,'low');
legacy.prefs.effects='balanced';data.effects='balanced';observer();legacyFrame();
assert.equal(data.effects,'balanced','manual selection is never overwritten by restoration');
legacy.prefs.effects='adaptive';data.effects='adaptive';observer();
for(let i=0;i<20;i++)legacyFrame(15);assert.equal(data.effects,'low');
media.matches=true;media.changed();legacyFrame();assert.equal(data.effects,'adaptive');
media.matches=false;doc.hidden=true;doc.visibility();legacyFrame();
assert.equal(legacy.window.ElysiumGlance.motionBudget.inspect('private-city'),null);
assert.ok(oldCalls>0);
console.log('PASS adaptive motion: actual draw cost + requested deadline drift, warmup, hysteresis, manual/off, private adapter restoration, no hidden work or mutation feedback.');
