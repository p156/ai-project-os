// Developer-only real Launcher acceptance. Bootstrap credentials stay in pipe/memory.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const net = require('node:net');
const {spawn, execFileSync} = require('node:child_process');
const {createInterface} = require('node:readline');
const {chromium} = require(process.env.AI_PROJECT_OS_PLAYWRIGHT_PATH || 'playwright');
const repo = path.resolve(__dirname, '../..');
const python = process.env.AI_PROJECT_OS_TEST_PYTHON || 'python';
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'ai-project-os-step6-'));
const output = process.env.AI_PROJECT_OS_ACCEPTANCE_REPORT_DIR;
let child, browser, page, stage = 'start';
const report = {};
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
async function start() {
  const port = await new Promise(resolve => {
    const s = net.createServer(); s.listen(0, '127.0.0.1', () => {
      const p = s.address().port; s.close(() => resolve(p));
    });
  });
  child = spawn(python, [path.join(repo, 'backend/tests/phase8_browser_launcher.py'),
    '--port', String(port), '--no-browser', '--no-tray'], {cwd: repo, windowsHide: true,
    env: {...process.env, PYTHONPATH: path.join(repo, 'backend'), AI_PROJECT_OS_DATA_DIR: root},
    stdio: ['pipe', 'pipe', 'pipe']});
  child.stderr.resume(); // Do not persist launcher logs/credentials.
  const url = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('LAUNCH_TIMEOUT')), 30000);
    createInterface({input: child.stdout}).on('line', line => {
      try {const data = JSON.parse(line); if(data.browser_url) {clearTimeout(timer); resolve(data.browser_url);}} catch {}
    });
    child.once('exit', () => {clearTimeout(timer); reject(new Error('LAUNCH_EXIT'));});
  });
  const base = new URL(url).origin;
  for (let i=0; i<100; i++) {
    try {if((await fetch(base)).ok) return {url, base};} catch {}
    await pause(100);
  }
  throw new Error('SERVER_NOT_READY');
}
async function stop() {
  if(!child || child.exitCode !== null) return;
  const processToStop = child;
  const exited = new Promise(resolve => processToStop.once('exit', resolve));
  processToStop.stdin.write('stop\n');
  const timer = setTimeout(() => processToStop.kill(), 10000);
  await exited; clearTimeout(timer); child = null;
}
function audit(action, id) {
  return JSON.parse(execFileSync(python, [path.join(repo, 'backend/tests/phase8_browser_audit.py'),
    action, root, id], {cwd: repo, windowsHide: true,
    env: {...process.env, PYTHONPATH: path.join(repo, 'backend')}, encoding: 'utf8'}));
}
(async () => {
  try {
    let launch = await start();
    browser = await chromium.launch({headless: true, executablePath: process.env.AI_PROJECT_OS_EDGE_PATH ||
      'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
    const context = await browser.newContext({viewport: {width:390,height:844}});
    page = await context.newPage();
    page.setDefaultTimeout(15000);
    const navigate = async view => {
      const link=page.locator('a[data-view="'+view+'"]');
      const menu=page.locator('#menu-toggle');
      if(await menu.isVisible() && await menu.getAttribute('aria-expanded')==='false') await menu.click();
      await link.click();
    };
    let token = new URLSearchParams(new URL(launch.url).hash.slice(1)).get('session');
    const oldToken = token;
    const consoleMessages=[];
    page.on('console', msg => consoleMessages.push(msg.text()));
    const api = async (method, endpoint, data, multipart) => {
      const response = await context.request.fetch(launch.base+'/api/v1'+endpoint, {
        method, headers:{Authorization:'Bearer '+token, Origin:launch.base},
        ...(data ? {data} : {}), ...(multipart ? {multipart} : {})});
      assert(response.ok(), method+' '+endpoint+' status '+response.status());
      return response.json();
    };
    const upload = (endpoint, name, content) => api('POST', endpoint, null,
      {file:{name, mimeType:'application/octet-stream', buffer:Buffer.from(content)}});
    await page.goto(launch.url);
    await page.waitForFunction(() => !location.hash.includes('session='));
    await page.locator('#main h1').waitFor();
    stage='seed';
    const project = await api('POST','/projects',{name:'Phase8 Gate'});
    const p='/projects/'+project.id;
    const goal=await api('POST',p+'/goals',{title:'Gate Goal'});
    const task=await api('POST',p+'/tasks',{title:'before backup',goal_id:goal.id});
    const decision=await api('POST',p+'/decisions',{title:'Gate Decision',decision:'snapshot',goal_id:goal.id});
    const contextRow=await api('POST',p+'/contexts',{type:'REFERENCE',title:'Gate Context',content:'body',goal_id:goal.id,task_id:task.id});
    const note=await api('POST',p+'/notes',{title:'Gate Note',content:'Inbox'});
    const approval=await api('POST','/decisions/'+decision.id+'/approval-requests',{operation:'ACTIVATE',reason:'Gate Review'});
    stage='approval-ui';
    await page.reload(); await page.locator('#main h1').waitFor();
    await navigate('approvals');
    await page.locator('[data-action="approval-select"][data-id="'+approval.id+'"]').click();
    await page.getByRole('heading',{name:'Approval Review',exact:true}).waitFor();
    const approvedResponse=page.waitForResponse(r=>r.url().endsWith('/approve') && r.request().method()==='POST');
    page.once('dialog',dialog=>dialog.accept());
    await page.locator('[data-action="approval-approve"][data-id="'+approval.id+'"]').click();
    assert.equal((await (await approvedResponse).json()).status,'EXECUTED');
    assert.equal((await api('GET','/decisions/'+decision.id)).status,'ACTIVE');
    report.owner_approval_ui_review_and_execute=true;
    const uploaded=await upload(p+'/artifacts','past.bin','past-version');
    const artifact=uploaded.artifact || uploaded;
    await upload('/artifacts/'+artifact.id+'/versions','current.bin','current-version');
    const endpoints=[p, '/goals/'+goal.id,'/tasks/'+task.id,'/decisions/'+decision.id,
      '/contexts/'+contextRow.id,'/notes/'+note.id,'/approval-requests/'+approval.id,
      '/artifacts/'+artifact.id,'/artifacts/'+artifact.id+'/versions',p+'/activities?limit=200'];
    const snapshot = () => Promise.all(endpoints.map(endpoint=>api('GET',endpoint)));
    const before=await snapshot();
    await page.reload(); await page.locator('#main h1').waitFor();
    stage='create';
    await navigate('backups');
    const createdResponse=page.waitForResponse(r=>r.url().endsWith('/api/v1/backups') && r.request().method()==='POST');
    await page.getByRole('button',{name:'Create Backup Now',exact:true}).click();
    const backup=await (await createdResponse).json();
    await page.locator('[data-action="backup-select"][data-id="'+backup.backup_id+'"]').waitFor();
    await api('PATCH','/tasks/'+task.id,{title:'after backup'});
    const after=await snapshot();
    stage='invalid';
    const invalid=audit('invalid',backup.backup_id);
    await page.reload();
    await page.locator('[data-action="backup-select"][data-id="'+invalid.backup_id+'"]').click();
    await page.getByRole('button',{name:'Validate for Restore',exact:true}).click();
    await page.getByText('INVALID — Restoreできません',{exact:true}).waitFor();
    assert.equal(await page.locator('[data-action="restore-execute"]').count(),0);
    assert.deepEqual(await snapshot(),after);
    report.invalid_refused_without_mutation=true;
    stage='review';
    await page.getByRole('button',{name:'Cancel / Backup Detail',exact:true}).click();
    await page.locator('[data-action="backup-select"][data-id="'+backup.backup_id+'"]').click();
    await page.getByRole('button',{name:'Validate for Restore',exact:true}).click();
    await page.locator('#restore-confirm').waitFor();
    assert(await page.getByRole('button',{name:'Restore this Backup',exact:true}).isDisabled());
    assert.equal(await page.locator('.restore-review').evaluate(el=>el===document.activeElement),true);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    if(output) await page.screenshot({path:path.join(output,'browser-review-390.png'),fullPage:true});
    await page.locator('#restore-confirm').focus(); await page.keyboard.press('Space');
    await page.keyboard.press('Tab');
    assert.equal(await page.locator('[data-action="restore-execute"]').evaluate(el=>el===document.activeElement),true);
    const restoredResponse=page.waitForResponse(r=>r.url().endsWith('/restore') && r.request().method()==='POST');
    stage='restore'; await page.keyboard.press('Enter');
    const restored=await (await restoredResponse).json();
    assert.equal(restored.status,'COMPLETED'); assert.equal(restored.restart_required,true);
    await page.locator('.restore-block').waitFor();
    assert((await page.locator('#main').innerText()).includes('Emergency'));
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    if(output) await page.screenshot({path:path.join(output,'browser-restart-required-390.png'),fullPage:true});
    report.restart_blocking=true;
    stage='restart'; await stop(); launch=await start();
    token=new URLSearchParams(new URL(launch.url).hash.slice(1)).get('session');
    assert.notEqual(token,oldToken);
    await page.goto('about:blank'); await page.goto(launch.url);
    await page.waitForFunction(()=>!location.hash.includes('session='));
    await page.locator('#main h1').waitFor();
    assert.equal(await page.evaluate(()=>sessionStorage.getItem('ai-project-os.session')),token);
    const oldResponse=await context.request.get(launch.base+'/api/v1/projects', {headers:{Authorization:'Bearer '+oldToken}});
    assert.equal(oldResponse.status(),401);
    assert.deepEqual(await snapshot(),before);
    for(const [version,content] of [[1,'past-version'],[null,'current-version']]) {
      const endpoint='/artifacts/'+artifact.id+(version===null?'/download':'/versions/'+version+'/download');
      const response=await context.request.get(launch.base+'/api/v1'+endpoint,{headers:{Authorization:'Bearer '+token}});
      assert(response.ok()); assert.equal((await response.body()).toString(),content);
    }
    await navigate('tasks');
    await page.locator('.record-title').filter({hasText:'before backup'}).first().waitFor();
    await page.waitForFunction(()=>document.getElementById('sidebar').getBoundingClientRect().right<=1);
    if(output) await page.screenshot({path:path.join(output,'browser-restored-task-390.png'),fullPage:true});
    const audited=audit('audit',task.id);
    stage='emergency-count';
    assert.equal(audited.emergencies.length,2);
    stage='emergency-content';
    assert(audited.emergencies.every(item=>item.status==='VALID' && item.task_title==='after backup'));
    stage='startup-cleanup';
    assert(audited.working_clean && audited.review_copy_clean && audited.marker_cleared);
    stage='no-token-exposure';
    assert(!page.url().includes(token));
    assert(!(await page.content()).includes(token));
    assert(!consoleMessages.some(message=>message.includes(token)||message.includes(oldToken)));
    report.session_regenerated_old_token_refused=true;
    report.bootstrap_fragment_removed_and_no_visible_token=true;
    report.restored_entities=['Project','Goal','Task','Decision','Context','Note','Approval','Activity','Artifact','Artifact Versions'];
    report.current_and_past_binary_versions=true;
    report.emergency_snapshot_valid_and_contains_pre_restore_state=true;
    report.clean_startup_after_restore=true;
    report.width_390_and_keyboard_confirmation=true;
    report.status='PASS';
    if(output) fs.writeFileSync(path.join(output,'browser.json'),JSON.stringify(report,null,2));
    console.log(JSON.stringify(report));
  } catch(error) {
    if(page && output) await page.screenshot({path:path.join(output,'browser-failure.png'),fullPage:true}).catch(()=>{});
    console.error(JSON.stringify({status:'FAIL',stage,code:error.code || error.name}));
    process.exitCode=1;
  } finally {
    await stop(); if(browser) await browser.close();
    assert.equal(path.dirname(root),fs.realpathSync(os.tmpdir()));
    assert(path.basename(root).startsWith('ai-project-os-step6-'));
    fs.rmSync(root,{recursive:true,force:true});
  }
})();
