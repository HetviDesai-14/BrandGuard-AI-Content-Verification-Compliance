const $=q=>document.querySelector(q)
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;')
const body=$('#body'),product=$('#product'),title=$('#title'),dialog=$('dialog')
let data,report,parentId=null,seq=0,timer
const examples={atlas:'Atlas guarantees 100% accuracy and reduces operational costs by 90%.\nAtlas classifies documents in English and German.',orbit:'Orbit achieved 99% accuracy.\nOrbit exports meeting summaries as PDF files.'}
const names={review:['Review studio','Check a draft against approved product evidence before it goes to a reviewer.'],history:['Review history','Open a record to review, request changes or inspect the original evidence. Times are UTC.'],knowledge:['Sources & rules','Only current, approved statements can qualify for review.'],connections:['Integrations','Local checks run without an account. Optional services require configuration.']}
function toast(t){
 if(dialog.open){dialog.querySelector('.error').textContent=t;return}
 clearTimeout(timer);$('#toast').textContent=t
 timer=setTimeout(()=>$('#toast').textContent='',6000)
}
async function api(op,d={}){
 const res=await fetch('/api/'+op,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)})
 const x=await res.json()
 if(!res.ok)throw Error(x.error)
 return x
}
const payload=()=>({product:product.value,title:title.value,body:body.value,parent:parentId})
const tag=(s,type='')=>`<span class="tag ${type}">${esc(s)}</span>`
const reset=()=>{
 seq++;report=null
 $('#count').textContent=body.value.length+' / 4,000 characters'
 $('#previous').textContent=parentId?'Revising #'+parentId.slice(0,8):''
 $('#result').innerHTML='<h2>Findings</h2><div class="empty"><b>✓</b><h3>Ready to check</h3><p class="muted">Each claim will be compared with the selected product’s sources.</p></div>'
 $('#action').innerHTML=$('#advice').innerHTML=''
}
function source(s){
 return `<div class="quote"><div class="source">${esc(s.id)} · ${esc(s.title)} · v${esc(s.version)}</div><p>${esc(s.text)}</p>${s.limit?`<div class="muted">${esc(s.limit)}</div>`:''}</div>`
}
function findings(r){
 const n=r.rows.filter(x=>x.status!=='Supported').length
 return `<div class="flex"><h2>Findings</h2>${tag(r.eligible?'Ready for human review':n+' of '+r.rows.length+' need attention',''+(r.eligible?'':'warn'))}</div>
 ${r.rows.map((x,i)=>`<div class="item"><div class="flex"><small>CLAIM ${i+1}</small>${tag(x.status,x.status==='Supported'?'':'warn')}</div>
 <div class="claim">${esc(x.claim)}</div><p class="muted">${esc(x.reason)}</p>
 ${x.flags.map(id=>`<div class="note">${esc(id)} · ${esc(data.policies.find(f=>f.id===id)?.rule)}</div>`).join('')}
 ${x.source?source(x.source):''}</div>`).join('')}`
}
async function check(){
 const turn=++seq
 const r=await api('screen',payload())
 if(turn!==seq)return
 report=r
 $('#result').innerHTML=findings(r)
 const restricted=r.policy.includes('P2')
 $('#action').innerHTML=`<div class="panel"><div class="flex"><h2>${r.eligible?'Request a human decision':'Review the suggested wording'}</h2>${tag('Local checks','neutral')}</div>
 ${!r.eligible?`<p class="muted">Only matched, approved sentences are included below. Unmatched text is omitted. Read each suggestion before using it.</p><div class="pre">${esc(r.rewrite||'Select a statement from Sources & rules.')}</div>`:''}
 <div class="row">${r.rewrite&&!r.eligible?'<button class="primary" data-op="rewrite">Use wording & recheck</button>':''}
 ${restricted?'<span class="error">Remove restricted content before saving or using AI.</span>':`<button data-op="save" class="${r.eligible?'primary':''}">${r.eligible?'Submit for local review':'Save findings'}</button>
 ${r.eligible&&data.sync?'<button data-op="cloud">Send to review folder</button>':''}
 <button data-op="agent">Ask local AI reviewer</button>`}</div>
 <p class="muted">AI reviewer requires a running Ollama model. The rules above always control review eligibility.</p></div>`
}
function historyPage(){
 $('#history').innerHTML=`<div class="flex"><h2>${data.history.length} recent records</h2><button data-tab="history">Refresh</button></div><br>`+ (data.history.map(x=>`<article class="panel"><div class="flex"><div><div class="eyebrow">${esc(x.product)} · #${x.id.slice(0,8)} ${x.parent?' / revision of #'+x.parent.slice(0,8):''}</div><h2>${esc(x.title)}</h2><small>${esc(x.created)} · ${esc(x.route)}</small></div>${tag(x.status,x.status==='Approved'?'':x.status==='Pending'?'neutral':'warn')}</div><div class="pre">${esc(x.body)}</div>
 ${x.comment?`<div class="quote">Reviewer · ${esc(x.decided)}<br>${esc(x.comment)}</div>`:''}
 <details><summary>Evidence at submission</summary>${findings(x.report)}</details><div class="row">
 ${x.status==='Pending'&&x.route==='Local'?`<button data-decision="Approved" data-id="${x.id}" class="primary">Approve</button><button data-decision="Changes requested" data-id="${x.id}">Request changes</button>`:''}
 ${x.status==='Changes requested'&&!data.history.some(y=>y.parent===x.id)?`<button data-revise="${x.id}">Revise draft</button>`:''}
 <button data-download="${x.id}">Export report</button></div></article>`).join('')||'<div class="panel">No saved drafts yet.</div>')
}
async function tab(v){
 if(v!=='review')data=await api('state')
 for(const s of document.querySelectorAll('main>section'))s.hidden=s.id!==v
 for(const b of document.querySelectorAll('nav button'))b.classList.toggle('active',b.dataset.tab===v)
 $('#heading').innerHTML=`<div class="eyebrow">Editorial workspace &nbsp; / &nbsp; ${esc(data.semantic?'Chroma search':'Local search')}</div><h1>${names[v][0]}</h1><p class="muted">${names[v][1]}</p>`
 if(v==='history')historyPage()
 if(v==='knowledge')$('#knowledge').innerHTML=`<div class="columns"><div class="panel"><h2>Brand policies</h2>${data.policies.map(f=>`<div class="item"><b>${esc(f.id)} · ${esc(f.title)}</b><p>${esc(f.rule)}</p></div>`).join('')}</div><div>${Object.values(data.products).map(p=>`<div class="panel"><h2>${esc(p.name)}</h2>${p.facts.map(f=>f.status==='approved'?source(f):`<p class="note">Retired · ${esc(f.text)}</p>`).join('')}</div>`).join('')}</div></div>`
 if(v==='connections')$('#connections').innerHTML=`<div class="columns"><div class="panel"><h2>Microsoft 365</h2><p class="muted">${data.sync?'Exchange folder configured. Verify cloud flow history separately.':'Local mode. See microsoft/SETUP.md to connect the agent and approval flows.'}</p><p class="error">${esc(data.error)}</p><button data-tab="connections">Refresh</button>${data.logs.map(x=>`<div class="item">${esc(x.name)}<br>${esc(x.result)}</div>`).join('')}</div><div class="panel"><h2>Local AI reviewer</h2><p>Start Ollama with a tool-capable model. Run a check, then choose “Ask local AI reviewer” to see the model’s evidence lookups.</p><div class="item"><h3>Semantic retrieval</h3><p>${data.semantic?'Chroma requested':'Optional Chroma search is off'}. See the README for setup.</p></div></div></div>`
 window.scrollTo(0,0)
}
function sample(){
 product.disabled=false;parentId=null;body.value=examples[product.value]||'';title.value='Product launch · LinkedIn';reset()
}
body.oninput=reset;title.oninput=reset;product.onchange=reset
document.addEventListener('click',async ev=>{
 const b=ev.target.closest('button')
 if(!b)return
 const d=b.dataset
 b.disabled=true
 try{
 if(d.tab)await tab(d.tab)
 if(b.id==='sample'){sample();await check()}
 if(b.id==='clear'){parentId=null;product.disabled=false;body.value='';title.value='';reset()}
 if(b.id==='check')await check()
 if(d.op==='rewrite'){body.value=report.rewrite;reset();await check()}
 if(d.op==='save'||d.op==='cloud'){
   await api('submit',{...payload(),cloud:d.op==='cloud'})
   parentId=null;product.disabled=false;reset();await tab('history')
 }
 if(d.op==='agent'){
   const t=seq;b.textContent='Reviewing…'
   const a=await api('agent',payload())
   if(t===seq)$('#advice').innerHTML=`<div class="panel"><h2>AI reviewer · advisory</h2><p class="pre">${esc(a.text)}</p><small>${a.trace.map(c=>esc(c.tool+' → '+c.sources.join(', '))).join(' · ')}</small></div>`
 }
 if(d.decision){
   dialog.innerHTML=`<h2>${esc(d.decision)}</h2><label>Reviewer comment<textarea maxlength="650" id="comment" rows="3"></textarea></label><div class="error"></div><div class="row"><button id="confirm" data-id="${d.id}" data-result="${d.decision}" class="primary">Record decision</button><button id="cancel">Cancel</button></div>`
   dialog.showModal()
 }
 if(b.id==='cancel')dialog.close()
 if(b.id==='confirm'){
   await api('decide',{id:d.id,decision:d.result,comment:$('#comment').value})
   dialog.close();await tab('history')
 }
 if(d.revise){
   const x=data.history.find(y=>y.id===d.revise)
   product.value=x.product;product.disabled=true;parentId=x.id;title.value=x.title;body.value=x.body
   reset();await tab('review');await check()
 }
 if(d.download){
   const x=data.history.find(y=>y.id===d.download)
   const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(x,null,2)],{type:'application/json'}));a.download='review-'+x.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
 }
 }catch(err){toast(err.message)}finally{b.disabled=false;if(d.op==='agent')b.textContent='Ask local AI reviewer'}
})
async function start(){
 data=await api('state')
 product.innerHTML=Object.entries(data.products).map(([k,p])=>`<option value="${esc(k)}">${esc(p.name)}</option>`).join('')
 await tab('review');sample();await check()
}
start().catch(e=>toast(e.message))
