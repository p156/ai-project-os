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
async function setup(t,hash='#/dashboard',handler){const dom=new JSDOM(fs.readFileSync(path.join(root,'index.html'),'utf8'),{url:'http://127.0.0.1:8000/'+hash,runScripts:'outside-only',pretendToBeVisual:true});const w=dom.window;t.after(()=>w.close());w.localStorage.setItem('ai-project-os.project',id);w.sessionStorage.setItem('ai-project-os.session','fixture-token');const calls=[];w.fetch=async(url,opts={})=>{calls.push({url,opts});if(url==='/health')return response({});if(url==='/api/v1/projects?limit=200')return response({items:[{id,name:'Fixture'},{id:other,name:'Other'}]});if(url==='/api/v1/approvals')return response([]);return handler?handler(url,opts):response(url.includes('/resume')?resume():overview());};const context=dom.getInternalVMContext();vm.runInContext(fs.readFileSync(path.join(root,'app.js'),'utf8'),context);const evaluate=code=>vm.runInContext(code,context);await new Promise(r=>setTimeout(r,25));return {w,calls,evaluate,text:()=>w.document.getElementById('main').textContent};}
test('Overview preserves all groups, returned order, duplicate categories and bounds',async t=>{const data=overview();for(const key of ['open_tasks','blocked_tasks','due_tasks','stale_tasks'])data[key]=col([{title:'First'},{title:'Second'}],20,true);data.recent_artifacts=col([{name:'Artifact'}],10,true);data.open_questions={...col([{text:'Question',source_session_id:sessionId}],20,true),source_session_limit:10,source_scope_truncated:true};const ui=await setup(t,'#/dashboard',()=>response(data));assert.equal(ui.calls.filter(c=>c.url.endsWith('/overview')).length,1);assert.equal(ui.calls.filter(c=>/\/tasks|\/goals|\/decisions|\/activities/.test(c.url)).length,0);assert.equal((ui.text().match(/First/g)||[]).length,4);assert.ok(ui.text().indexOf('First')<ui.text().indexOf('Second'));assert.match(ui.text(),/表示上限/);assert.match(ui.text(),/探索範囲外/);assert.match(ui.text(),/上限 10件/);});
test('Resume displays every collection and keeps project judgements and AI claims separate',async t=>{const ui=await setup(t,'#/resume');for(const text of ['Done','Changed','Blocked','Decision','Owner','PENDING','TASK_UPDATE','Next','MISSING','line','Saved','Project全体','選択Session','証明ではありません'])assert.ok(ui.text().includes(text),text);});
test('No session differs from session without information and null next/point',async t=>{const data=resume();data.previous_work_session=null;data.has_resume_information=false;data.next_action=null;data.resume_point=null;const ui=await setup(t,'#/resume',()=>response(data));assert.match(ui.text(),/Sessionがありません/);assert.match(ui.text(),/推奨行動はありません/);assert.match(ui.text(),/再開地点はありません/);data.previous_work_session={id:sessionId,status:'ABANDONED'};await ui.evaluate('resumePage()');assert.match(ui.text(),/継続情報はありません/);assert.match(ui.text(),/ABANDONED/);});
test('Known UUID, latest link and project switch remove session query',async t=>{const ui=await setup(t,'#/resume?session_id='+sessionId);assert.ok(ui.calls.some(c=>c.url.endsWith('?session_id='+sessionId)));assert.match(ui.text(),/最新へ戻る/);const select=ui.w.document.getElementById('project-select');select.value=other;select.dispatchEvent(new ui.w.Event('change'));await new Promise(r=>setTimeout(r,20));assert.equal(ui.w.location.hash,'#/resume');assert.ok(ui.calls.some(c=>c.url===`/api/v1/projects/${other}/resume`));});
test('Invalid UUID never calls resume API',async t=>{const ui=await setup(t,'#/resume?session_id=bad');assert.match(ui.text(),/Session IDが不正/);assert.equal(ui.calls.filter(c=>c.url.includes('/resume')).length,0);});
test('Late old project and late failure cannot overwrite new project',async t=>{let resolve;const ui=await setup(t,'#/dashboard',url=>url.includes(id)?new Promise(r=>resolve=r):response({...overview(),project:{name:'Other'}}));await ui.evaluate(`state.projectId='${other}';dashboard()`);resolve(response({error:{message:'secret',request_id:'old'}},422));await new Promise(r=>setTimeout(r,10));assert.match(ui.text(),/Other/);assert.ok(!ui.text().includes('old'));});
test('Refresh generations reject older success',async t=>{let first;let count=0;const ui=await setup(t,'#/dashboard',()=>++count===1?new Promise(r=>first=r):response({...overview(),project:{name:'Fresh'}}));await ui.evaluate('dashboard()');first(response({...overview(),project:{name:'Old'}}));await new Promise(r=>setTimeout(r,10));assert.match(ui.text(),/Fresh/);assert.ok(!ui.text().includes('Old'));});
test('Route change and restore stop reject delayed responses',async t=>{let resolve;const ui=await setup(t,'#/dashboard',()=>new Promise(r=>resolve=r));ui.w.history.replaceState(null,'','#/resume');ui.evaluate('state.restoreBlock={restart_required:true};restoreBlocking()');resolve(response(overview()));await new Promise(r=>setTimeout(r,10));assert.match(ui.text(),/Application restart required/);});
test('Only GET, bearer reused, payload not persisted, existing review link',async t=>{const ui=await setup(t,'#/resume');await ui.evaluate('resumePage()');assert.ok(ui.calls.every(c=>!c.opts.method||c.opts.method==='GET'));assert.equal(ui.calls.find(c=>c.url.endsWith('/resume')).opts.headers.Authorization,'Bearer fixture-token');assert.equal(ui.w.sessionStorage.length,1);assert.equal(ui.w.localStorage.length,1);assert.ok(ui.w.document.querySelector('a[href="#/approvals"]'));assert.ok(!ui.w.document.querySelector('[data-action="approval-approve"]'));});
test('Escapes AI HTML and structured values; never converts AI URL into link',async t=>{const data=resume();data.next_action='<img src=x onerror=alert(1)>https://evil.invalid';data.resume_point.state={text:'<script>bad()</script>'};const ui=await setup(t,'#/resume',()=>response(data));assert.ok(!ui.w.document.querySelector('#main img, #main script'));assert.match(ui.text(),/<script>/);assert.ok(!ui.w.document.querySelector('a[href*="evil"]'));});
test('HTTP errors retain status and request ID but conceal server payload',async t=>{let status=401;const ui=await setup(t,'#/resume',()=>response({error:{message:'SQL secret path',request_id:'fixture-request'}},status));for(status of [401,403,404,422,500]){await ui.evaluate('resumePage()');assert.match(ui.text(),new RegExp('HTTP '+status));assert.match(ui.text(),/fixture-request/);assert.ok(!ui.text().includes('SQL secret'));}});
test('Maintenance enters common stop screen; no project and loading distinguished',async t=>{const ui=await setup(t,'#/resume',()=>response({error:{code:'CONFLICT',message:'Restore maintenance or application restart required.'}},409));assert.match(ui.text(),/Recovery required/);ui.evaluate("state.restoreBlock=null;state.projectId='';resumePage()");assert.match(ui.text(),/Projectがありません/);});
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
 for(const status of ['NONE','AVAILABLE','ARCHIVED','MISSING']){const data=resume();data.previous_work_session=fields;data.completed=col([{entity_type:'TASK',entity_id:id,text}],20,true);data.changed.entity_changes=col([{activity_id:id,operation:'TASK_UPDATE',entity_type:'TASK',entity_id:id,created_at:'CHANGE_TIME'}],20,true);data.owner_judgement_needed.proposed_actions=col([{action_id:id,owner_decision:'PENDING',reason:text}],20,true);data.owner_judgement_needed.pending_approvals=col([{id,title:'APPROVAL_MARK'}],20,true);data.owner_judgement_needed.decision_drafts=col([{id,title:'DRAFT_MARK'}],20,true);data.context_selections=col([{context_id:id,selection_reason:'SELECTION',selected_at:'SELECTED',freshness:{updated_at:'FRESH'}}],20,true);data.open_questions=col([{text:'QUESTION_MARK',source_session_id:sessionId,source_field:'handoff_json'}],20,true);data.next_action=text;data.resume_point={reference_status:status,position:{summary:text,line:4},state:{nested:{text:'<img src=x onerror=alert(1)>'}},captured_at:'CAPTURE'};const ui=await setup(t,'#/resume',()=>response(data));for(const value of Object.values(fields))assert.ok(ui.text().includes(value),value);for(const value of [text,'CHANGE_TIME','APPROVAL_MARK','DRAFT_MARK','SELECTION','SELECTED','FRESH','QUESTION_MARK','handoff_json',status,'CAPTURE','line','nested'])assert.ok(ui.text().includes(value),value);assert.equal(ui.w.document.querySelectorAll('#main img,#main script').length,0);const session=ui.w.document.querySelector('.panel .facts');assert.equal(session.querySelector('dt').textContent,'目的');assert.ok(ui.text().includes('Project全体の現在のPending Approval'));assert.ok(ui.text().includes('Project全体の現在のDecision Draft'));}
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
  if(target==='contexts'){ui.w.fetch=async()=>response([{id,title:'CURRENT CONTEXT',type:'DOCUMENT'}]);ui.w.history.replaceState(null,'','#/contexts');await ui.evaluate('route()');}
  const expected=ui.text();ui.w.document.getElementById('menu-toggle').focus();
  finish(response(failure?{error:{message:'OBSOLETE',request_id:'OLD'}}:[{id,title:'OBSOLETE',type:'DOCUMENT'}],failure?500:200));await old;
  assert.equal(ui.text(),expected);assert.equal(ui.w.document.activeElement.id,'menu-toggle');assert.ok(!ui.text().includes('OBSOLETE'));
 }
});

test('P1: Context project switch, repeated read and restore stop reject both late outcomes',async t=>{
 for(const change of ['project','refresh','restore'])for(const failure of [false,true]){
  let finish;let count=0;const ui=await setup(t);ui.w.history.replaceState(null,'','#/contexts');
  ui.w.fetch=async()=>++count===1?new Promise(r=>finish=r):response([{id,title:'CURRENT CONTEXT',type:'DOCUMENT'}]);
  const old=ui.evaluate('route()');await new Promise(r=>setTimeout(r,0));
  if(change==='project')ui.evaluate(`state.projectId='${other}'`);
  if(change==='restore')ui.evaluate('state.restoreBusy=true;restoreBlocking()');else await ui.evaluate('route()');
  const expected=ui.text();finish(response(failure?{error:{message:'OBSOLETE'}}:[{id,title:'OBSOLETE',type:'DOCUMENT'}],failure?500:200));await old;assert.equal(ui.text(),expected);
 }
});

test('P1: direct Context refresh keeps latest result and current errors remain visible',async t=>{
 let finish;const ui=await setup(t);ui.w.history.replaceState(null,'','#/contexts');ui.evaluate("state.view='contexts'");
 ui.w.fetch=async()=>new Promise(r=>finish=r);const old=ui.evaluate('collection().catch(errorPanel)');
 ui.w.fetch=async()=>response([{id,title:'LATEST CONTEXT',type:'DOCUMENT'}]);await ui.evaluate('collection()');const expected=ui.text();finish(response({error:{message:'OLD ERROR'}},500));await old;assert.equal(ui.text(),expected);
 ui.w.fetch=async()=>response({error:{message:'CURRENT ERROR',request_id:'CURRENT-ID'}},500);await ui.evaluate('route()');assert.match(ui.text(),/CURRENT ERROR/);assert.match(ui.text(),/CURRENT-ID/);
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
