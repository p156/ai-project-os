// Owner-requested UI revision: real API, isolated fixture, explicit dialog handling.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),net=require('node:net');
const {spawn,execFileSync}=require('node:child_process');
const {createInterface}=require('node:readline');
const {chromium}=require(process.env.AI_PROJECT_OS_PLAYWRIGHT_PATH||'playwright');
const repo=path.resolve(__dirname,'../..'),python=process.env.AI_PROJECT_OS_TEST_PYTHON||'python';
const output=process.env.AI_PROJECT_OS_ACCEPTANCE_REPORT_DIR;
assert(output,'An explicit evidence directory is required');fs.mkdirSync(output,{recursive:true});
const root=fs.mkdtempSync(path.join(process.env.AI_PROJECT_OS_TEST_PARENT||os.tmpdir(),'owner-revision-'));
const env={...process.env,PYTHONPATH:repo+'/backend',PYTHONDONTWRITEBYTECODE:'1',AI_PROJECT_OS_DATA_DIR:root};
const seed=`import json,sys
from pathlib import Path
from uuid import UUID
from app.infrastructure.db import create_sqlite_engine,make_session_factory
from app.application.work_sessions import WorkSessionService
e=create_sqlite_engine(Path(sys.argv[1])/'data'/'project-os.sqlite3');s=WorkSessionService(make_session_factory(e))
w=s.start_session(UUID(sys.argv[2]),actor_type='AI_AGENT',actor_name='UI fixture',purpose='資料の比較')
s.record_handoff(w.id,{'schema_version':1,'proposed_actions':[{'action_id':'pending','proposal':'検証を追加する'},{'action_id':'legacy','proposal':'過去の保留提案'}],'next_action':'仕様の確認結果をメモへ反映する <img src=x>','resume_point':{'position':'調査メモの第2節','state':'下書き'}})
s.fail_session(w.id,'確認待ち');print(json.dumps({'session':str(w.id)}));e.dispose()`;
let child,browser,page,stage='start';const report={scope:'Owner UI revision technical regression; not 7D/7E',checks:[]};
const checked=name=>report.checks.push(name);
async function start(){
 const port=await new Promise(r=>{const s=net.createServer();s.listen(0,'127.0.0.1',()=>{const p=s.address().port;s.close(()=>r(p));});});
 child=spawn(python,[repo+'/backend/tests/phase8_browser_launcher.py','--port',String(port),'--no-browser','--no-tray'],{cwd:repo,windowsHide:true,env,stdio:['pipe','pipe','pipe']});child.stderr.resume();
 return new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('START_TIMEOUT')),30000);createInterface({input:child.stdout}).on('line',line=>{try{const d=JSON.parse(line);if(d.browser_url){clearTimeout(timer);resolve(d.browser_url);}}catch{}});});
}
async function go(view){await page.evaluate(v=>location.hash='#/'+v,view);await page.locator('#main .loading').waitFor({state:'hidden'});}
(async()=>{try{
 const url=await start(),base=new URL(url).origin,token=new URLSearchParams(new URL(url).hash.slice(1)).get('session');
 browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
 const context=await browser.newContext({viewport:{width:1440,height:1000}});page=await context.newPage();page.setDefaultTimeout(12000);
 const api=async(method,endpoint,data)=>{const r=await context.request.fetch(base+'/api/v1'+endpoint,{method,headers:{Authorization:'Bearer '+token,Origin:base},...(data?{data}:{})});assert(r.ok(),endpoint+' '+r.status());return r.json();};
 stage='seed';const project=await api('POST','/projects',{name:'優先度と表示の合成確認'}),p='/projects/'+project.id;
 const first=await api('POST',p+'/tasks',{title:'先に選んだ低優先Task',priority:9,due_at:'2026-01-01T00:00:00Z'});
 const higher=await api('POST',p+'/tasks',{title:'後から選んだ高優先Task',priority:1});
 const ids=JSON.parse(execFileSync(python,['-c',seed,root,project.id],{env,cwd:repo,windowsHide:true,encoding:'utf8'}));
 const day=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Tokyo'}).format(new Date()),query='?date='+day+'&timezone=Asia%2FTokyo';
 for(const task of [first,higher])await api('PUT',p+'/today/'+day+'/tasks/'+task.id,{timezone:'Asia/Tokyo',state:'SELECTED',expected_revision:0,expected_task_updated_at:task.updated_at});
 let review=await api('GET',p+'/work-sessions/'+ids.session+'/owner-review');
 await api('POST',p+'/work-sessions/'+ids.session+'/owner-decisions',{action_id:'legacy',decision:'DEFERRED',expected_handoff_revision:review.handoff_revision});
 await page.goto(url);await page.locator('#project-select').selectOption(project.id);await page.locator('#top-action h3').waitFor();
 stage='priority';assert.equal(await page.locator('#top-action h3').innerText(),higher.title);
 const today=await api('GET',p+'/today'+query),top=await api('GET',p+'/top-action'+query);
 assert.deepEqual(today.saved.map(x=>x.task_id),[higher.id,first.id]);assert.equal(top.selection_method,'TODAY_PRIORITY_ORDER');
 assert.deepEqual(today.candidates.map(x=>x.task.id),[higher.id,first.id]);
 await go('today');await page.locator('[data-row] h3').first().waitFor();assert.equal(await page.locator('[data-row] h3').first().innerText(),higher.title);
 checked('Candidates, selected tasks and Top all use priority; saved sequence and overdue do not override it');
 stage='save-and-reorder';
 const newest=await api('POST',p+'/tasks',{title:'今選ぶ最優先Task',priority:0});
 await page.locator('[data-action="step-refresh"]').click();
 const newestRow=page.locator('[data-row]').filter({has:page.getByRole('heading',{name:newest.title,exact:true})});
 await newestRow.locator('[data-action="step-today-save"]').click();
 await page.getByText('保存を確認しました。',{exact:true}).waitFor();
 assert.equal(await page.locator('[data-row] h3').first().innerText(),newest.title);
 const savedNow=await api('GET',p+'/today'+query);
 assert.deepEqual(savedNow.saved.map(x=>x.task_id),[newest.id,higher.id,first.id]);
 checked('Selecting a new higher-priority Task immediately re-fetches and displays canonical order without reload');
 stage='proposal-options';await go('ownerReview?session_id='+ids.session);await page.locator('[data-step-decision="0"]').waitFor();
 assert.deepEqual(await page.locator('[data-step-decision="0"] option').evaluateAll(xs=>xs.map(x=>x.value)),['ACCEPTED','MODIFIED','REJECTED']);
 assert((await page.locator('#main').innerText()).includes('過去の保留: 1件'));
 await page.locator('details').nth(1).locator('summary').click();
 assert((await page.locator('details').nth(1).innerText()).includes('保留'));
 checked('Three new decision choices; legacy deferred state and history remain reviewable');
 stage='roundtrip';let dialogs=0;page.on('dialog',async d=>{dialogs++;await d.dismiss();});
 await page.locator('[data-step-decision="0"]').selectOption('MODIFIED');await page.locator('[data-step-decision="0"]').selectOption('ACCEPTED');
 assert.equal(await page.evaluate(()=>stepDirty()),false);
 const link=page.getByRole('link',{name:'同じ作業記録の作業再開へ',exact:true});
 assert(await link.evaluate(x=>x.classList.contains('action-link')));await link.focus();await page.keyboard.press('Enter');await page.getByRole('heading',{name:'再開地点',exact:true}).waitFor();assert.equal(dialogs,0);
 checked('Selection roundtrip navigates with Enter without a phantom unsaved confirmation');
 stage='action-hierarchy';const action=page.locator('.next-action-panel');
 assert.equal(await action.locator('.next-action-text').innerText(),'仕様の確認結果をメモへ反映する <img src=x>');
 assert.equal(await action.locator('img').count(),0);
 const metrics=await action.evaluate(x=>{const p=x.querySelector('.next-action-text'),n=x.querySelector('.action-note');return {before:!!(p.compareDocumentPosition(n)&Node.DOCUMENT_POSITION_FOLLOWING),weight:getComputedStyle(p).fontWeight,size:parseFloat(getComputedStyle(p).fontSize),note:parseFloat(getComputedStyle(n).fontSize)};});
 assert(metrics.before&&Number(metrics.weight)>=700&&metrics.size>metrics.note);report.action_hierarchy=metrics;
 checked('Concrete action precedes smaller non-execution/non-decision notes and keeps HTML literal');
 stage='dirty-confirm';await go('ownerReview?session_id='+ids.session);await page.locator('[data-step-decision="0"]').selectOption('MODIFIED');await page.locator('[data-step-modified="0"]').fill('未保存の修正文');
 await page.getByRole('link',{name:'同じ作業記録の作業再開へ',exact:true}).click();await page.waitForTimeout(100);assert.equal(dialogs,1);assert.equal(await page.locator('[data-step-modified="0"]').inputValue(),'未保存の修正文');
 page.removeAllListeners('dialog');page.once('dialog',async d=>{assert.equal(d.type(),'confirm');await d.accept();});
 await page.getByRole('link',{name:'同じ作業記録の作業再開へ',exact:true}).click();await page.getByRole('heading',{name:'再開地点',exact:true}).waitFor();
 checked('Real unsaved correction still confirms; Cancel retains it and OK navigates');
 stage='html-confirm';await go('ownerReview?session_id='+ids.session);await page.locator('[data-action="step-review-confirm"]').first().focus();await page.keyboard.press('Enter');
 await page.locator('#step-confirm').waitFor({state:'visible'});assert.equal(await page.evaluate(()=>document.activeElement.id),'step-confirm-cancel');
 await page.keyboard.press('Escape');assert.equal(await page.locator('#step-confirm').evaluate(x=>x.open),false);assert.equal(await page.evaluate(()=>document.activeElement.dataset.action),'step-review-confirm');
 review=await api('GET',p+'/work-sessions/'+ids.session+'/owner-review');assert.equal(review.proposed_actions[0].owner_decision,'PENDING');assert.equal(review.proposed_actions[1].owner_decision,'DEFERRED');
 checked('HTML save confirmation opens with keyboard; Escape restores focus and never saves');
 stage='mobile';await page.setViewportSize({width:390,height:844});await go('resume?session_id='+ids.session);assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.screenshot({path:path.join(output,'resume-390.png'),fullPage:true});
 await go('ownerReview?session_id='+ids.session);assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));const rect=await page.getByRole('link',{name:'同じ作業記録の作業再開へ',exact:true}).boundingBox();assert(rect.height>=44);
 checked('390px action/notes and button links reflow with a 44px minimum target');
 report.status='PASS';
 }catch(e){report.status='FAIL';report.stage=stage;report.error={name:e.name,message:e.message};if(page)await page.screenshot({path:path.join(output,'failure.png'),fullPage:true}).catch(()=>{});process.exitCode=1;
 }finally{if(browser)await browser.close();if(child&&child.exitCode===null){const end=new Promise(r=>child.once('exit',r));child.stdin.write('stop\n');await end;}fs.writeFileSync(path.join(output,'usability-results.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));}})();
