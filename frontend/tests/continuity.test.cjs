const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {JSDOM}=require('jsdom');
const root=path.resolve(__dirname,'..');
const id='11111111-1111-4111-8111-111111111111';
const other='22222222-2222-4222-8222-222222222222';
const sessionId='33333333-3333-4333-8333-333333333333';
const col=(items=[],limit=20,truncated=false)=>({items,limit,truncated});
function overview(){const data={project:{id,name:'Fixture'},last_ai_work_session:{id:sessionId,status:'FAILED'},generated_at:'2026-10-13T00:00:00Z',source_updated_at:null,freshness:{status:'SNAPSHOT'}};for(const key of ['active_goals','open_tasks','blocked_tasks','due_tasks','stale_tasks','pending_approvals','decision_drafts','recent_decisions','recent_activities','recent_artifacts','open_questions'])data[key]=col();return data;}
function resume(){return {previous_work_session:{id:sessionId,status:'ACTIVE'},has_resume_information:true,completed:col(['Done']),blocked:col(['Blocked']),decision_needed:col(['Decision']),changed:{handoff:col(['Changed']),entity_changes:col([{activity_id:id,operation:'TASK_UPDATE'}])},owner_judgement_needed:{handoff:col(['Owner']),proposed_actions:col([{owner_decision:'PENDING'}]),pending_approvals:col(),decision_drafts:col()},open_questions:col(),context_selections:col(),next_action:'Next',resume_point:{reference_status:'MISSING',position:{line:4},state:{text:'Saved'}}};}
const response=(body,status=200)=>({ok:status<400,status,json:async()=>body});
async function setup(t,hash='#/dashboard',handler){const dom=new JSDOM(fs.readFileSync(path.join(root,'index.html'),'utf8'),{url:'http://127.0.0.1:8000/'+hash,runScripts:'outside-only',pretendToBeVisual:true});const w=dom.window;t.after(()=>w.close());w.localStorage.setItem('ai-project-os.project',id);w.sessionStorage.setItem('ai-project-os.session','fixture-token');const calls=[];w.fetch=async(url,opts={})=>{calls.push({url,opts});if(url==='/health')return response({});if(url==='/api/v1/projects?limit=200')return response({items:[{id,name:'Fixture'},{id:other,name:'Other'}]});if(url==='/api/v1/approvals')return response([]);if(url.endsWith('/markdown-source'))return response(null);if(url.includes('/top-action?'))return response({project_id:url.includes(other)?other:id,plan_date:new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Tokyo'}).format(new Date()),timezone:'Asia/Tokyo',snapshot_at:new Date().toISOString(),selection_method:'TODAY_PRIORITY_ORDER',target:null,empty_reason:'NO_SELECTED'});return handler?handler(url,opts):response(url.includes('/resume')?resume():overview());};const context=dom.getInternalVMContext();vm.runInContext(fs.readFileSync(path.join(root,'app.js'),'utf8'),context);const evaluate=code=>vm.runInContext(code,context);await new Promise(r=>setTimeout(r,25));return {w,calls,evaluate,text:()=>w.document.getElementById('main').textContent};}
test('Overview preserves all groups, returned order, duplicate categories and bounds',async t=>{const data=overview();for(const key of ['open_tasks','blocked_tasks','due_tasks','stale_tasks'])data[key]=col([{title:'First'},{title:'Second'}],20,true);data.recent_artifacts=col([{name:'Artifact'}],10,true);data.open_questions={...col([{text:'Question',source_session_id:sessionId}],20,true),source_session_limit:10,source_scope_truncated:true};const ui=await setup(t,'#/dashboard',()=>response(data));assert.equal(ui.calls.filter(c=>c.url.endsWith('/overview')).length,1);assert.equal(ui.calls.filter(c=>/\/tasks|\/goals|\/decisions|\/activities/.test(c.url)).length,0);assert.equal((ui.text().match(/First/g)||[]).length,4);assert.ok(ui.text().indexOf('First')<ui.text().indexOf('Second'));assert.match(ui.text(),/表示上限/);assert.match(ui.text(),/探索範囲外/);assert.match(ui.text(),/上限 10件/);});
test('Resume displays every collection and keeps project judgements and AI claims separate',async t=>{const ui=await setup(t,'#/resume');for(const text of ['Done','Changed','Blocked','Decision','Owner','未判断','タスク：更新','Next','参照先が見つかりません','行','Saved','プロジェクト全体','選択した作業記録','証明ではありません'])assert.ok(ui.text().includes(text),text);});
test('No session differs from session without information and null next/point',async t=>{const data=resume();data.previous_work_session=null;data.has_resume_information=false;data.next_action=null;data.resume_point=null;const ui=await setup(t,'#/resume',()=>response(data));assert.match(ui.text(),/作業記録がありません/);assert.match(ui.text(),/次の行動は未記録です/);assert.match(ui.text(),/再開地点はありません/);data.previous_work_session={id:sessionId,status:'ABANDONED'};await ui.evaluate('resumePage()');assert.match(ui.text(),/継続情報はありません/);assert.match(ui.text(),/中断/);});
test('Known UUID, latest link and project switch remove session query',async t=>{const ui=await setup(t,'#/resume?session_id='+sessionId);assert.ok(ui.calls.some(c=>c.url.endsWith('?session_id='+sessionId)));assert.match(ui.text(),/最新へ戻る/);const select=ui.w.document.getElementById('project-select');select.value=other;select.dispatchEvent(new ui.w.Event('change'));await new Promise(r=>setTimeout(r,20));assert.equal(ui.w.location.hash,'#/resume');assert.ok(ui.calls.some(c=>c.url===`/api/v1/projects/${other}/resume`));});
test('Invalid UUID never calls resume API',async t=>{const ui=await setup(t,'#/resume?session_id=bad');assert.match(ui.text(),/作業記録IDが不正/);assert.equal(ui.calls.filter(c=>c.url.includes('/resume')).length,0);});
test('Late old project and late failure cannot overwrite new project',async t=>{let resolve;const ui=await setup(t,'#/dashboard',url=>url.includes(id)?new Promise(r=>resolve=r):response({...overview(),project:{name:'Other'}}));await ui.evaluate(`state.projectId='${other}';dashboard()`);resolve(response({error:{message:'secret',request_id:'old'}},422));await new Promise(r=>setTimeout(r,10));assert.match(ui.text(),/Other/);assert.ok(!ui.text().includes('old'));});
test('Refresh generations reject older success',async t=>{let first;let count=0;const ui=await setup(t,'#/dashboard',()=>++count===1?new Promise(r=>first=r):response({...overview(),project:{name:'Fresh'}}));await ui.evaluate('dashboard()');first(response({...overview(),project:{name:'Old'}}));await new Promise(r=>setTimeout(r,10));assert.match(ui.text(),/Fresh/);assert.ok(!ui.text().includes('Old'));});
test('Route change and restore stop reject delayed responses',async t=>{let resolve;const ui=await setup(t,'#/dashboard',()=>new Promise(r=>resolve=r));ui.w.history.replaceState(null,'','#/resume');ui.evaluate('state.restoreBlock={restart_required:true};restoreBlocking()');resolve(response(overview()));await new Promise(r=>setTimeout(r,10));assert.match(ui.text(),/アプリの再起動が必要です/);});
test('Only GET, bearer reused, payload not persisted, existing review link',async t=>{const ui=await setup(t,'#/resume');await ui.evaluate('resumePage()');assert.ok(ui.calls.every(c=>!c.opts.method||c.opts.method==='GET'));assert.equal(ui.calls.find(c=>c.url.endsWith('/resume')).opts.headers.Authorization,'Bearer fixture-token');assert.equal(ui.w.sessionStorage.length,1);assert.equal(ui.w.localStorage.length,1);assert.ok(ui.w.document.querySelector('a[href="#/approvals"]'));assert.ok(!ui.w.document.querySelector('[data-action="approval-approve"]'));});
test('Escapes AI HTML and structured values; never converts AI URL into link',async t=>{const data=resume();data.next_action='<img src=x onerror=alert(1)>https://evil.invalid';data.resume_point.state={text:'<script>bad()</script>'};const ui=await setup(t,'#/resume',()=>response(data));assert.ok(!ui.w.document.querySelector('#main img, #main script'));assert.match(ui.text(),/<script>/);assert.ok(!ui.w.document.querySelector('a[href*="evil"]'));});
test('HTTP errors retain status and request ID but conceal server payload',async t=>{let status=401;const ui=await setup(t,'#/resume',()=>response({error:{message:'SQL secret path',request_id:'fixture-request'}},status));for(status of [401,403,404,422,500]){await ui.evaluate('resumePage()');assert.match(ui.text(),new RegExp('HTTP '+status));assert.match(ui.text(),/fixture-request/);assert.ok(!ui.text().includes('SQL secret'));}});
test('Maintenance enters common stop screen; no project and loading distinguished',async t=>{const ui=await setup(t,'#/resume',()=>response({error:{code:'CONFLICT',message:'Restore maintenance or application restart required.'}},409));assert.match(ui.text(),/復旧が必要です/);ui.evaluate("state.restoreBlock=null;state.projectId='';resumePage()");assert.match(ui.text(),/プロジェクトがありません/);});
test('S2-01: every Overview boundary preserves complete returned rows and order',async t=>{
 for(const key of ['active_goals','open_tasks','blocked_tasks','due_tasks','stale_tasks','pending_approvals','decision_drafts','recent_decisions','recent_activities','recent_artifacts','open_questions']){
  const limit=key.startsWith('recent_')?10:20;
  for(const sourceCount of [limit,limit+1]){const data=overview();data[key]=col(Array.from({length:limit},(_,i)=>({id:'ROW-'+i,title:'TITLE-'+i,status:'BLOCKED',priority:limit-i})),limit,sourceCount>limit);if(key==='open_questions')Object.assign(data[key],{source_session_limit:10,source_scope_truncated:sourceCount>limit});const ui=await setup(t,'#/dashboard',()=>response(data));const section=[...ui.w.document.querySelectorAll('section')].find(n=>n.textContent.includes('TITLE-0'));assert.equal(section.querySelectorAll('.continuity-list>li').length,limit);assert.deepEqual([...section.querySelectorAll('.continuity-primary')].map(n=>n.textContent),Array.from({length:limit},(_,i)=>'TITLE-'+i));assert.equal(section.querySelectorAll('.approval-warning').length,sourceCount>limit?1:0);assert.ok(section.textContent.includes(`表示 ${limit}件 / 上限 ${limit}件`));}
 }
 for(const count of [10,11])for(const truncated of [false,true]){const data=overview();data.open_questions={...col([{text:'QUESTION'}],20,truncated),source_session_limit:10,source_scope_truncated:count>10};const ui=await setup(t,'#/dashboard',()=>response(data));assert.equal(ui.text().includes('探索範囲外'),count>10);assert.equal(ui.text().includes('表示上限'),truncated);}
});

test('S2-02/07: all Resume fields, bounds, reference states and structured values are retained',async t=>{
 const text='長い日本語'.repeat(70)+' https://example.invalid/'+ 'x'.repeat(160);
 const fields={id:sessionId,project_id:id,actor_type:'AI_AGENT',purpose:'PURPOSE',status:'FAILED',input_query:'QUERY',result_summary:'SUMMARY',started_at:'START',ended_at:'END',created_at:'CREATE',updated_at:'UPDATE',last_seen_at:'LAST'};
 for(const status of ['NONE','AVAILABLE','ARCHIVED','MISSING']){const data=resume();data.previous_work_session=fields;data.completed=col([{entity_type:'TASK',entity_id:id,text}],20,true);data.changed.entity_changes=col([{activity_id:id,operation:'TASK_UPDATE',entity_type:'TASK',entity_id:id,created_at:'CHANGE_TIME'}],20,true);data.owner_judgement_needed.proposed_actions=col([{action_id:id,owner_decision:'PENDING',reason:text}],20,true);data.owner_judgement_needed.pending_approvals=col([{id,title:'APPROVAL_MARK'}],20,true);data.owner_judgement_needed.decision_drafts=col([{id,title:'DRAFT_MARK'}],20,true);data.context_selections=col([{context_id:id,selection_reason:'SELECTION',selected_at:'SELECTED',freshness:{updated_at:'FRESH'}}],20,true);data.open_questions=col([{text:'QUESTION_MARK',source_session_id:sessionId,source_field:'handoff_json'}],20,true);data.next_action=text;data.resume_point={reference_status:status,position:{summary:text,line:4},state:{nested:{text:'<img src=x onerror=alert(1)>'}},captured_at:'CAPTURE'};const ui=await setup(t,'#/resume',()=>response(data));assert.equal(data.open_questions.items[0].source_field,'handoff_json');for(const [key,value] of Object.entries(fields))assert.ok(ui.text().includes(key==='status'?'失敗':key==='actor_type'?'AI':value),value);for(const value of [text,'CHANGE_TIME','APPROVAL_MARK','DRAFT_MARK','SELECTION','SELECTED','FRESH','QUESTION_MARK','引き継ぎ記録',({NONE:'参照先の指定なし',AVAILABLE:'参照可能',ARCHIVED:'保管済み',MISSING:'参照先が見つかりません'})[status],'CAPTURE','行','nested'])assert.ok(ui.text().includes(value),value);assert.equal(ui.w.document.querySelectorAll('#main img,#main script').length,0);const session=ui.w.document.querySelector('[data-session-details] .facts');assert.equal(session.querySelector('dt').textContent,'目的');assert.ok(ui.text().includes('プロジェクト全体の現在の承認待ち'));assert.ok(ui.text().includes('プロジェクト全体の現在の決定の下書き'));}
});

test('S2-05: success/error response matrix rejects obsolete project, route, generation and restore responses',async t=>{
 for(const kind of ['overview','resume'])for(const failure of [false,true])for(const change of ['project','route','refresh','restore-busy','restart','recovery']){let finish;let count=0;const ui=await setup(t,kind==='overview'?'#/dashboard':'#/resume',()=>++count===1?new Promise(r=>finish=r):response(kind==='overview'?{...overview(),project:{name:'CURRENT'}}:{...resume(),next_action:'CURRENT'}));if(change==='project')await ui.evaluate(`state.projectId='${other}';continuityRead('${kind}')`);if(change==='refresh')await ui.evaluate(`continuityRead('${kind}')`);if(change==='route'){ui.w.history.replaceState(null,'','#/tasks');ui.evaluate("main.innerHTML='<h1>CURRENT route</h1>'");}if(change==='restore-busy')ui.evaluate('state.restoreBusy=true;restoreBlocking()');if(change==='restart')ui.evaluate('state.restoreBlock={restart_required:true};restoreBlocking()');if(change==='recovery')ui.evaluate('state.restoreBlock={manual_recovery_required:true};restoreBlocking()');const expected=ui.text();finish(response(failure?{error:{request_id:'OBSOLETE',message:'OLD'}}:kind==='overview'?{...overview(),project:{name:'OBSOLETE'}}:{...resume(),next_action:'OBSOLETE'},failure?500:200));await new Promise(r=>setTimeout(r,10));assert.equal(ui.text(),expected,kind+'/'+change+'/'+failure);assert.ok(!ui.text().includes('OBSOLETE'));}
});

test('S2-08: network, restart and recovery errors stay distinct from empty data',async t=>{
 const ui=await setup(t,'#/resume',()=>{throw Error('private network path');});assert.match(ui.text(),/取得に失敗/);assert.ok(!ui.text().includes('private network path'));
 for(const error of [{code:'RESTART_REQUIRED',restart_required:true},{code:'RECOVERY_REQUIRED',manual_recovery_required:true}]){const stopped=await setup(t,'#/resume',()=>response({error},409));assert.ok(stopped.w.document.querySelector('.restore-block'));}
});



test('P1: Context success/error cannot overwrite Dashboard or Resume, including return to same route',async t=>{
 for(const target of ['dashboard','resume','contexts'])for(const failure of [false,true]){
  let finish;const ui=await setup(t);ui.w.history.replaceState(null,'','#/contexts');
  ui.w.fetch=async url=>url.endsWith('/contexts')?new Promise(r=>finish=r):response(url.includes('/resume')?resume():overview());
  const old=ui.evaluate('route()');await new Promise(r=>setTimeout(r,0));
  ui.w.history.replaceState(null,'','#/'+(target==='contexts'?'dashboard':target));await ui.evaluate('route()');
  if(target==='contexts'){ui.w.fetch=async url=>url.endsWith('/markdown-source')?response(null):response([{id,title:'CURRENT CONTEXT',type:'DOCUMENT'}]);ui.w.history.replaceState(null,'','#/contexts');await ui.evaluate('route()');}
  const expected=ui.text();ui.w.document.getElementById('menu-toggle').focus();
  finish(response(failure?{error:{message:'OBSOLETE',request_id:'OLD'}}:[{id,title:'OBSOLETE',type:'DOCUMENT'}],failure?500:200));await old;
  assert.equal(ui.text(),expected);assert.equal(ui.w.document.activeElement.id,'menu-toggle');assert.ok(!ui.text().includes('OBSOLETE'));
 }
});

test('P1: Context project switch, repeated read and restore stop reject both late outcomes',async t=>{
 for(const change of ['project','refresh','restore'])for(const failure of [false,true]){
  let finish;let count=0;const ui=await setup(t);ui.w.history.replaceState(null,'','#/contexts');
  ui.w.fetch=async url=>url.endsWith('/markdown-source')?response(null):++count===1?new Promise(r=>finish=r):response([{id,title:'CURRENT CONTEXT',type:'DOCUMENT'}]);
  const old=ui.evaluate('route()');await new Promise(r=>setTimeout(r,0));
  if(change==='project')ui.evaluate(`state.projectId='${other}'`);
  if(change==='restore')ui.evaluate('state.restoreBusy=true;restoreBlocking()');else await ui.evaluate('route()');
  const expected=ui.text();finish(response(failure?{error:{message:'OBSOLETE'}}:[{id,title:'OBSOLETE',type:'DOCUMENT'}],failure?500:200));await old;assert.equal(ui.text(),expected);
 }
});

test('P1: direct Context refresh keeps latest result and current errors remain visible',async t=>{
 let finish;const ui=await setup(t);ui.w.history.replaceState(null,'','#/contexts');ui.evaluate("state.view='contexts'");
 ui.w.fetch=async()=>new Promise(r=>finish=r);const old=ui.evaluate('collection().catch(errorPanel)');
 ui.w.fetch=async url=>url.endsWith('/markdown-source')?response(null):response([{id,title:'LATEST CONTEXT',type:'DOCUMENT'}]);await ui.evaluate('collection()');const expected=ui.text();finish(response({error:{message:'OLD ERROR'}},500));await old;assert.equal(ui.text(),expected);
 ui.w.fetch=async()=>response({error:{message:'CURRENT ERROR',request_id:'CURRENT-ID'}},500);await ui.evaluate('route()');assert.match(ui.text(),/処理に失敗しました/);assert.match(ui.text(),/CURRENT-ID/);
});

test('P1: secondary Goal tree and Settings health cannot paint after leaving their route',async t=>{
 for(const view of ['goals','settings'])for(const failure of [false,true]){
  let finish;const ui=await setup(t);ui.w.history.replaceState(null,'','#/'+view);
  ui.w.fetch=async url=>url.endsWith('/tree')||url==='/health'?new Promise(r=>finish=r):response([]);
  const old=ui.evaluate('route()');await new Promise(r=>setTimeout(r,0));
  ui.w.history.replaceState(null,'','#/dashboard');ui.w.fetch=async()=>response(overview());await ui.evaluate('route()');const expected=ui.text();
  finish(response(failure?{error:{message:'OLD'}}:[],failure?500:200));await old;assert.equal(ui.text(),expected);
 }
});

test('S3-16 Japanese resume point leads without changing the DTO or read-only boundary',async t=>{
 const data=resume(),before=JSON.stringify(data);const ui=await setup(t,'#/resume',()=>response(data));
 const doc=ui.w.document,sections=[...doc.querySelectorAll('#main section')];
 assert.equal(doc.querySelector('h1').textContent,'作業再開');
 assert.equal(sections[0].querySelector('h2').textContent,'再開地点');
 assert.equal(sections[1].querySelector('h2').textContent,'次にやること');
 assert.equal(sections[0].getAttribute('aria-labelledby'),'resume-point-title');
 assert.ok(sections[0].textContent.includes('Saved'));
 assert.equal(sections[0].querySelector('dt').textContent,'中断した位置');
 assert.equal(doc.querySelector('a[data-view="resume"]').textContent,'作業再開');
 assert.equal(JSON.stringify(data),before);
 assert.ok(ui.calls.every(c=>!c.opts.method||c.opts.method==='GET'));
 assert.ok(!doc.querySelector('#main [data-action="approval-approve"],#main [data-action="complete"]'));
 assert.equal(doc.querySelectorAll('#main h2#resume-point-title').length,1);
});

test('Resume action leads its notes, escapes user text and keeps both non-execution boundaries',async t=>{
 const data=resume();data.next_action='<img src=x>具体的な行動';const ui=await setup(t,'#/resume',()=>response(data));
 const panel=ui.w.document.querySelector('.next-action-panel');
 assert.equal(panel.querySelector('.next-action-text').textContent,data.next_action);
 assert.ok(panel.innerHTML.indexOf('next-action-text')<panel.innerHTML.indexOf('action-note'));
 for(const text of ['タスクの次の行動とは別','表示しただけでは実行されません','利用者の確定判断・実行指示ではありません'])assert.ok(panel.textContent.includes(text));
 assert.equal(panel.querySelectorAll('img').length,0);
});
test('S3-16 Overview offers a Japanese session-specific route before long collections',async t=>{
 const data=overview();data.open_tasks=col(Array.from({length:20},(_,i)=>({title:'Task '+i})));
 const ui=await setup(t,'#/dashboard',()=>response(data)),doc=ui.w.document;
 assert.equal(doc.querySelector('#main section h2').textContent,'前回の作業を再開');
 assert.equal(doc.querySelector('.resume-entry a').getAttribute('href'),'#/resume?session_id='+sessionId);
 assert.equal(doc.querySelector('.resume-entry a').textContent,'この作業の再開地点を見る');
 assert.equal(ui.calls.filter(c=>c.url.includes('/resume')).length,0);
 assert.equal(doc.querySelectorAll('.continuity-list>li').length,20);
});
test('S3-16 labels translate enum displays but preserve user text and exact input objects',async t=>{
 const data=resume();data.next_action='BLOCKED PENDING <script>text</script>';data.resume_point.position={summary:'<img src=x onerror=alert(1)>',line:17};
 const original=JSON.stringify(data),ui=await setup(t,'#/resume',()=>response(data));
 assert.ok(ui.text().includes('BLOCKED PENDING <script>text</script>'));
 assert.ok(ui.text().includes('要約')&&ui.text().includes('行'));
 assert.equal(ui.w.document.querySelectorAll('#main img,#main script').length,0);
 assert.equal(JSON.stringify(data),original);
});

test('AI structured text that resembles enums is preserved verbatim',async t=>{
 const data=resume();data.next_action={status:'ACTIVE',decision:'ACCEPTED',state:'HELD'};data.resume_point.state={status:'BLOCKED',text:'PENDING'};const original=JSON.stringify(data);
 const ui=await setup(t,'#/resume',()=>response(data));for(const word of ['ACTIVE','ACCEPTED','HELD','BLOCKED','PENDING'])assert.ok(ui.text().includes(word),word);
 assert.equal(JSON.stringify(data),original);
});

test('S3-16 judgement heading matches the evaluation and distinguishes blocked tasks',async t=>{
 const data=resume();data.owner_judgement_needed.handoff=col(['比較案を採用するか判断してください']);const original=JSON.stringify(data);
 const ui=await setup(t,'#/resume',()=>response(data));const sections=[...ui.w.document.querySelectorAll('#main section')];
 const target=sections.find(n=>n.querySelector('h2')?.textContent==='利用者の判断待ち');
 assert.ok(target);assert.ok(target.textContent.includes('比較案を採用するか判断してください'));
 assert.ok(target.textContent.includes('担当者からの回答などを待つタスクとは別'));
 assert.ok(target.textContent.includes('「採用」は判断を記録する操作'));
 assert.ok(target.textContent.includes('正式な決定の確定は行いません'));
 assert.equal(ui.w.document.getElementById('step-confirm').open,false);
 assert.ok(ui.calls.every(c=>!c.opts.method||c.opts.method==='GET'));
 assert.equal(JSON.stringify(data),original);
});
