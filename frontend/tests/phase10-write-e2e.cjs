// Isolated real API/Edge checks. Credentials are consumed only in memory.
const assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net');
const {spawn,execFileSync}=require('node:child_process'),{createInterface}=require('node:readline');
const {chromium}=require(process.env.AI_PROJECT_OS_PLAYWRIGHT_PATH||'playwright');
const repo=path.resolve(__dirname,'../..'),python=process.env.AI_PROJECT_OS_TEST_PYTHON||'python';
const output=process.env.AI_PROJECT_OS_ACCEPTANCE_REPORT_DIR||fs.mkdtempSync(path.join(os.tmpdir(),'step3f-report-'));
fs.mkdirSync(output,{recursive:true});
const root=fs.mkdtempSync(path.join(os.tmpdir(),'step3f-data-'));
const env={...process.env,PYTHONPATH:repo+'/backend'+(process.env.PYTHONPATH?path.delimiter+process.env.PYTHONPATH:''),PYTHONDONTWRITEBYTECODE:'1',AI_PROJECT_OS_DATA_DIR:root};
const edge=process.env.AI_PROJECT_OS_EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const special=` <&'"/#?[]:日本語 `;
const report={screen_reader:'NOT REQUIRED (Owner removed listening from Gate; no listening performed)',checks:[]};
const seedScript=`import json,sys
from pathlib import Path
from uuid import UUID
from app.infrastructure.db import create_sqlite_engine,make_session_factory
from app.application.work_sessions import WorkSessionService
engine=create_sqlite_engine(Path(sys.argv[1])/'data'/'project-os.sqlite3')
service=WorkSessionService(make_session_factory(engine))
ids=[]
for status in ('ACTIVE','COMPLETED','FAILED','ABANDONED'):
 s=service.start_session(UUID(sys.argv[2]),actor_type='AI_AGENT',actor_name='Fixture AI',purpose='Owner Review '+status)
 service.record_handoff(s.id,{'schema_version':1,'proposed_actions':[{'action_id':sys.argv[3] if i==0 else 'action-'+str(i),'proposal':('<img src=x onerror=alert(1)> https://evil.invalid 日本語 '+str(i)+' ')*10} for i in range(20)],'next_action':'参照専用 <script>bad()</script>'})
 if status=='COMPLETED':service.complete_session(s.id,'fixture completed')
 elif status=='FAILED':service.fail_session(s.id,'fixture failed')
 elif status=='ABANDONED':service.abandon_session(s.id,'fixture abandoned')
 ids.append(str(s.id))
print(json.dumps(ids))
engine.dispose()`;
let child,browser,page,stage='start',context;
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function start(){
 const port=await new Promise(resolve=>{const server=net.createServer();server.listen(0,'127.0.0.1',()=>{const port=server.address().port;server.close(()=>resolve(port));});});
 child=spawn(python,[repo+'/backend/tests/phase8_browser_launcher.py','--port',String(port),'--no-browser','--no-tray'],{cwd:repo,env,windowsHide:true,stdio:['pipe','pipe','pipe']});child.stderr.resume();
 return new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('LAUNCH_TIMEOUT')),30000);child.once('exit',()=>{clearTimeout(timer);reject(Error('LAUNCH_EXIT'));});createInterface({input:child.stdout}).on('line',line=>{try{const data=JSON.parse(line);if(data.browser_url){clearTimeout(timer);resolve(data.browser_url);}}catch{}});});
}
async function stop(){if(browser)await browser.close();if(child&&child.exitCode===null){const stopped=new Promise(r=>child.once('exit',r));child.stdin.write('stop\n');await stopped;}}
const checked=name=>report.checks.push(name);
async function navigate(view){await page.evaluate(view=>{location.hash='#/'+view},view);await page.waitForFunction(view=>state.view===view.split('?')[0],view);await page.locator('#main .loading').waitFor({state:'hidden'});}
async function readyStep(){await page.locator('.step-surface').waitFor();await page.waitForFunction(()=>stepUI.context?.data!=null);}
async function confirmDecision(index,decision,text){await page.locator(`[data-step-decision="${index}"]`).selectOption(decision);if(decision==='MODIFIED')await page.locator(`[data-step-modified="${index}"]`).fill(text);await page.locator(`[data-action="step-review-confirm"][data-index="${index}"]`).click();await page.locator('#step-confirm').waitFor({state:'visible'});assert.equal(await page.evaluate(()=>document.activeElement.id),'step-confirm-cancel');await page.locator('#step-confirm-form button[type="submit"]').click();await page.waitForFunction(()=>!stepUI.operations.get(stepUI.context?.key)?.pending);}
(async()=>{try{
 const url=await start(),base=new URL(url).origin,token=new URLSearchParams(new URL(url).hash.slice(1)).get('session');
 for(let i=0;i<100;i++){try{if((await fetch(base+'/health')).ok)break;}catch{}await pause(100);}
 browser=await chromium.launch({headless:true,executablePath:edge});context=await browser.newContext({viewport:{width:1440,height:1000}});page=await context.newPage();page.setDefaultTimeout(15000);
 const api=async(method,endpoint,data,expected=200)=>{const r=await context.request.fetch(base+'/api/v1'+endpoint,{method,headers:{Authorization:'Bearer '+token,Origin:base},...(data===undefined?{}:{data})});assert.equal(r.status(),expected,endpoint);return r.json();};
 stage='fixtures';const project=await api('POST','/projects',{name:'Step3F fixture'},201),other=await api('POST','/projects',{name:'Other'},201),p='/projects/'+project.id;
 const tasks=[];for(let i=0;i<22;i++)tasks.push(await api('POST',p+'/tasks',{title:('Task '+i+' 日本語 ').repeat(8),priority:i,due_at:new Date(Date.now()-3600000).toISOString()},201));
 await api('PATCH','/tasks/'+tasks[0].id,{status:'BLOCKED'});
 const decision=await api('POST',p+'/decisions',{title:'Draft fixture',decision:'still draft'},201);
 const approval=await api('POST','/decisions/'+decision.id+'/approval-requests',{operation:'ACTIVATE',reason:'fixture'},201);
 const sessions=JSON.parse(execFileSync(python,['-c',seedScript,root,project.id,special],{cwd:repo,env,windowsHide:true,encoding:'utf8'}));
 await page.goto(url);await page.locator('#project-select option[value="'+project.id+'"]').waitFor({state:'attached'});await page.locator('#project-select').selectOption(project.id);
 stage='today-real-write';await navigate('today');await readyStep();await page.getByRole('heading',{name:'プロジェクト全体の判断待ち'}).waitFor();
 assert.equal(await page.locator('[data-row]').count(),20);assert((await page.locator('#main').innerText()).includes('待ち・詰まり'));
 await page.locator('[data-action="step-today-save"]').first().click();await page.getByText('保存を確認しました。',{exact:true}).waitFor();
 const plan=await page.evaluate(()=>({day:stepUI.context.day,timezone:stepUI.context.timezone}));
 let data=await api('GET',p+'/today?date='+plan.day+'&timezone=Asia%2FTokyo');assert.equal(data.saved.length,1);assert.equal(data.saved[0].task_id,tasks[0].id);assert.equal(data.saved[0].revision,1);checked('Today real PUT, task timestamp and integer revision');
 stage='task-target-and-complete';await page.locator('a[href="#/tasks?task_id='+tasks[0].id+'"]').first().click();await page.locator('#detail [data-action="complete"]').waitFor();page.once('dialog',dialog=>dialog.accept());await page.locator('#detail [data-action="complete"]').click();await page.locator('#detail .badge.completed').waitFor();await navigate('today');await readyStep();assert((await page.locator('[data-row="0"]').innerText()).includes('完了'));data=await api('GET',p+'/today?date='+plan.day);assert(data.saved[0].task.completed_at);checked('Task target navigation, existing complete and actual completion time');
 stage='candidate-outside';await navigate('tasks?task_id='+tasks[21].id);await page.locator('#detail a[href^="#/today?"]').click();await readyStep();await page.getByRole('heading',{name:'タスク管理から選んだ対象'}).waitFor();await page.locator('[data-action="step-today-save"]').last().click();await page.getByText('保存を確認しました。',{exact:true}).waitFor();data=await api('GET',p+'/today?date='+plan.day);assert(data.saved.some(row=>row.task_id===tasks[21].id));checked('Task outside candidate limit can be selected without new API');
 stage='review-states';for(const session of sessions){await navigate('ownerReview?session_id='+session);await readyStep();assert.equal(await page.locator('[data-review]').count(),20);}checked('20 proposals in all four AI Session states');
 await navigate('ownerReview?session_id='+sessions[0]);await readyStep();const original=await api('GET',p+'/work-sessions/'+sessions[0]+'/owner-review');
 assert.equal(await page.locator('#main img,#main script,#main a[href*="evil"]').count(),0);
 stage='modified';await confirmDecision(0,'MODIFIED','  Owner修正文 😀\n ');await page.getByText('保存を確認しました。',{exact:true}).waitFor();
 let current=await api('GET',p+'/work-sessions/'+sessions[0]+'/owner-review');assert.equal(current.proposed_actions[0].action_id,special);assert.equal(current.proposed_actions[0].proposal,original.proposed_actions[0].proposal);assert.equal(current.proposed_actions[0].owner_modified_value,'  Owner修正文 😀\n ');assert.equal(current.session.updated_at,original.session.updated_at);assert.equal(current.session.status,'ACTIVE');
 assert.equal((await api('GET','/decisions/'+decision.id)).status,'DRAFT');assert.equal((await api('GET','/approval-requests/'+approval.id)).status,'PENDING');assert.equal((await api('GET','/tasks/'+tasks[1].id)).status,'TODO');checked('MODIFIED exact text, special ID, original proposal, Session time and unrelated entities protected');
 stage='owner-cas';await api('POST',p+'/work-sessions/'+sessions[0]+'/owner-decisions',{action_id:'action-1',decision:'DEFERRED',expected_handoff_revision:current.handoff_revision});await confirmDecision(1,'ACCEPTED');await page.locator('.step-surface .error-panel').waitFor();assert((await page.locator('#main').innerText()).includes('HTTP 409'));assert.equal(await page.locator('[data-action="step-review-confirm"]').first().isDisabled(),true);await page.locator('[data-action="step-refresh"]').click();await page.getByRole('heading',{name:'送信予定値と再取得した現在値の比較'}).waitFor();await confirmDecision(1,'ACCEPTED');await page.getByText('保存を確認しました。',{exact:true}).waitFor();checked('Real CAS409, retained input, explicit GET comparison and reconfirmation');
 stage='unknown-outcome';await page.route('**/owner-decisions',async route=>{await route.fetch();await route.abort('failed');});await confirmDecision(2,'REJECTED');await page.getByText(/保存結果の確認・競合解消/).waitFor();assert((await page.locator('#main').innerText()).includes('結果不明'));await page.unroute('**/owner-decisions');await page.locator('[data-action="step-refresh"]').click();await page.getByRole('heading',{name:'送信予定値と再取得した現在値の比較'}).waitFor();current=await api('GET',p+'/work-sessions/'+sessions[0]+'/owner-review');assert.equal(current.proposed_actions[2].owner_decision,'REJECTED');checked('Lost mutation response after real commit, GET reconciliation without retry');
 stage='timezone-dirty';page.once('dialog',dialog=>dialog.accept());await navigate('today');await readyStep();const stateSelect=page.locator('[data-step-state]').filter({has:page.locator('option[value=HELD]')}).first();await stateSelect.selectOption('HELD');await page.locator('#step-timezone').fill('America/New_York');page.once('dialog',dialog=>dialog.dismiss());await page.locator('[data-action="step-timezone"]').click();assert.equal(await page.evaluate(()=>stepUI.context.timezone),'Asia/Tokyo');page.once('dialog',dialog=>dialog.accept());await page.locator('[data-action="step-timezone"]').click();await page.waitForFunction(()=>stepUI.context?.timezone==='America/New_York'&&stepUI.context?.data);assert.equal(await page.evaluate(()=>stepUI.context.data.saved.length),0);assert.equal(await page.evaluate(()=>stepUI.drafts.size),0);checked('Timezone confirmation and independent plan, no state transfer');
 stage='keyboard-and-mobile';await navigate('ownerReview?session_id='+sessions[1]);await readyStep();await page.setViewportSize({width:390,height:844});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.locator('[data-step-decision="0"]').focus();
 await page.locator('[data-step-decision="0"]').selectOption('MODIFIED');await page.locator('[data-step-modified="0"]').fill('Keyboard修正');await page.locator('[data-action="step-review-confirm"]').first().focus();await page.keyboard.press('Enter');await page.locator('#step-confirm').waitFor({state:'visible'});assert.equal(await page.evaluate(()=>document.activeElement.id),'step-confirm-cancel');await page.keyboard.press('Tab');assert.equal(await page.locator('#step-confirm-form button[type="submit"]').evaluate(el=>el===document.activeElement),true);await page.keyboard.press('Escape');assert.equal(await page.evaluate(()=>document.activeElement.dataset.action),'step-review-confirm');
 assert.equal(await page.locator('#step-confirm').getAttribute('aria-labelledby'),'step-confirm-title');assert.equal(await page.locator('[data-step-modified="0"]').getAttribute('aria-describedby'),'owner-count-0');await page.screenshot({path:path.join(output,'owner-review-390.png'),fullPage:true});
 await page.locator('[data-action="step-review-confirm"]').first().focus();await page.keyboard.press('Enter');await page.locator('#step-confirm').waitFor({state:'visible'});await page.keyboard.press('Tab');await page.keyboard.press('Enter');await page.getByText('保存を確認しました。',{exact:true}).waitFor();assert.equal(await page.evaluate(()=>document.activeElement.id),'step-result');
 assert.equal(await page.locator('.step-surface input,.step-surface select,.step-surface textarea').evaluateAll(els=>els.filter(el=>!document.querySelector('label[for="'+el.id+'"]')).length),0);
page.once('dialog',dialog=>dialog.accept());await navigate('today');await readyStep();assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.screenshot({path:path.join(output,'today-390.png'),fullPage:true});
 checked('390px long20, keyboard dialog focus/escape/save/result and ARIA associations');
 stage='read-errors';for(const status of [401,403,404,409,421,422,500]){await page.route('**/owner-review',route=>route.fulfill({status,contentType:'application/json',body:JSON.stringify({error:{message:'SQL private token path',request_id:'edge-safe'}})}));await navigate('ownerReview?session_id='+sessions[2]);await page.getByText('HTTP '+status,{exact:true}).waitFor();assert(!(await page.locator('#main').innerText()).includes('SQL private'));await page.unroute('**/owner-review');await navigate('today');await readyStep();}checked('Edge safe HTTP error display, no raw server message');
 stage='native-zoom';await page.setViewportSize({width:1440,height:1000});const profile=path.join(root,'zoom-profile');fs.mkdirSync(path.join(profile,'Default'),{recursive:true});fs.writeFileSync(path.join(profile,'Default','Preferences'),JSON.stringify({partition:{default_zoom_level:{x:Math.log(2)/Math.log(1.2)}}}));
 const zoom=await chromium.launchPersistentContext(profile,{headless:false,executablePath:edge,viewport:null,args:['--window-size=1440,1000']});
 try{const zp=await zoom.newPage();await zp.goto(url);await zp.locator('#project-select option[value="'+project.id+'"]').waitFor({state:'attached'});await zp.locator('#project-select').selectOption(project.id);report.native_zoom=[];
 for(const view of ['today','ownerReview?session_id='+sessions[3]]){await zp.evaluate(view=>location.hash='#/'+view,view);await zp.locator('.step-surface').waitFor();await zp.waitForFunction(()=>stepUI.context?.data);const metrics=await zp.evaluate(()=>({dpr:devicePixelRatio,width:innerWidth,scroll:document.documentElement.scrollWidth}));assert.equal(metrics.dpr,2);assert(metrics.scroll<=metrics.width);await zp.waitForFunction(()=>document.getElementById('sidebar').getBoundingClientRect().right<=1);await zp.locator('[data-action="step-refresh"]').focus();await zp.keyboard.press('Enter');await zp.getByText('現在値を再取得しました。入力と比較してから操作してください。',{exact:true}).waitFor();assert.equal(await zp.evaluate(()=>document.activeElement.id),'step-result');const cdp=await zoom.newCDPSession(zp);const shot=await cdp.send('Page.captureScreenshot',{fromSurface:true,captureBeyondViewport:false});fs.writeFileSync(path.join(output,view.startsWith('today')?'today-200.png':'owner-review-200.png'),Buffer.from(shot.data,'base64'));await cdp.detach();report.native_zoom.push({view:view.split('?')[0],...metrics});}
 }finally{await zoom.close();}checked('Real headed Edge 200% measured DPR2, no overflow and keyboard refresh');
 stage='restore-maintenance';await navigate('ownerReview?session_id='+sessions[3]);await readyStep();await page.locator('[data-action="step-review-confirm"]').first().click();await page.evaluate(()=>{state.restoreBlock={restart_required:true};restoreBlocking();});assert.equal(await page.locator('#step-confirm').isVisible(),false);assert.equal(await page.locator('#sidebar').evaluate(el=>el.inert),true);assert.equal(await page.locator('[data-action="step-review-confirm"]').count(),0);checked('Restore closes confirmation and blocks ordinary UI');
 // Exercise the actual lease boundary using only this disposable fixture root.
 fs.writeFileSync(path.join(root,'runtime','restore-state.json'),'{}');
 const blocked=await context.request.get(base+'/api/v1'+p+'/work-sessions/'+sessions[3]+'/owner-review',{headers:{Authorization:'Bearer '+token}});assert.equal(blocked.status(),409);
 await page.reload();await page.getByRole('heading',{name:'復旧が必要です',exact:true}).waitFor();checked('Actual Restore marker denies real API and reload enters common blocking screen');
 report.status='PASS';fs.writeFileSync(path.join(output,'phase10-write-edge-results.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 }catch(error){if(page)await page.screenshot({path:path.join(output,'step3f-failure.png'),fullPage:true}).catch(()=>{});report.status='FAIL';report.stage=stage;report.error=error.code||error.name;fs.writeFileSync(path.join(output,'phase10-write-edge-results.json'),JSON.stringify(report,null,2));console.error(JSON.stringify({status:'FAIL',stage,error:report.error,actual:error.actual,expected:error.expected}));process.exitCode=1;}
 finally{await stop();}
})();
