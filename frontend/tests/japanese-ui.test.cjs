const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {JSDOM}=require('jsdom');
const root=path.resolve(__dirname,'..');
const projectId='11111111-1111-4111-8111-111111111111';
const taskId='22222222-2222-4222-8222-222222222222';
async function setup(t){
 const dom=new JSDOM(fs.readFileSync(path.join(root,'index.html'),'utf8'),{url:'http://127.0.0.1:8000/#/settings',runScripts:'outside-only',pretendToBeVisual:true});
 t.after(()=>dom.window.close());const w=dom.window,calls=[];
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};w.HTMLDialogElement.prototype.close=function(){this.open=false;};
 w.sessionStorage.setItem('ai-project-os.session','fixture-token');w.localStorage.setItem('ai-project-os.project',projectId);
 w.fetch=async(url,opts={})=>{calls.push({url,opts});const body=url==='/api/v1/projects?limit=200'?{items:[{id:projectId,name:'Project ACTIVE 原文'}]}:url==='/health'?{}:url.includes('/tasks?')?{items:[]}:[];return{ok:true,status:200,json:async()=>body};};
 const context=dom.getInternalVMContext();vm.runInContext(fs.readFileSync(path.join(root,'app.js'),'utf8'),context);
 await new Promise(r=>setTimeout(r,25));return{w,calls,evaluate:code=>vm.runInContext(code,context)};
}
test('all navigation labels are Japanese while routes and typed enum values stay exact',async t=>{
 const ui=await setup(t),links=[...ui.w.document.querySelectorAll('nav a')];
 assert.deepEqual(links.map(a=>a.textContent.trim()),['ホーム','作業ボード','概要','今日の作業','作業再開','プロジェクト','目標','タスク','決定','参考情報','受信箱・メモ','成果物','活動履歴','AIに渡す情報の確認','承認 0','バックアップ']);
 assert.equal(links.find(a=>a.dataset.view==='decisions').getAttribute('href'),'#/decisions');
 for(const [view,value,label] of [['tasks','TODO','次にやる'],['decisions','ACTIVE','確定済み'],['notes','INBOX','未整理'],['contexts','RESEARCH','調査'],['activity','AI_AGENT','AI']]){
  ui.evaluate(`state.view=${JSON.stringify(view)};state.filter='';`);const host=ui.w.document.createElement('div');host.innerHTML=ui.evaluate(`filterOptions(${JSON.stringify(view)})`);
  assert.equal(host.querySelector(`option[value="${value}"]`).textContent,label);
 }
 assert.equal(ui.evaluate("uiLabel('PENDING','approvals')"),'承認待ち');assert.equal(ui.evaluate("uiLabel('PENDING','ownerReview')"),'未判断');
});
test('all editors show Japanese labels without translating English names or option values',async t=>{
 const ui=await setup(t);
 for(const [view,field,label] of [['projects','name','プロジェクト名'],['goals','title','目標名'],['tasks','title','タスク名'],['decisions','title','決定名'],['contexts','type','参考情報の種別'],['notes','title','タイトル（任意）'],['artifacts','file','ファイル']]){
  ui.evaluate(`state.view=${JSON.stringify(view)}`);await ui.evaluate(`editor(${JSON.stringify(view)})`);
  assert.equal(ui.w.document.querySelector(`label[for="field-${field}"]`).textContent,label);
 }
 await ui.evaluate(`editor('tasks',{id:'${taskId}',title:'English Task ACTIVE',description:'Original Goal',status:'IN_PROGRESS',priority:100,revision:7})`);
 assert.equal(ui.w.document.getElementById('field-title').value,'English Task ACTIVE');
 assert.equal(ui.w.document.getElementById('field-status').value,'IN_PROGRESS');
 assert.equal(ui.w.document.querySelector('#field-status option:checked').textContent,'進行中');
});
test('task editor sends original keys, enum and free text, never translated payload',async t=>{
 const ui=await setup(t);ui.evaluate("state.view='tasks'");
 await ui.evaluate(`editor('tasks',{id:'${taskId}',title:'English Task ACTIVE',description:'Original Goal',status:'IN_PROGRESS',priority:100,revision:7})`);
 ui.w.document.getElementById('field-title').value='Edited English Task ACTIVE';
 ui.w.document.getElementById('field-description').value='Original Goal amended';
 ui.w.document.getElementById('field-priority').value='101';
 ui.w.document.getElementById('field-status').value='BLOCKED';
 const form=ui.w.document.getElementById('editor-form');await form.onsubmit({preventDefault(){}});
 ui.evaluate("taskBlockChoice(taskUI.active,'clear')");await form.onsubmit({preventDefault(){}});
 const sent=ui.calls.find(c=>c.opts.method==='PATCH');assert.equal(sent.url,'/api/v1/tasks/'+taskId);
 assert.deepEqual(JSON.parse(sent.opts.body),{title:'Edited English Task ACTIVE',description:'Original Goal amended',priority:101,status:'BLOCKED',block_reason:null,expected_revision:7});
});
test('typed metadata is localized, user and arbitrary AI objects remain original and escaped',async t=>{
 const ui=await setup(t);
 const html=ui.evaluate(`readValue({title:'ACTIVE Task',proposal:{status:'ACTIVE',custom_key:'English'},operation:'TASK_UPDATE'})`);
 assert.ok(html.includes('ACTIVE Task'));assert.ok(html.includes('custom_key'));assert.ok(html.includes('English'));assert.ok(html.includes('ACTIVE'));assert.ok(html.includes('タスク：更新'));
 const raw=ui.evaluate(`readValue('<img src=x onerror=alert(1)>')`);assert.ok(raw.includes('&lt;img'));assert.ok(!raw.includes('<img'));
 for(const [value,expected] of [['text match','検索語に一致'],['candidate','候補'],['decision status: ACTIVE','決定の状態：確定済み'],['task status: TODO','タスクの状態：次にやる']])assert.equal(ui.evaluate(`uiSelectionReason(${JSON.stringify(value)})`),expected);
 const compared=ui.evaluate("(()=>{const original={decision:'ACCEPTED',modified:'Original ACTIVE Task'};const rendered=readComparison(original,'review');return {rendered,original:JSON.stringify(original)};})()");
 assert.ok(compared.rendered.includes('採用済み'));assert.ok(compared.rendered.includes('Original ACTIVE Task'));assert.equal(compared.original,JSON.stringify({decision:'ACCEPTED',modified:'Original ACTIVE Task'}));
 assert.ok(ui.evaluate("readComparison({state:'SELECTED'},'today')").includes('今日の対象'));
});
test('HTTP errors show Japanese safe guidance and request ID without raw server message',async t=>{
 const ui=await setup(t);
 for(const status of [401,403,404,409,413,421,422,500]){
  ui.w.fetch=async()=>({ok:false,status,json:async()=>({error:{message:'SECRET SQL /private/path',code:'INTERNAL_ERROR',request_id:'jp-'+status}})});
  try{await ui.evaluate("request('/test')");assert.fail('must fail');}catch(error){assert.equal(error.httpStatus,status);assert.match(error.message,/[ぁ-んァ-ヶ一-龯]/);assert.ok(error.message.includes('jp-'+status));assert.ok(!error.message.includes('SECRET'));ui.evaluate(`toast(${JSON.stringify(error.message)},true)`);assert.ok(ui.w.document.getElementById('toast').textContent.includes('照会ID: jp-'+status));assert.ok(!ui.w.document.getElementById('toast').textContent.includes('Request ID'));}
 }
});
test('overview collections keep decision and approval status meanings distinct from task progress',async t=>{
 const ui=await setup(t);ui.evaluate("state.view='dashboard'");
 assert.ok(ui.evaluate("readCollection('最近の決定',{items:[{status:'ACTIVE'}]},'decisions')").includes('確定済み'));
 assert.ok(ui.evaluate("readCollection('承認待ち',{items:[{status:'PENDING'}]},'approvals')").includes('承認待ち'));
 assert.ok(ui.evaluate("readCollection('現在の目標',{items:[{status:'ACTIVE'}]},'goals')").includes('進行中'));
});
test('approval review describes execution, actual before/after statuses and original request',async t=>{
 const ui=await setup(t);ui.evaluate("state.view='approvals';state.approvalBusy=false;main.innerHTML='<aside id=approval-detail></aside>'");
 ui.w.fetch=async()=>({ok:true,status:200,json:async()=>({id:taskId,title:'English Decision',decision:'Original text',status:'DRAFT'})});
 await ui.evaluate(`approvalDetail({id:'${taskId}',decision_id:'${taskId}',operation:'ACTIVATE',status:'PENDING',requested_by:'Original AI',reason:'English reason'})`);
 const text=ui.w.document.getElementById('approval-detail').textContent;
 for(const expected of ['承認内容の確認','承認して実行','却下','変更前','変更後','下書き','確定済み','Original AI','English reason'])assert.ok(text.includes(expected),expected);
 assert.ok(!text.includes('>ACTIVE<'));assert.equal(ui.w.document.querySelector('[data-action=approval-approve]').dataset.id,taskId);
});
test('artifact download authenticates both routes and preserves existing filename and blob handling',async t=>{
 const ui=await setup(t),saved=[],blobs=[];const blob={fixture:'binary-content'};
 ui.w.URL.createObjectURL=value=>{blobs.push(value);return 'blob:fixture-download';};ui.w.URL.revokeObjectURL=()=>{};
 ui.w.HTMLAnchorElement.prototype.click=function(){saved.push({href:this.href,name:this.download});};
 ui.evaluate("state.versions=[{version:2,file_name:'過去版-original.bin'}]");
 ui.w.fetch=async(url,opts)=>{ui.calls.push({url,opts});return{ok:true,status:200,blob:async()=>blob};};
 for(const version of [null,2])await ui.evaluate(`download({id:'${taskId}',name:'成果物-original.bin',current_version:3},${version})`);
 const requests=ui.calls.filter(c=>c.url.endsWith('/download'));
 assert.deepEqual(requests.map(c=>c.url),['/api/v1/artifacts/'+taskId+'/download','/api/v1/artifacts/'+taskId+'/versions/2/download']);
 for(const c of requests){assert.equal(c.opts.headers.Authorization,'Bearer fixture-token');assert.ok(!c.url.includes('fixture-token'));assert.equal(c.opts.body,undefined);}
 assert.deepEqual(saved.map(x=>x.name),['成果物-original.bin','過去版-original.bin']);assert.ok(blobs.every(x=>x===blob));
 assert.ok(!ui.w.document.body.innerHTML.includes('fixture-token'));assert.ok(!ui.w.location.href.includes('fixture-token'));
});
test('missing or invalid artifact credentials fail closed with safe Japanese message and request ID',async t=>{
 const ui=await setup(t);let blobReads=0;
 ui.w.fetch=async(url,opts)=>{ui.calls.push({url,opts});return{ok:false,status:401,json:async()=>({error:{code:'UNAUTHORIZED',message:'SECRET bearer /private',request_id:'download-denied'}}),blob:async()=>{blobReads++;}};};
 for(const token of ['', 'old-token']){
  ui.w.sessionStorage.setItem('ai-project-os.session',token);
  await assert.rejects(ui.evaluate(`download({id:'${taskId}',name:'original.bin'})`),error=>error.message.includes('download-denied')&&!error.message.includes('SECRET'));
  const call=ui.calls.at(-1);assert.equal(call.opts.headers.Authorization,token?'Bearer old-token':undefined);assert.ok(!call.url.includes(token||'old-token'));
 }
 assert.equal(blobReads,0);
});

test('timestamps use readable Japanese with explicit timezone and preserve raw contracts',async t=>{
 const ui=await setup(t),raw='2026-10-21T01:23:28.165000+00:00';
 assert.equal(ui.evaluate(`date('${raw}','Asia/Tokyo')`),'2026年10月21日 10:23:28（日本時間）');
 assert.equal(ui.evaluate("date('2026-10-20T23:30:00Z','Asia/Tokyo')"),'2026年10月21日 08:30:00（日本時間）');
 assert.equal(ui.evaluate("date('2026-10-21T10:23:28.165+09:00','Asia/Tokyo')"),ui.evaluate(`date('${raw}','Asia/Tokyo')`));
 assert.equal(ui.evaluate("stepTime('2026-10-21T01:23:28Z','America/New_York')"),'2026年10月20日 21:23:28（America/New_York）');
 assert.equal(ui.evaluate("calendarDate('2026-10-21')"),'2026年10月21日');
 assert.equal(ui.evaluate('date(null)'),'—');assert.ok(ui.evaluate("date('bad-date')").includes('日時を表示できません'));
 const result=ui.evaluate(`(()=>{const original={due_at:'${raw}',expected_task_updated_at:'${raw}',text:'${raw}',proposal:{created_at:'${raw}'}};return {html:readValue(original),raw:JSON.stringify(original)};})()`);
 assert.ok(result.html.includes('年10月21日'));assert.ok(result.html.includes(raw));
 assert.equal(JSON.parse(result.raw).expected_task_updated_at,raw);
 const host=ui.w.document.createElement('div');host.innerHTML=result.html;
 const entries=[...host.querySelectorAll(':scope > dl > dt')];
 assert.equal(entries.find(e=>e.textContent==='内容').nextElementSibling.textContent,raw);
 assert.ok(entries.find(e=>e.textContent==='提案内容').nextElementSibling.textContent.includes(raw));
 assert.ok(!entries.find(e=>e.textContent==='期限').nextElementSibling.textContent.includes(raw));
});
