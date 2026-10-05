const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {JSDOM} = require('jsdom');
const root = path.resolve(__dirname, '..');
const id = 'backup-20261005T120000-abcdef123456';
const review = {backup_id:id, created_at:'2026-10-05T12:00:00+00:00', backup_size:500,
  backup_status:'COMPLETED', format_version:1, schema_version:'0006', status:'VALID',
  requires_migration:false, database_valid:true, artifacts_valid:true, artifact_count:2,
  artifact_total_size:14, restore_space_required:900, review_token:'a'.repeat(64), review_expires_in:600};
async function setup(t, options={}) {
  const dom = new JSDOM(fs.readFileSync(path.join(root,'index.html'),'utf8'), {
    url:'http://127.0.0.1:8000/#/backups', runScripts:'outside-only', pretendToBeVisual:true});
  const w = dom.window;
  t.after(()=>w.close());
  w.sessionStorage.setItem('ai-project-os.session','test-session');
  const calls = [];
  let restores = 0;
  w.fetch = async (url, opts={}) => {
    calls.push({url,opts});
    if (url.endsWith('/restore')) {
      restores++;
      if (options.restore) return options.restore(url,opts);
      return response({status:'COMPLETED',restart_required:true,manual_recovery_required:false,
        emergency_backup_ids:[id],request_id:'success-id'});
    }
    if (url.endsWith('/validate')) return response({...review,...options.review});
    if (url==='/api/v1/backups/'+id) return response({...review,status:'COMPLETED'});
    if (url==='/api/v1/backups') return response([{...review,status:'COMPLETED'}]);
    if (url.includes('/projects')) return response({items:[]});
    if (url==='/api/v1/approvals') return response([]);
    return response({status:'ok'});
  };
  const context = dom.getInternalVMContext();
  vm.runInContext(fs.readFileSync(path.join(root,'app.js'),'utf8'),context);
  const evaluate = code => vm.runInContext(code,context);
  await settle(()=>w.document.querySelector('[data-action="backup-select"]'));
  await evaluate(`perform('backup-select',document.querySelector('[data-action="backup-select"]'))`);
  async function validate() {await evaluate('validateForRestore()');}
  function agree() {
    const box=w.document.getElementById('restore-confirm');
    box.checked=true;box.dispatchEvent(new w.Event('change',{bubbles:true}));
  }
  return {w,calls,evaluate,validate,agree,count:()=>restores,text:()=>w.document.getElementById('main').textContent};
}
function response(body,status=200){return {ok:status<400,status,json:async()=>body};}
async function settle(predicate){for(let i=0;i<100;i++){if(predicate())return;await new Promise(r=>setTimeout(r,5));}throw Error('UI did not settle');}

test('VALID review, metadata, warning, token stays in memory and keyboard target',async t=>{
  const ui=await setup(t);await ui.validate();
  assert.match(ui.text(),/Restore Review/);assert.match(ui.text(),/Emergency Backup/);
  for(const label of ['Format Version','Schema Version','Artifact Count','Restore Space Estimate','Database Valid'])assert.match(ui.text(),new RegExp(label));
  assert.equal(ui.w.document.activeElement.className,'detail restore-review');
  assert.equal(ui.w.document.querySelector('[data-action="restore-execute"]').disabled,true);
  assert.ok(!ui.w.document.body.innerHTML.includes(review.review_token));
  assert.ok(!JSON.stringify({...ui.w.localStorage,...ui.w.sessionStorage}).includes(review.review_token));
  await ui.evaluate('executeRestore()');assert.equal(ui.count(),0);
  ui.agree();assert.equal(ui.w.document.querySelector('[data-action="restore-execute"]').disabled,false);
});
test('migration warning and INVALID cannot execute',async t=>{
  const ui=await setup(t,{review:{status:'VALID_REQUIRES_MIGRATION',schema_version:'0005',requires_migration:true}});
  await ui.validate();assert.match(ui.text(),/Migrationされます/);assert.match(ui.text(),/0005/);
  const invalid=await setup(t,{review:{status:'INVALID',review_token:null,errors:['DATABASE_HASH_MISMATCH','<script>secret</script>']}});
  await invalid.validate();assert.match(invalid.text(),/INVALID/);assert.match(invalid.text(),/DATABASE_HASH_MISMATCH/);
  assert.ok(!invalid.w.document.querySelector('[data-action="restore-execute"]'));
  assert.ok(!invalid.text().includes('<script>secret'));
  await invalid.evaluate('executeRestore()');assert.equal(invalid.count(),0);
});
test('cancel and navigation discard confirmation; Back cannot recover a nonce',async t=>{
  const ui=await setup(t);await ui.validate();ui.agree();
  await ui.evaluate(`perform('restore-cancel',{})`);
  assert.equal(ui.evaluate('state.restoreReview'),null);
  await ui.validate();ui.agree();
  ui.w.location.hash='#/settings';await settle(()=>ui.evaluate('state.view')==='settings');
  assert.equal(ui.evaluate('state.restoreReview'),null);
  ui.w.location.hash='#/backups';await settle(()=>ui.w.document.querySelector('[data-action="backup-select"]'));
  await ui.evaluate('executeRestore()');assert.equal(ui.count(),0);
});
test('expiry disables confirmation and offers a new validation',async t=>{
  const ui=await setup(t);await ui.validate();ui.agree();
  ui.evaluate('state.restoreReview.expires=0');await ui.evaluate('executeRestore()');
  assert.equal(ui.count(),0);assert.equal(ui.evaluate('state.restoreReview'),null);
  assert.match(ui.text(),/有効期限が切れた/);
  assert.equal(ui.w.document.querySelector('[data-action="restore-execute"]').disabled,true);
  await ui.validate();assert.equal(ui.w.document.getElementById('restore-confirm').checked,false);
});
test('in-flight Backup prevents Restore and validation in this UI',async t=>{
  const ui=await setup(t);await ui.validate();ui.agree();ui.evaluate('state.backupBusy=true');
  await ui.evaluate('executeRestore()');assert.equal(ui.count(),0);
  const validations=ui.calls.filter(c=>c.url.endsWith('/validate')).length;
  await ui.validate();assert.equal(ui.calls.filter(c=>c.url.endsWith('/validate')).length,validations);
});
test('double submit, processing, normal actions blocked, exact request, success restart',async t=>{
  let finish;
  const ui=await setup(t,{restore:()=>new Promise(r=>finish=r)});await ui.validate();ui.agree();
  const pending=ui.evaluate('executeRestore()');await settle(()=>finish);
  assert.match(ui.text(),/Restoring/);assert.ok(!/\d+%/.test(ui.text()));
  assert.equal(ui.w.document.getElementById('sidebar').inert,true);
  await ui.evaluate(`executeRestore(); perform('new-project',{}); perform('backup-create',{}); navigate('tasks')`);
  ui.w.location.hash='#/tasks';await new Promise(r=>setTimeout(r,10));
  assert.match(ui.text(),/Restoring/);assert.equal(ui.count(),1);
  const request=ui.calls.find(c=>c.url.endsWith('/restore'));
  assert.deepEqual(JSON.parse(request.opts.body),{confirmed:true,review_token:review.review_token});
  assert.equal(request.opts.headers.Authorization,'Bearer test-session');
  finish(response({status:'COMPLETED',restart_required:true,emergency_backup_ids:[id],request_id:'success-id'}));
  await pending;assert.match(ui.text(),/Restore completed successfully/);assert.match(ui.text(),/Application restart required/);
  assert.match(ui.text(),new RegExp(id));assert.match(ui.text(),/success-id/);
  await ui.evaluate('route()');assert.match(ui.text(),/Application restart required/);
  assert.equal(ui.evaluate('state.restoreReview'),null);
});
for(const code of ['REVIEW_EXPIRED','BACKUP_CHANGED','RESTORE_BUSY','INSUFFICIENT_SPACE','EMERGENCY_BACKUP_FAILED','MIGRATION_FAILED','FINAL_VERIFICATION_FAILED','SWITCH_FAILED','NOT_FOUND','RESTORE_FAILED']){
  test(`${code}: safe normal failure, request ID, fresh review required`,async t=>{
    const ui=await setup(t,{restore:async()=>response({error:{code,message:'C:/secret SQL token <script>',request_id:'failure-id'}},409)});
    await ui.validate();ui.agree();await ui.evaluate('executeRestore()');
    assert.match(ui.text(),new RegExp(code));assert.match(ui.text(),/failure-id/);
    assert.ok(!ui.text().includes('C:/secret'));assert.ok(!ui.text().includes('SQL token'));
    assert.equal(ui.evaluate('state.restoreReview'),null);assert.equal(ui.w.document.getElementById('sidebar').inert,false);
    await ui.evaluate('executeRestore()');assert.equal(ui.count(),1);
    await ui.validate();assert.equal(ui.w.document.getElementById('restore-confirm').checked,false);
  });
}
test('recovery failure blocks with safe code, request ID and no retry',async t=>{
  const ui=await setup(t,{restore:async()=>response({error:{code:'RECOVERY_REQUIRED',manual_recovery_required:true,restart_required:true,request_id:'recovery-id',message:'C:/private'}},409)});
  await ui.validate();ui.agree();await ui.evaluate('executeRestore()');
  assert.match(ui.text(),/Recovery required/);assert.match(ui.text(),/通常利用を続けない/);
  assert.match(ui.text(),/recovery-id/);assert.ok(!ui.text().includes('C:/private'));
  assert.equal(ui.w.document.getElementById('sidebar').inert,true);
  assert.ok(!ui.w.document.querySelector('[data-action]'));
  assert.equal(ui.w.document.activeElement.className,'panel restore-block');
});
test('rolled-back switch still requires restart when backend says so',async t=>{
  const ui=await setup(t,{restore:async()=>response({error:{code:'SWITCH_FAILED',restart_required:true}},500)});
  await ui.validate();ui.agree();await ui.evaluate('executeRestore()');assert.match(ui.text(),/Application restart required/);
});
test('lost connection or unreadable successful response blocks uncertain result',async t=>{
  for(const restore of [async()=>{throw Error('secret');},async()=>({ok:true,status:200,json:async()=>{throw Error('invalid json');}}),async()=>response({},500),async()=>response({error:{code:'UNKNOWN_INTERNAL_CODE',message:'secret'}},500)]){
    const ui=await setup(t,{restore});await ui.validate();ui.agree();await ui.evaluate('executeRestore()');
    assert.match(ui.text(),/結果が不明/);assert.equal(ui.w.document.getElementById('sidebar').inert,true);
    assert.ok(!ui.text().includes('secret'));
  }
});
test('untrusted metadata and emergency IDs are escaped; no HTML execution',async t=>{
  const ui=await setup(t,{review:{schema_version:'<img src=x onerror=alert(1)>',application_version:'<script>bad()</script>'},
    restore:async()=>response({status:'COMPLETED',restart_required:true,emergency_backup_ids:['<img src=x onerror=alert(1)>']})});
  await ui.validate();assert.equal(ui.w.document.querySelectorAll('#backup-detail img, #backup-detail script').length,0);
  ui.agree();await ui.evaluate('executeRestore()');assert.equal(ui.w.document.querySelectorAll('#main img').length,0);
});
test('validation API failure sanitizes text and retains request ID',async t=>{
  const ui=await setup(t);ui.w.fetch=async()=>response({error:{code:'NOT_FOUND',message:'C:/secret',request_id:'validation-id'}},404);
  await ui.validate();assert.match(ui.text(),/validation-id/);assert.ok(!ui.text().includes('C:/secret'));
});
test('reload under maintenance gets a blocking screen rather than normal retry',async t=>{
  const ui=await setup(t);ui.w.fetch=async()=>response({error:{code:'CONFLICT',message:'Restore maintenance or application restart required.',request_id:'marker-id'}},409);
  try{await ui.evaluate("request('/projects')");}catch(error){ui.w.__error=error;ui.evaluate('errorPanel(window.__error)');}
  assert.match(ui.text(),/Recovery required/);assert.ok(!ui.w.document.querySelector('[data-action="retry"]'));
});
