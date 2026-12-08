const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
let calls = [], unmount;
const orm = {call(...args) { return new Promise((resolve,reject)=>calls.push({args,resolve,reject})); }};
const context = {Component:class {},onWillStart:()=>{},onWillUnmount:cb=>unmount=cb,
    useState:value=>value,useService:name=>name==='orm'?orm:{},
    registry:{category:()=>({add:()=>{}})}, Intl, JSON, console};
vm.createContext(context);
const file = path.join(__dirname,'../farolin_sales_dashboard/static/src/dashboard.js');
const source=fs.readFileSync(file,'utf8').replace(/^import .*;\r?\n/gm,'').replace('export class','class');
vm.runInContext(source+'\nglobalThis.Dashboard=FarolinSalesDashboard;',context);
const d = new context.Dashboard();d.setup();
d.state.loading=false;d.state.data={line_count:1};d.state.from='2026-01-01';d.state.to='2026-10-27';
(async()=>{
    const pending=d.analyze();
    await d.analyze();assert.equal(calls.length,1,'duplicate clicks must not duplicate API requests');
    assert.equal(calls[0].args[1],'get_ai_analysis');
    d.invalidateAI();calls[0].resolve({text:'OLD RESULT'});await pending;
    assert.equal(d.state.ai.text,'','old scope response must not overwrite current report');
    const current=d.analyze();calls[1].resolve({text:'CURRENT RESULT'});await current;
    assert.equal(d.state.ai.text,'CURRENT RESULT');
    d.switchMetric();assert.equal(d.state.ai.text,'');
    const failed=d.analyze();calls[2].reject({data:{message:'Provider unavailable'}});await failed;
    assert.equal(d.state.ai.error,'Provider unavailable');assert.equal(d.state.ai.busy,false);
    const gone=d.analyze();unmount();calls[3].resolve({text:'LATE RESULT'});await gone;
    assert.equal(d.state.ai.text,'','unmounted report must not accept late responses');
    console.log('AI lifecycle: duplicate clicks, scope changes, metric changes, error and unmount passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
