const fs=require('fs'),vm=require('vm'),assert=require('assert');
let src=fs.readFileSync('farolin_sales_dashboard/static/src/expiry.js','utf8').replace(/^import .*$/gm,'').replace('export class','class').replace(/registry.category\('actions'\).add\([^;]+;/,'');
let dispose; const queue=[];const orm={call:()=>new Promise((resolve,reject)=>queue.push({resolve,reject}))};
const ctx={Component:class{},onWillStart:()=>{},onWillUnmount:fn=>dispose=fn,useState:x=>x,useService:()=>orm,Intl,console};
vm.createContext(ctx);vm.runInContext(src+'\nthis.Report=FarolinExpiry;',ctx);const r=new ctx.Report();r.setup();r.state.data={total:1};
(async()=>{let first=r.analyze();r.analyze();assert.equal(queue.length,1);r.state.selected={status:['urgent']};let load=r.load();queue.shift().resolve({text:'STALE'});await first;assert.equal(r.state.aiText,'');queue.shift().resolve({total:1,offset:0,rows:[]});await load;
let second=r.analyze();queue.shift().resolve({text:'Fresh'});await second;assert.equal(r.state.aiText,'Fresh');let pending=r.analyze();dispose();queue.shift().resolve({text:'After unmount'});await pending;assert.equal(r.state.aiText,'');console.log('Expiry AI lifecycle: duplicate prevention, filter invalidation, current result and unmount passed');})().catch(e=>{console.error(e);process.exitCode=1});
