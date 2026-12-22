const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
(async()=>{
 let replies=[],calls=0;
 const sandbox={chrome:{runtime:{sendMessage:async()=>{calls++;const r=replies.shift();if(r instanceof Error)throw r;return r}}},setTimeout:(f)=>{f()}};
 vm.createContext(sandbox);vm.runInContext(fs.readFileSync(path.join(__dirname,'../Elysium/Results/history-view.js'),'utf8')+'\nglobalThis.request=HistoryView.request;',sandbox);
 replies=[new Error('The message port closed before a response was received.'),{ok:true,events:[]}];
 assert.equal((await sandbox.request('history:read')).ok,true);assert.equal(calls,2);
 calls=0;replies=[new Error('Extension context invalidated.')];
 assert.equal((await sandbox.request('history:read')).code,'invalidated');assert.equal(calls,1);
 calls=0;replies=[new Error('The message port closed before a response was received.'),{ok:true}];
 assert.equal((await sandbox.request('history:erase',{all:true})).code,'offline');assert.equal(calls,1);
 console.log('PASS helper transient read retry, invalidated context and no mutation replay');
})().catch(e=>{console.error(e);process.exit(1)});
