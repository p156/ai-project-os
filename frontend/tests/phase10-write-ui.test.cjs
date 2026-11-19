const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {JSDOM}=require('jsdom');
const root=path.resolve(__dirname,'..');
const p='11111111-1111-4111-8111-111111111111',q='22222222-2222-4222-8222-222222222222',sid='33333333-3333-4333-8333-333333333333',tid='44444444-4444-4444-8444-444444444444';
const instant='2026-10-16T00:00:00+00:00',rev='v1:sha256:'+'a'.repeat(64),special=` <&'"/#?[]:日本語 `;
const task=(more={})=>({id:tid,project_id:p,title:'Task fixture',status:'BLOCKED',priority:1,updated_at:instant,due_at:instant,completed_at:null,blocked:true,stale:true,reference_state:'FOUND',...more});
const selection=(more={})=>({task_id:tid,state:'SELECTED',revision:1,updated_at:instant,task:task(),...more});
const today=(more={})=>({plan_date:'2026-10-16',timezone:'Asia/Tokyo',snapshot_at:instant,limit:20,truncated:false,candidates:[{task:task(),reason:'OVERDUE'}],saved:[],...more});
const action=(more={})=>({action_id:special,kind:'TASK',proposal:'Original <img src=x onerror=alert(1)> https://evil.invalid',owner_decision:'PENDING',owner_modified_value:null,decision_history:[],...more});
const review=(more={})=>({session:{id:sid,actor_type:'AI_AGENT',status:'FAILED',purpose:'Fixture'},snapshot_at:instant,handoff_revision:rev,limit:20,proposed_actions:[action()],next_action:'<script>bad()</script>',...more});
const overview=()=>({generated_at:instant,pending_approvals:{items:[],limit:20},decision_drafts:{items:[],limit:20}});
const response=(body,status=200)=>({ok:status<400,status,json:async()=>body});
const tick=()=>new Promise(r=>setTimeout(r,20));
async function setup(t,kind='today',handler){
 const dom=new JSDOM(fs.readFileSync(path.join(root,'index.html'),'utf8'),{url:'http://127.0.0.1:8000/#/'+(kind==='today'?'today':'ownerReview?session_id='+sid),runScripts:'outside-only',pretendToBeVisual:true});
 const w=dom.window;t.after(()=>w.close());w.localStorage.setItem('ai-project-os.project',p);w.sessionStorage.setItem('ai-project-os.session','fixture-token');
 w.confirm=()=>true;w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};w.HTMLDialogElement.prototype.close=function(){this.open=false;};
 const calls=[];w.fetch=async(url,opts={})=>{calls.push({url,opts});if(url==='/health')return response({});if(url==='/api/v1/projects?limit=200')return response({items:[{id:p,name:'Fixture'},{id:q,name:'Other'}]});if(url==='/api/v1/approvals')return response([]);if(url.endsWith('/overview'))return response(overview());return handler?handler(url,opts):response(kind==='today'?today():review());};
 const context=dom.getInternalVMContext();vm.runInContext(fs.readFileSync(path.join(root,'app.js'),'utf8'),context);const evaluate=code=>vm.runInContext(code,context);
 await tick();evaluate(`Date = class extends Date { constructor(...args){super(...(args.length?args:['2026-10-16T03:00:00Z']))} }`);await evaluate(kind==='today'?'todayPage()':'ownerReviewPage()');
 return {w,calls,evaluate,text:()=>w.document.getElementById('main').textContent,click:async selector=>{w.document.querySelector(selector).click();await tick();},change:(selector,value)=>{const el=w.document.querySelector(selector);el.value=value;el.dispatchEvent(new w.Event('change',{bubbles:true}));},input:(selector,value)=>{const el=w.document.querySelector(selector);el.value=value;el.dispatchEvent(new w.Event('input',{bubbles:true}));}};
}
test('Today displays independent candidates/saved, source clocks, blocked and stale without sorting',async t=>{
 const ui=await setup(t,'today',()=>response(today({saved:[selection({task:task({id:tid,title:'Outside candidate'})})],candidates:[{task:task({id:q,title:'First'}),reason:'OPEN'},{task:task({id:sid,title:'Second'}),reason:'DUE_TODAY'}],truncated:true})));
 for(const text of ['Outside candidate','待ち・詰まり','168時間','今日の作業の取得時刻','概要の取得時刻','2','枠は回復しません','表示上限'])assert.ok(ui.text().includes(text),text);
 assert.ok(ui.text().indexOf('First')<ui.text().indexOf('Second'));assert.equal(ui.w.document.querySelectorAll('[data-row]').length,3);
});
test('Today exact PUT fields, numeric revision0 and unmodified Task timestamp; no Task write',async t=>{
 const ui=await setup(t,'today',(url,opts)=>opts.method?response({selection:selection(),revision:1,changed:true}):response(today()));
 await ui.click('[data-action="step-today-save"]');const writes=ui.calls.filter(c=>c.opts.method);assert.equal(writes.length,1);
 assert.deepEqual(JSON.parse(writes[0].opts.body),{timezone:'Asia/Tokyo',state:'SELECTED',expected_revision:0,expected_task_updated_at:instant});
 assert.match(writes[0].url,/\/today\/2026-10-16\/tasks\//);assert.match(ui.text(),/保存を確認/);
});
test('Today saved states, terminal removal and twentieth-slot nonrecovery',async t=>{
 for(const status of ['COMPLETED','CANCELLED']){const ui=await setup(t,'today',()=>response(today({saved:[selection({task:task({status,blocked:false})})]})));assert.deepEqual([...ui.w.document.querySelectorAll('[data-step-state] option')].map(o=>o.value),['REMOVED']);}
 const saved=Array.from({length:20},(_,i)=>selection({task_id:'saved-'+i,task:task({id:'saved-'+i}),state:'REMOVED'}));const ui=await setup(t,'today',()=>response(today({saved})));
 assert.equal(ui.w.document.querySelectorAll('[data-row]').length,21);assert.equal(ui.w.document.querySelectorAll('[data-action="step-today-save"]')[20].disabled,true);
});
test('Timezone cancel keeps draft and plan; accept clears old target query and drafts',async t=>{
 const ui=await setup(t,'today',()=>response(today({saved:[selection()]})));ui.change('[data-step-state]','HELD');
 ui.w.confirm=()=>false;ui.w.document.getElementById('step-timezone').value='America/New_York';await ui.click('[data-action="step-timezone"]');assert.equal(ui.evaluate('stepUI.timezone'),'Asia/Tokyo');assert.equal(ui.evaluate('stepUI.drafts.size'),1);
 ui.w.confirm=()=>true;await ui.click('[data-action="step-timezone"]');assert.equal(ui.evaluate('stepUI.timezone'),'America/New_York');assert.equal(ui.evaluate('stepUI.drafts.size'),0);assert.ok(ui.calls.some(c=>c.url.includes('timezone=America%2FNew_York')));
});
test('Client rollover blocks PUT and offers new day without automatic write',async t=>{
 const ui=await setup(t);ui.evaluate(`Date = class extends Date { constructor(...args){super(...(args.length?args:['2026-10-17T03:00:00Z']))} }`);await ui.click('[data-action="step-today-save"]');assert.equal(ui.calls.filter(c=>c.opts.method).length,0);assert.match(ui.text(),/日付が変わりました/);
});
test('Server 409 preserves selected draft, freezes writes and GET recheck precedes any retry',async t=>{
 let writing=false;const ui=await setup(t,'today',(url,opts)=>opts.method?(writing=true,response({error:{code:'CONFLICT',message:'SQL private',request_id:'safe'}},409)):response(today({saved:[selection({revision:writing?2:1})]})));
 ui.change('[data-step-state]','HELD');await ui.click('[data-action="step-today-save"]');assert.match(ui.text(),/HTTP 409/);assert.ok(!ui.text().includes('SQL private'));assert.equal(ui.evaluate('stepUI.drafts.size'),1);
 assert.equal(ui.w.document.querySelector('[data-action="step-today-save"]').disabled,true);await ui.click('[data-action="step-refresh"]');assert.match(ui.text(),/送信予定値/);assert.match(ui.text(),/版 2/);assert.equal(ui.calls.filter(c=>c.opts.method).length,1);
});
test('Read errors and missing sources are errors, never false empty success',async t=>{
 for(const status of [400,401,403,404,409,411,413,421,422,500]){const ui=await setup(t,'today',()=>response({error:{code:'HOSTILE',message:'SQL token path raw-json',request_id:'safe-id'}},status));assert.match(ui.text(),new RegExp('HTTP '+status));assert.ok(!ui.text().includes('SQL token'));assert.equal(ui.w.document.querySelectorAll('[data-action="step-today-save"]').length,0);}
});
test('All four AI session states remain reviewable; final decisions have no write form',async t=>{
 for(const status of ['ACTIVE','COMPLETED','FAILED','ABANDONED']){const ui=await setup(t,'review',()=>response(review({session:{id:sid,actor_type:'AI_AGENT',status},proposed_actions:[action(),action({action_id:'final',owner_decision:'ACCEPTED'})]})));assert.match(ui.text(),new RegExp(({ACTIVE:'進行中',COMPLETED:'完了',FAILED:'失敗',ABANDONED:'中断'})[status]));assert.equal(ui.w.document.querySelectorAll('[data-action="step-review-confirm"]').length,1);assert.match(ui.text(),/確定済み/);}
});
test('Special action IDs escape in DOM and go only in exact POST body, not URL',async t=>{
 const ui=await setup(t,'review',(url,opts)=>opts.method?response({action:action({owner_decision:'ACCEPTED'}),handoff_revision:rev,changed:true}):response(review()));
 assert.equal(ui.w.document.querySelectorAll('#main img,#main script,#main a[href*="evil"]').length,0);
 await ui.click('[data-action="step-review-confirm"]');assert.equal(ui.w.document.activeElement.id,'step-confirm-cancel');assert.ok(ui.w.document.getElementById('step-confirm-values').textContent.includes(special));
 ui.w.document.getElementById('step-confirm-form').dispatchEvent(new ui.w.Event('submit',{bubbles:true,cancelable:true}));await tick();
 const writes=ui.calls.filter(c=>c.opts.method);assert.equal(writes.length,1);assert.deepEqual(JSON.parse(writes[0].opts.body),{action_id:special,decision:'ACCEPTED',expected_handoff_revision:rev});assert.ok(writes[0].url.endsWith('/owner-decisions'));assert.equal(ui.evaluate('stepUI.drafts.size'),0);
});
test('MODIFIED preserves original whitespace and counts codepoints including emoji',async t=>{
 const ui=await setup(t,'review');ui.change('[data-step-decision]','MODIFIED');ui.input('[data-step-modified]','😀'.repeat(1000));await ui.click('[data-action="step-review-confirm"]');assert.equal(ui.w.document.getElementById('step-confirm').open,true);await ui.click('#step-confirm-cancel');
 ui.input('[data-step-modified]','😀'.repeat(1001));await ui.click('[data-action="step-review-confirm"]');assert.equal(ui.w.document.getElementById('step-confirm').open,false);assert.equal(ui.w.document.querySelector('[data-step-modified]').getAttribute('aria-invalid'),'true');
 for(const value of ['','   ','\n\t']){ui.input('[data-step-modified]',value);await ui.click('[data-action="step-review-confirm"]');assert.equal(ui.w.document.getElementById('step-confirm').open,false);}
 ui.input('[data-step-modified]','  correction\n ');await ui.click('[data-action="step-review-confirm"]');assert.equal(ui.evaluate('stepUI.confirmation.payload.modified_value'),'  correction\n ');
});
test('Cancel dialog restores focus and has no side effect; nonMODIFIED omits text',async t=>{
 const ui=await setup(t,'review');ui.change('[data-step-decision]','MODIFIED');ui.input('[data-step-modified]','draft');ui.change('[data-step-decision]','REJECTED');await ui.click('[data-action="step-review-confirm"]');assert.equal(ui.evaluate("Object.hasOwn(stepUI.confirmation.payload,'modified_value')"),false);await ui.click('#step-confirm-cancel');assert.equal(ui.w.document.activeElement.dataset.action,'step-review-confirm');assert.equal(ui.calls.filter(c=>c.opts.method).length,0);
});
test('Double-submit is synchronous guarded; shared Handoff revision updated for next action',async t=>{
 let finish;const ui=await setup(t,'review',(url,opts)=>opts.method?new Promise(r=>finish=r):response(review({proposed_actions:[action(),action({action_id:'second'})]})));
 await ui.click('[data-action="step-review-confirm"]');const form=ui.w.document.getElementById('step-confirm-form');for(let i=0;i<2;i++)form.dispatchEvent(new ui.w.Event('submit',{cancelable:true}));assert.equal(ui.calls.filter(c=>c.opts.method).length,1);assert.ok([...ui.w.document.querySelectorAll('[data-action="step-review-confirm"]')].every(el=>el.disabled));
 finish(response({action:action({owner_decision:'ACCEPTED'}),handoff_revision:'new-rev',changed:true}));await tick();await ui.click('[data-action="step-review-confirm"]');assert.equal(ui.evaluate('stepUI.confirmation.payload.expected_handoff_revision'),'new-rev');
});
test('Unknown outcome survives route return, forces GET and never auto-resends',async t=>{
 const ui=await setup(t,'today',(url,opts)=>{if(opts.method)throw Error('private');return response(today());});await ui.click('[data-action="step-today-save"]');assert.match(ui.text(),/結果不明/);assert.equal(ui.w.document.querySelector('[data-action="step-today-save"]').disabled,true);await ui.evaluate('todayPage()');assert.equal(ui.w.document.querySelector('[data-action="step-today-save"]').disabled,true);await ui.click('[data-action="step-refresh"]');assert.equal(ui.calls.filter(c=>c.opts.method).length,1);assert.match(ui.text(),/送信予定値/);
});
test('Unreadable HTTP200 mutation remains unknown and cannot be blindly retried',async t=>{
 const ui=await setup(t,'today',(url,opts)=>response(opts.method?{}:today()));await ui.click('[data-action="step-today-save"]');assert.match(ui.text(),/結果不明/);assert.equal(ui.evaluate('stepUI.operations.size'),1);
});
test('Mutation success/error from old project/route/refresh/Restore never paints or steals focus',async t=>{
 for(const failed of [false,true])for(const change of ['project','route','refresh','restore']){
  let finish;const ui=await setup(t,'today',(url,opts)=>opts.method?new Promise(r=>finish=r):response(today()));const saving=ui.evaluate("stepAction('step-today-save',document.querySelector('[data-action=step-today-save]'))");
  if(change==='project')ui.evaluate(`state.projectId='${q}'`);if(change==='route')ui.w.history.replaceState(null,'','#/tasks');if(change==='refresh')ui.evaluate('beginViewRead()');if(change==='restore')ui.evaluate('state.restoreBusy=true');ui.evaluate("main.innerHTML='<h1>CURRENT</h1>'");ui.w.document.getElementById('project-select').focus();
  finish(response(failed?{error:{message:'obsolete',request_id:'old'}}:{selection:selection(),revision:1,changed:true},failed?500:200));await saving;assert.equal(ui.text(),'CURRENT');assert.equal(ui.w.document.activeElement.id,'project-select');
 }
});
test('Old GET success/error cannot paint after same-route return or steal focus',async t=>{
 for(const failed of [false,true]){const ui=await setup(t);let finish;ui.w.fetch=async()=>new Promise(r=>finish=r);const read=ui.evaluate('todayPage()');ui.evaluate('beginViewRead()');ui.w.document.getElementById('project-select').focus();const expected=ui.text();finish(response(failed?{error:{message:'OLD'}}:today({candidates:[]}),failed?500:200));await read;assert.equal(ui.text(),expected);assert.equal(ui.w.document.activeElement.id,'project-select');}
});
test('Restore closes review and blocks pending confirmation, error messages stay private',async t=>{
 const ui=await setup(t,'review');await ui.click('[data-action="step-review-confirm"]');ui.evaluate('state.restoreBlock={restart_required:true};restoreBlocking()');assert.equal(ui.w.document.getElementById('step-confirm').open,false);ui.w.document.getElementById('step-confirm-form').dispatchEvent(new ui.w.Event('submit',{cancelable:true}));await tick();assert.equal(ui.calls.filter(c=>c.opts.method).length,0);assert.match(ui.text(),/再起動が必要です/);
});
test('Dirty project and hash navigation cancel retain input, accepted switch removes session',async t=>{
 const ui=await setup(t,'review');ui.change('[data-step-decision]','MODIFIED');ui.input('[data-step-modified]','unsaved');ui.w.confirm=()=>false;
 const select=ui.w.document.getElementById('project-select');select.value=q;select.dispatchEvent(new ui.w.Event('change'));assert.equal(select.value,p);assert.equal(ui.evaluate('state.projectId'),p);
 ui.w.location.hash='#/today';await tick();assert.ok(ui.w.location.hash.startsWith('#/ownerReview'));assert.equal(ui.w.document.querySelector('[data-step-modified]').value,'unsaved');
 ui.w.confirm=()=>true;select.value=q;select.dispatchEvent(new ui.w.Event('change'));await tick();assert.equal(ui.w.location.hash,'#/resume');assert.equal(ui.evaluate('stepUI.drafts.size'),0);
});
test('History keeps 20 entries, old missing times explicit, no fabricated old corrections',async t=>{
 const ui=await setup(t,'review',()=>response(review({proposed_actions:[action({owner_decision:'MODIFIED',owner_modified_value:'current',decision_history:Array.from({length:20},()=>({status:'DEFERRED'}))})]})));assert.match(ui.text(),/20\/20/);assert.equal(ui.w.document.querySelectorAll('details li').length,20);assert.match(ui.text(),/判断時刻の記録なし/);assert.match(ui.text(),/過去の修正文全文/);
});
test('no-op is not mutation; no implicit Task/Decision/Approval calls or persisted proposal',async t=>{
 const ui=await setup(t,'today',(url,opts)=>response(opts.method?{selection:selection(),revision:1,changed:false}:today()));await ui.click('[data-action="step-today-save"]');assert.match(ui.text(),/変更なし/);assert.equal(ui.w.localStorage.length,1);assert.equal(ui.w.sessionStorage.length,1);assert.ok(ui.calls.filter(c=>c.opts.method).every(c=>c.opts.method==='PUT'&&c.url.includes('/today/')));
});
test('Primary review read maintenance uses existing blocking shell',async t=>{
 const ui=await setup(t,'review',()=>response({error:{code:'CONFLICT',message:'Restore maintenance or application restart required.'}},409));assert.ok(ui.w.document.querySelector('.restore-block'));assert.equal(ui.w.document.querySelectorAll('[data-action="step-review-confirm"]').length,0);
});
test('Reordered or removed actions keep drafts attached to their exact ID',async t=>{
 let next=review({proposed_actions:[action(),action({action_id:'second'})]});const ui=await setup(t,'review',()=>response(next));
 ui.change('[data-step-decision="0"]','MODIFIED');ui.input('[data-step-modified="0"]','original action draft');
 next=review({proposed_actions:[action({action_id:'second'}),action()]});await ui.click('[data-action="step-refresh"]');
 assert.equal(ui.w.document.querySelector('[data-step-modified="0"]').value,'');assert.equal(ui.w.document.querySelector('[data-step-modified="1"]').value,'original action draft');
 next=review({proposed_actions:[action({action_id:'second'})]});await ui.click('[data-action="step-refresh"]');assert.match(ui.text(),/取得対象からなくなった/);assert.match(ui.text(),/original action draft/);assert.equal(ui.w.document.querySelector('[data-step-modified="0"]').value,'');assert.equal(ui.evaluate('stepDirty()'),true);
});
test('Returning while write is pending permits explicit reconciliation after old write completes',async t=>{
 let finish;const ui=await setup(t,'today',(url,opts)=>opts.method?new Promise(r=>finish=r):response(today()));
 const saving=ui.evaluate("stepAction('step-today-save',document.querySelector('[data-action=step-today-save]'))");await ui.evaluate('todayPage()');
 assert.equal(ui.w.document.querySelector('[data-action="step-refresh"]').disabled,false);finish(response({selection:selection(),revision:1,changed:true}));await saving;
 await ui.click('[data-action="step-refresh"]');assert.match(ui.text(),/現在値を再取得/);assert.equal(ui.evaluate('stepUI.operations.size'),0);
});
test('Late secondary Overview retains active input focus and selection',async t=>{
 const ui=await setup(t,'today',()=>response(today({saved:[selection()]})));let finish;
 ui.w.fetch=async url=>url.endsWith('/overview')?new Promise(r=>finish=r):response(today({saved:[selection()]}));const loading=ui.evaluate('todayPage()');await tick();ui.change('[data-step-state]','HELD');ui.w.document.querySelector('[data-step-state]').focus();finish(response(overview()));await loading;
 assert.equal(ui.w.document.activeElement.dataset.stepState,'0');assert.equal(ui.w.document.querySelector('[data-step-state]').value,'HELD');
});

test('Adoption meaning is visible before confirmation and keeps non-execution meaning with three explicit choices',async t=>{
 const ui=await setup(t,'review'),doc=ui.w.document;
 const note=doc.getElementById('owner-decision-meaning');assert.ok(note);
 assert.ok(note.textContent.includes('「採用」は判断を記録する操作'));
 for(const text of ['タスク作成','AIの実行開始','承認の実行','正式な決定の確定は行いません'])assert.ok(note.textContent.includes(text),text);
 assert.equal(doc.getElementById('step-confirm').open,false);
 assert.equal(doc.querySelector('[data-step-decision]').getAttribute('aria-describedby'),'owner-decision-meaning');
 assert.deepEqual([...doc.querySelector('[data-step-decision]').options].map(o=>o.value),['ACCEPTED','MODIFIED','REJECTED']);
 assert.equal(ui.calls.filter(c=>c.opts.method&&c.opts.method!=='GET').length,0);
 await ui.click('[data-action="step-review-confirm"]');
 assert.equal(doc.getElementById('step-confirm-description').textContent,note.textContent);
 assert.equal(ui.calls.filter(c=>c.opts.method&&c.opts.method!=='GET').length,0);
});

test('Decision roundtrip is clean, but hidden correction text and unresolved operations stay protected',async t=>{
 const ui=await setup(t,'review');
 ui.change('[data-step-decision]','MODIFIED');assert.equal(ui.evaluate('stepDirty()'),true);
 ui.change('[data-step-decision]','ACCEPTED');assert.equal(ui.evaluate('stepDirty()'),false);
 ui.change('[data-step-decision]','MODIFIED');ui.input('[data-step-modified]','keep this correction');
 ui.change('[data-step-decision]','ACCEPTED');assert.equal(ui.evaluate('stepDirty()'),true);
 ui.change('[data-step-decision]','MODIFIED');assert.equal(ui.w.document.querySelector('[data-step-modified]').value,'keep this correction');
 ui.input('[data-step-modified]','');ui.change('[data-step-decision]','ACCEPTED');assert.equal(ui.evaluate('stepDirty()'),false);
 ui.evaluate("stepUI.operations.set(stepUI.context.key,{pending:false,payload:{decision:'ACCEPTED'}})");
 assert.equal(ui.evaluate('stepDirty()'),true);assert.equal(ui.calls.filter(c=>c.opts.method).length,0);
});

test('Legacy deferred proposals and histories survive with no new defer control',async t=>{
 const ui=await setup(t,'review',()=>response(review({proposed_actions:[action({owner_decision:'DEFERRED',decision_history:[{status:'DEFERRED',decided_at:instant}]})]})));
 assert.match(ui.text(),/過去の保留/);assert.equal(ui.w.document.querySelector('summary').textContent,'判断履歴 1/20件');
 assert.deepEqual([...ui.w.document.querySelector('[data-step-decision]').options].map(x=>x.value),['ACCEPTED','MODIFIED','REJECTED']);
 assert.equal(ui.w.document.querySelectorAll('[data-action="step-review-confirm"]').length,1);
 assert.equal(ui.calls.filter(c=>c.opts.method).length,0);
});

test('Resume navigation is a keyboard link with button styling; confirmation still requires explicit submit',async t=>{
 const ui=await setup(t,'review'),doc=ui.w.document;
 const link=[...doc.querySelectorAll('a')].find(x=>x.textContent==='同じ作業記録の作業再開へ');
 assert.equal(link.getAttribute('href'),'#/resume?session_id='+sid);assert.ok(link.classList.contains('action-link'));
 assert.ok(!link.hasAttribute('role'));link.focus();assert.equal(doc.activeElement,link);
 await ui.click('[data-action="step-review-confirm"]');assert.equal(doc.getElementById('step-confirm').open,true);
 await ui.click('#step-confirm-cancel');assert.equal(doc.getElementById('step-confirm').open,false);
 assert.equal(doc.activeElement.dataset.action,'step-review-confirm');assert.equal(ui.calls.filter(c=>c.opts.method).length,0);
});

test('Today save immediately GETs canonical priority order; GET failure is not an unknown write or a retry',async t=>{
 for(const failFirst of [false,true]) {
  let saved=false,failRead=failFirst;
  const low=selection({task:task({priority:9,title:'Low priority'})});
  const high=selection({task_id:q,task:task({id:q,priority:1,title:'High priority'})});
  const ui=await setup(t,'today',(url,opts)=>{
   if(opts.method){saved=true;return response({selection:high,revision:1,changed:true});}
   if(saved&&failRead)return response({error:{request_id:'READ_FAIL'}},500);
   return response(today({saved:saved?[high,low]:[low],candidates:[{task:high.task,reason:'OPEN'}]}));
  });
  await ui.click('[data-action="step-today-save"][data-index="1"]');
  assert.equal(ui.calls.filter(c=>c.opts.method).length,1);
  assert.equal(ui.evaluate('stepUI.operations.size'),0);
  if(failFirst) {
   assert.match(ui.text(),/保存は確認しましたが、表示の再取得に失敗/);
   assert.equal(ui.evaluate('stepUI.context.savedOrderUnknown'),true);
   assert.equal(ui.w.document.querySelectorAll('[data-row]').length,0);
   failRead=false;await ui.click('[data-action="step-refresh"]');
  }
  assert.equal(ui.w.document.querySelector('[data-row] h3').textContent,'High priority');
  assert.equal(ui.evaluate('stepUI.context.savedOrderUnknown'),false);
  assert.equal(ui.calls.filter(c=>c.opts.method).length,1);
 }
});
