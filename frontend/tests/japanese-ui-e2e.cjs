const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),net=require('node:net');
const {spawn,execFileSync}=require('node:child_process');
const {createInterface}=require('node:readline');
const {chromium}=require(process.env.AI_PROJECT_OS_PLAYWRIGHT_PATH||'playwright');
const repo=path.resolve(__dirname,'../..');
const root=fs.mkdtempSync(path.join(os.tmpdir(),'step3g-ui-preview-'));
const env={...process.env,PYTHONPATH:repo+'/backend',AI_PROJECT_OS_DATA_DIR:root};
let child,browser;
(async()=>{
 const port=await new Promise(r=>{let s=net.createServer();s.listen(0,'127.0.0.1',()=>{let p=s.address().port;s.close(()=>r(p));});});
 child=spawn('python',[repo+'/backend/tests/phase8_browser_launcher.py','--port',String(port),'--no-browser','--no-tray'],{cwd:repo,env,windowsHide:true,stdio:['pipe','pipe','pipe']});child.stderr.resume();
 const url=await new Promise((r,j)=>{let t=setTimeout(()=>j(Error('timeout')),30000);createInterface({input:child.stdout}).on('line',l=>{try{let d=JSON.parse(l);if(d.browser_url){clearTimeout(t);r(d.browser_url);}}catch{}});});
 const base=new URL(url).origin,token=new URLSearchParams(new URL(url).hash.slice(1)).get('session');
 for(let i=0;i<100;i++){try{if((await fetch(base+'/health')).ok)break;}catch{}await new Promise(r=>setTimeout(r,100));}
 const api=async(method,p,data)=>{let r=await fetch(base+'/api/v1'+p,{method,headers:{Authorization:'Bearer '+token,Origin:base,...(data?{'Content-Type':'application/json'}:{})},...(data?{body:JSON.stringify(data)}:{})});if(!r.ok)throw Error('fixture '+method+' '+p+' '+r.status);return r.json();};
 const p=await api('POST','/projects',{name:'最新UI確認・架空プロジェクト'});
 const due=new Date(Date.now()-3600000).toISOString();
 const t=await api('POST','/projects/'+p.id+'/tasks',{title:'公開用の資料を点検する',priority:1,due_at:due});
 const b=await api('POST','/projects/'+p.id+'/tasks',{title:'担当者からの回答を待つ',priority:2,due_at:due});
 await api('PATCH','/tasks/'+b.id,{status:'BLOCKED'});
 const seed=`from pathlib import Path
from uuid import UUID
from app.infrastructure.db import create_sqlite_engine,make_session_factory
from app.application.work_sessions import WorkSessionService
import sys
e=create_sqlite_engine(Path(sys.argv[1])/'data'/'project-os.sqlite3')
s=WorkSessionService(make_session_factory(e))
w=s.start_session(UUID(sys.argv[2]),actor_type='AI_AGENT',actor_name='Fixture AI',purpose='公開用の資料を整理する')
s.record_handoff(w.id,{'schema_version':1,'completed':['資料の比較表を作成した'],'blocked':['担当者の回答待ち'],'owner_judgement_needed':['比較表の追記案を採用するか判断してください'],'proposed_actions':[{'action_id':'proposal-1','proposal':'比較表に評価結果の列を追加する'}],'next_action':'回答を確認して比較表に反映する','resume_point':{'position':{'summary':'公開用資料の比較表'},'state':{'summary':'3行目の比較結果を記入したところ'}}})
s.fail_session(w.id,'担当者の回答待ち')
e.dispose()`;
 execFileSync('python',['-c',seed,root,p.id],{env,windowsHide:true,stdio:'pipe'});
 const day=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Tokyo',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
 await api('PUT','/projects/'+p.id+'/today/'+day+'/tasks/'+t.id,{state:'SELECTED',expected_revision:0,expected_task_updated_at:t.updated_at});
 const assert=require('node:assert/strict'),crypto=require('node:crypto');
 const output=process.env.AI_PROJECT_OS_ACCEPTANCE_REPORT_DIR;assert(output);fs.mkdirSync(output,{recursive:true});
 const report={checks:[],layouts:[],residual:[],screens:[],status:'RUNNING'};
 const goal=await api('POST','/projects/'+p.id+'/goals',{title:'原文 English Goal ACTIVE'});
 const decision=await api('POST','/projects/'+p.id+'/decisions',{title:'原文 English Decision',decision:'原文 English decision body'});
 await api('POST','/decisions/'+decision.id+'/approval-requests',{operation:'ACTIVATE',reason:'原文 English reason'});
 await api('POST','/projects/'+p.id+'/contexts',{title:'原文 English Context',type:'RESEARCH',content:'原文 English content',goal_id:goal.id});
 await api('POST','/projects/'+p.id+'/notes',{title:'原文 English Note',content:'原文 English memo'});
 const upload=new FormData();upload.append('file',new Blob(['原文 English file content']),'original-English.txt');
 const uploaded=await fetch(base+'/api/v1/projects/'+p.id+'/artifacts',{method:'POST',headers:{Authorization:'Bearer '+token,Origin:base},body:upload});assert(uploaded.ok);
 const backup=await api('POST','/backups',{});
 const resume=await api('GET','/projects/'+p.id+'/resume');const sessionId=resume.previous_work_session.id;
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'step3g-jp-native-'));
 const options={headless:false,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',viewport:null,args:['--window-size=1280,900']};
 let context=await chromium.launchPersistentContext(profile,options);browser={close:()=>context.close()};
 let page,cdp,windowId;
 async function connect(){page=context.pages()[0]||await context.newPage();page.setDefaultTimeout(15000);await page.goto(url);await page.locator('#project-select option[value="'+p.id+'"]').waitFor({state:'attached'});await page.locator('#project-select').selectOption(p.id);await page.locator('#main .loading').waitFor({state:'hidden'});cdp=await context.newCDPSession(page);({windowId}=await cdp.send('Browser.getWindowForTarget'));}
 await connect();
 for(const asset of ['app.js','app.css'])assert.equal(crypto.createHash('sha256').update(await (await fetch(base+'/static/'+asset)).text()).digest('hex'),crypto.createHash('sha256').update(fs.readFileSync(repo+'/frontend/'+asset)).digest('hex'));
 const routes=['dashboard','today','resume','ownerReview?session_id='+sessionId,'projects','goals','tasks','decisions','contexts','notes','artifacts','activity','search','preview','approvals','backups'];
 async function navigate(route){await page.evaluate(route=>location.hash='#/'+route,route);await page.locator('#main .loading').waitFor({state:'hidden'});await page.waitForTimeout(80);}
 async function capture(label){const shot=await cdp.send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(output,label+'.png'),Buffer.from(shot.data,'base64'));}
 async function measure(label){await page.waitForTimeout(250);const data=await page.evaluate(()=>({width:innerWidth,height:innerHeight,dpr:devicePixelRatio,client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,main:document.querySelector('#main').getBoundingClientRect().toJSON(),mainOverflow:getComputedStyle(document.querySelector('#main')).overflowY,active:document.activeElement.id}));const {bounds}=await cdp.send('Browser.getWindowBounds',{windowId});report.layouts.push({label,...data,bounds});assert(data.scroll<=data.width,label+' horizontal overflow');await capture(label);return data;}
 async function audit(label){
  const data=await page.evaluate(()=>{
   const walker=document.createTreeWalker(document.querySelector('#main'),NodeFilter.SHOW_TEXT);let node;const rows=[];
   while(node=walker.nextNode()){if(!node.textContent.trim()||!node.parentElement.getClientRects().length)continue;const text=node.textContent.trim();if(/[A-Za-z]{3,}/.test(text))rows.push({text,tag:node.parentElement.tagName,technical:!!node.parentElement.closest('pre,code,.request-id')});}
   const names=[...document.querySelectorAll('#main [aria-label],#main [placeholder]')].map(e=>e.getAttribute('aria-label')||e.getAttribute('placeholder'));
   return{rows,names};
  });report.residual.push({label,...data});
 }
 async function allScreens(label){
  for(const route of routes){await navigate(route);const name=route.split('?')[0];
   if(['projects','goals','tasks','decisions','contexts','notes','artifacts','activity'].includes(name)){const first=page.locator('#main .record[data-action="select"]').first();if(await first.count()){await first.click();await page.waitForTimeout(80);}}
   if(name==='approvals'){await page.locator('[data-action="approval-select"]').first().click();await page.getByRole('heading',{name:'承認内容の確認'}).waitFor();}
   if(name==='backups'){await page.locator('[data-action="backup-select"][data-id="'+backup.backup_id+'"]').click();await page.getByRole('heading',{name:'バックアップの詳細'}).waitFor();}
   await measure(label+'-'+name);await audit(label+'-'+name);report.screens.push({label,route});
  }
 }
 try{
  await cdp.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'normal',width:1280,height:900,left:20,top:20}});await navigate('resume');const normal=await measure('100-normal');assert.equal(normal.dpr,1);
  await allScreens('100-normal');
  for(const view of ['projects','goals','tasks','decisions','contexts','notes','artifacts']){await navigate(view);const trigger=page.locator('#main [data-action="new"]');await trigger.click();await page.locator('#editor').waitFor({state:'visible'});assert(await page.locator('#editor label').count());assert.equal(await page.locator('#editor').evaluate(e=>e.contains(document.activeElement)),true);await capture('editor-'+view);await page.keyboard.press('Escape');assert.equal(await page.locator('#editor').isVisible(),false);assert.equal(await trigger.evaluate(e=>document.activeElement===e),true);}
  report.checks.push('全作成フォームの日本語ラベル、実キーボードEscapeとフォーカス復帰');
  await navigate('resume');await page.locator('#main').focus();await page.keyboard.press('Tab');assert.equal(await page.evaluate(()=>document.activeElement.dataset.action),'read-refresh');const outline=await page.locator('[data-action="read-refresh"]').evaluate(e=>({style:getComputedStyle(e).outlineStyle,width:getComputedStyle(e).outlineWidth}));assert.notEqual(outline.style,'none');report.checks.push('実キーボードTab、フォーカス可視性、mainのaria-live');assert.equal(await page.locator('#main').getAttribute('aria-live'),'polite');
  const mutations=[];const watch=r=>{if(r.url().startsWith(base+'/api/v1')&&!['GET','HEAD'].includes(r.method()))mutations.push(r.method());};page.on('request',watch);await navigate('dashboard');await navigate('resume');assert.equal(mutations.length,0);page.off('request',watch);report.checks.push('Dashboard/Resume実画面のGET-only');
  await cdp.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'maximized'}});const max=await measure('100-maximized');assert(max.width>normal.width);await page.reload();await page.getByRole('heading',{name:'再開地点'}).waitFor();assert.equal((await measure('100-maximized-reload')).width,max.width);await cdp.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'normal'}});assert.equal((await measure('100-restored')).width,normal.width);
  await context.close();const prefFile=path.join(profile,'Default','Preferences');const prefs=JSON.parse(fs.readFileSync(prefFile));prefs.partition=prefs.partition||{};prefs.partition.default_zoom_level={x:Math.log(2)/Math.log(1.2)};fs.writeFileSync(prefFile,JSON.stringify(prefs));context=await chromium.launchPersistentContext(profile,options);await connect();await navigate('resume');const zoom=await measure('200-normal');assert.equal(zoom.dpr,2);assert(Math.abs(zoom.width*2-normal.width)<=1);
  await cdp.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'maximized'}});const zoomMax=await measure('200-maximized');await page.reload();await page.getByRole('heading',{name:'再開地点'}).waitFor();assert.equal((await measure('200-maximized-reload')).width,zoomMax.width);await cdp.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'normal'}});assert.equal((await measure('200-restored')).width,zoom.width);
  await cdp.send('Browser.setWindowBounds',{windowId,bounds:{width:804,height:900}});assert.equal((await measure('200-css390')).width,390);await allScreens('200-css390');
  await navigate('tasks');await page.locator('#menu-toggle').focus();await page.keyboard.press('Enter');assert.equal(await page.locator('#menu-toggle').getAttribute('aria-expanded'),'true');await page.keyboard.press('Enter');assert.equal(await page.locator('#menu-toggle').getAttribute('aria-expanded'),'false');
  await page.locator('#main [data-action="new"]').click();await page.locator('#editor').waitFor({state:'visible'});assert.equal(await page.locator('#editor').evaluate(e=>e.scrollWidth<=e.clientWidth),true);await page.keyboard.press('Escape');await page.locator('#editor').waitFor({state:'hidden'});report.checks.push('実200%かつ390 CSS px、全通常画面に横スクロールなし、メニューとダイアログを操作可能');
  await navigate('backups');await page.locator('[data-action="backup-select"]').first().click();await page.locator('[data-action="restore-validate"]').click();await page.getByRole('heading',{name:'復元内容の確認'}).waitFor();assert.equal(await page.locator('[data-action="restore-execute"]').isDisabled(),true);await capture('restore-review-200-css390');await audit('restore-review-200-css390');await page.locator('[data-action="restore-cancel"]').focus();await page.keyboard.press('Enter');assert.equal(await page.evaluate(()=>document.activeElement.dataset.action),'restore-validate');report.checks.push('復元確認の日本語・同意前無効・取消とフォーカス復帰');
  report.status='PASS';
 }catch(e){report.status='FAIL';report.error={name:e.name,message:e.message};await capture('failure').catch(()=>{});process.exitCode=1;}
 fs.writeFileSync(path.join(output,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,checks:report.checks,screens:report.screens.length,layouts:report.layouts.length,error:report.error}));
 await browser.close();child.stdin.write('stop\n');
})().catch(async e=>{console.log('OWNER_EVALUATION_ERROR '+e.name+' '+e.message+' '+(e.stack||'').split('\n').slice(1,3).join(' '));if(browser)await browser.close();if(child)child.stdin.write('stop\n');process.exitCode=1;});
