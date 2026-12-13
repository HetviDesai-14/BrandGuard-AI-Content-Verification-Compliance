const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const dom={}
const context={document:{querySelector:q=>dom[q]??={value:q==='#product'?'atlas':''},addEventListener(){},querySelectorAll:()=>[]},window:{scrollTo(){}},fetch:(url,opt)=>fetch(process.argv[2]+url,opt),assert}
const src=fs.readFileSync('web/app.js','utf8').replace(/^start\(\).catch.*$/m,'')
vm.runInNewContext(src+`
(async()=>{
 await start()
 assert.match(findings(report),/Unverified figure/)
 body.value=report.rewrite
 await check()
 assert.equal(report.eligible,true)
 const x=await api('submit',payload())
 await api('decide',{id:x.id,decision:'Approved',comment:'Matches report'})
 await tab('history')
 assert.match($('#history').innerHTML,/Approved/)
 await tab('knowledge')
 assert.match($('#knowledge').innerHTML,/Retired/)
 await tab('connections')
 assert.match($('#connections').innerHTML,/Local mode/)
})()`,context).catch(e=>{console.error(e);process.exitCode=1})
