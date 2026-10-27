const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {JSDOM}=require('jsdom');
const root=path.resolve(__dirname,'..');
const p='11111111-1111-4111-8111-111111111111',q='22222222-2222-4222-8222-222222222222',id='33333333-3333-4333-8333-333333333333';
const instant='2026-10-23T00:00:00Z';
const base=(extra={})=>({id,project_id:p,title:'タスク',description:'説明',goal_id:null,priority:100,status:'IN_PROGRESS',ownership:'AI',block_reason:'過去の理由',next_action:'次の行動',revision:7,created_at:instant,updated_at:instant,completed_at:null,archived_at:null,...extra});
const clone=x=>JSON.parse(JSON.stringify(x));
const reply=(body,status=200)=>({ok:status<400,status,json:async()=>clone(body)});
const tick=()=>new Promise(r=>setTimeout(r,15));
async function setup(t,handler,extra={}) {
 const dom=new JSDOM(fs.readFileSync(path.join(root,'index.html'),'utf8'),{url:'http://127.0.0.1:8000/#/tasks',runScripts:'outside-only',pretendToBeVisual:true});t.after(()=>dom.window.close());
 const w=dom.window,calls=[],server=base(extra);
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};
 w.HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new w.Event('close'));};
 w.confirm=()=>true;w.sessionStorage.setItem('ai-project-os.session','fixture');w.localStorage.setItem('ai-project-os.project',p);
 w.fetch=async(url,opts={})=>{
  calls.push({url,opts});
  if(handler){const custom=handler(url,opts,server);if(custom!==undefined)return await custom;}
  if(url==='/health')return reply({});
  if(url==='/api/v1/projects?limit=200')return reply({items:[{id:p,name:'試験'},{id:q,name:'別Project'}]});
  if(url.includes('/approvals'))return reply([]);
  if(url.includes('/goals'))return reply([]);
  if(url.includes('/tasks?'))return reply({items:[server],total:1});
  if(url==='/api/v1/tasks/'+id&&!opts.method)return reply(server);
  if(opts.method){
   const body=JSON.parse(opts.body);
   if(opts.method!=='POST'||!url.endsWith('/tasks')){
    if(body.expected_revision!==server.revision)return reply({error:{code:'CONFLICT',request_id:'safe',message:'PRIVATE SQL'}},409);
   }
   if(url.endsWith('/complete'))Object.assign(server,{status:'COMPLETED',revision:server.revision+1});
   else if(url.endsWith('/archive'))Object.assign(server,{archived_at:instant,revision:server.revision+1});
   else {const next={...body};delete next.expected_revision;Object.assign(server,next,{revision:opts.method==='PATCH'?server.revision+1:1});}
   return reply(server,opts.method==='POST'&&url.endsWith('/tasks')?201:200);
  }
  return reply([]);
 };
 const ctx=dom.getInternalVMContext(),evaluate=code=>vm.runInContext(code,ctx);
 vm.runInContext(fs.readFileSync(path.join(root,'app.js'),'utf8'),ctx);await tick();await tick();
 return {w,server,calls,evaluate,text:()=>w.document.body.textContent,writes:()=>calls.filter(c=>c.opts.method&&c.opts.method!=='GET'),
  async edit(item=clone(server),op='edit'){await evaluate(`taskEditor(${item===null?'null':JSON.stringify(item)},${JSON.stringify(op)})`);},
  fill(key,value,event='input'){const el=w.document.getElementById('field-'+key);el.value=value;el.dispatchEvent(new w.Event(event,{bubbles:true}));},
  async submit(){await w.document.getElementById('editor-form').onsubmit({preventDefault(){}});await tick();},
  async click(selector){w.document.querySelector(selector).click();await tick();await tick();}
 };
}

test('Task create exposes Japanese fields, sends new values, defaults and code-point-safe text',async t=>{
 const ui=await setup(t);await ui.edit(null);ui.fill('title','新規');ui.fill('block_reason',' 理由\r\n保持 ');ui.fill('ownership','HUMAN','change');ui.fill('next_action','😀'.repeat(1000));await ui.submit();
 const sent=JSON.parse(ui.writes()[0].opts.body);assert.equal(sent.ownership,'HUMAN');assert.equal(sent.block_reason,'理由\n保持');assert.equal([...sent.next_action].length,1000);assert.equal(Object.hasOwn(sent,'expected_revision'),false);
 assert.equal(ui.w.document.getElementById('editor').open,false);
});

test('Edit pins revision, omits untouched new fields, explicit clear is null and whitespace normalizes',async t=>{
 const ui=await setup(t);await ui.edit();ui.fill('title','変更');await ui.submit();let body=JSON.parse(ui.writes()[0].opts.body);
 assert.deepEqual(body,{title:'変更',expected_revision:7});
 await ui.edit();ui.fill('block_reason',' \n ');ui.fill('next_action','');await ui.submit();body=JSON.parse(ui.writes()[1].opts.body);
 assert.deepEqual(body,{block_reason:null,next_action:null,expected_revision:8});
});

test('Missing revision fails closed; changed status never silently assumes revision 1',async t=>{
 const ui=await setup(t);const item=clone(ui.server);delete item.revision;await ui.edit(item);ui.fill('title','無効');await ui.submit();
 assert.equal(ui.writes().length,0);assert.equal(ui.w.document.getElementById('dialog-submit').disabled,true);assert.match(ui.text(),/版を確認できません/);
});

for(const op of ['complete','archive'])test(op+' always sends expected_revision through explicit Task confirmation',async t=>{
 const ui=await setup(t);await ui.edit(clone(ui.server),op);assert.equal(ui.writes().length,0);await ui.submit();
 assert.equal(ui.writes()[0].url,`/api/v1/tasks/${id}/${op}`);assert.deepEqual(JSON.parse(ui.writes()[0].opts.body),{expected_revision:7});assert.equal(ui.server.block_reason,'過去の理由');
});

test('409 keeps raw input, GET comparison is read-only, unchecked acknowledgement cannot overwrite',async t=>{
 const ui=await setup(t);await ui.edit();ui.fill('title','未保存');ui.fill('next_action','利用者\n入力');ui.server.revision=8;ui.server.title='Server変更';await ui.submit();
 assert.equal(ui.w.document.getElementById('field-title').value,'未保存');assert.equal(ui.w.document.getElementById('dialog-submit').disabled,true);assert.equal(ui.writes().length,1);assert.match(ui.text(),/HTTP 409/);assert.equal(ui.text().includes('PRIVATE SQL'),false);
 await ui.click('[data-action="task-recheck"]');assert.match(ui.text(),/Server変更/);assert.match(ui.text(),/利用者/);assert.equal(ui.writes().length,1);
 await ui.click('[data-action="task-review-continue"]');assert.equal(ui.w.document.getElementById('task-review-ack')!=null,true);assert.equal(ui.w.document.getElementById('dialog-submit').disabled,true);
 ui.w.document.getElementById('task-review-ack').checked=true;await ui.click('[data-action="task-review-continue"]');assert.equal(ui.w.document.getElementById('field-title').value,'未保存');assert.equal(ui.writes().length,1);
 await ui.submit();assert.equal(JSON.parse(ui.writes()[1].opts.body).expected_revision,8);assert.equal(ui.server.title,'未保存');
});

test('Network result unknown performs no retry; GET may show committed value without claiming success',async t=>{
 const ui=await setup(t,(url,opts,server)=>{if(opts.method==='PATCH'){Object.assign(server,{title:'保存済みかも',revision:8});throw Error('network');}});
 await ui.edit();ui.fill('title','保存済みかも');await ui.submit();assert.match(ui.text(),/保存結果は不明/);assert.equal(ui.writes().length,1);
 await ui.click('[data-action="task-recheck"]');assert.match(ui.text(),/成功を証明するものではありません/);assert.equal(ui.writes().length,1);
 ui.w.document.getElementById('task-review-ack').checked=true;await ui.click('[data-action="task-review-continue"]');await ui.submit();assert.equal(ui.writes().length,1);assert.equal(ui.w.document.getElementById('editor').open,false);
});

for(const choice of ['use','clear','edited','cancel'])test('ReBlock '+choice+' stays local until final explicit save',async t=>{
 const ui=await setup(t);await ui.edit();ui.fill('status','BLOCKED','change');assert.match(ui.text(),/過去のBlock理由を再確認/);assert.equal(ui.writes().length,0);
 if(choice==='edited'){await ui.click('[data-action="task-block-edit"]');assert.equal(ui.w.document.activeElement.id,'field-block_reason');ui.fill('block_reason','修正理由');}
 await ui.click(`[data-action="task-block-${choice}"]`);assert.equal(ui.writes().length,0);
 if(choice==='cancel'){assert.equal(ui.w.document.getElementById('field-status').value,'IN_PROGRESS');return;}
 await ui.submit();const data=JSON.parse(ui.writes()[0].opts.body);assert.equal(data.status,'BLOCKED');assert.equal(data.block_reason,choice==='use'?'過去の理由':choice==='clear'?null:'修正理由');assert.equal(data.expected_revision,7);
});

test('Reasonless BLOCKED allowed; unblock retains reason; reason edit alone never changes status',async t=>{
 const ui=await setup(t);await ui.edit();ui.fill('block_reason','新理由');await ui.submit();assert.equal(ui.server.status,'IN_PROGRESS');assert.equal(Object.hasOwn(JSON.parse(ui.writes()[0].opts.body),'status'),false);
 ui.server.status='BLOCKED';await ui.edit();ui.fill('status','IN_PROGRESS','change');await ui.submit();assert.equal(ui.server.block_reason,'新理由');assert.equal(Object.hasOwn(JSON.parse(ui.writes()[1].opts.body),'block_reason'),false);
 await ui.edit();ui.fill('status','BLOCKED','change');await ui.click('[data-action="task-block-clear"]');await ui.submit();assert.equal(ui.server.block_reason,null);assert.equal(ui.server.status,'BLOCKED');
});

test('Changing a confirmed reason demands re-confirmation; no confirmation flag is sent',async t=>{
 const ui=await setup(t);await ui.edit();ui.fill('status','BLOCKED','change');await ui.click('[data-action="task-block-use"]');ui.fill('block_reason','別理由');await ui.submit();assert.equal(ui.writes().length,0);assert.equal(ui.w.document.getElementById('task-block-review').hidden,false);
 await ui.click('[data-action="task-block-edited"]');await ui.submit();const body=JSON.parse(ui.writes()[0].opts.body);assert.deepEqual(Object.keys(body).sort(),['block_reason','expected_revision','status']);
});

test('Long Unicode, controls and whitespace validation matches Domain without UTF16 maxlength',async t=>{
 const ui=await setup(t);await ui.edit();assert.equal(ui.w.document.getElementById('field-next_action').hasAttribute('maxlength'),false);
 for(const value of ['😀'.repeat(1001),'a\u0000','\ud800']){ui.fill('next_action',value);await ui.submit();assert.equal(ui.writes().length,0);assert.equal(ui.w.document.getElementById('field-next_action').getAttribute('aria-invalid'),'true');}
 assert.equal(ui.evaluate(`taskText('\ufeff')`),'\ufeff');assert.equal(ui.evaluate(`taskText(${JSON.stringify(' \r\n ')})`),null);
});

test('Details and comparison render XSS, long Japanese and newlines as escaped plain text',async t=>{
 const evil='<img src=x onerror=alert(1)>\n'+'長い日本語'.repeat(150),ui=await setup(t,undefined,{block_reason:evil,next_action:evil});
 ui.evaluate(`state.selected='${id}';detail()`);assert.match(ui.text(),/保持している過去のBlock理由/);assert.equal(ui.w.document.querySelectorAll('#detail img,#detail script').length,0);assert.match(ui.w.document.querySelector('.task-detail').textContent,/「作業再開」のメモとは別/);
 await ui.edit();ui.fill('title','未保存');ui.server.revision=8;await ui.submit();await ui.click('[data-action="task-recheck"]');assert.equal(ui.w.document.querySelectorAll('#task-feedback img,#task-feedback script').length,0);assert.equal(ui.w.document.getElementById('editor').getAttribute('aria-labelledby'),'dialog-title');
});

test('Dirty close, Escape and Project switch require confirmation; rejecting preserves input and Focus',async t=>{
 const ui=await setup(t);await ui.edit();ui.fill('title','未保存');ui.w.confirm=()=>false;await ui.click('#dialog-cancel');assert.equal(ui.w.document.getElementById('editor').open,true);
 const event=new ui.w.Event('cancel',{cancelable:true});ui.w.document.getElementById('editor').dispatchEvent(event);assert.equal(event.defaultPrevented,true);
 const select=ui.w.document.getElementById('project-select');select.value=q;select.dispatchEvent(new ui.w.Event('change'));assert.equal(select.value,p);assert.equal(ui.w.document.getElementById('field-title').value,'未保存');assert.equal(ui.writes().length,0);
 ui.w.confirm=()=>true;select.value=q;select.dispatchEvent(new ui.w.Event('change'));await tick();assert.equal(ui.w.document.getElementById('editor').open,false);assert.equal(ui.evaluate('state.projectId'),q);
});

test('Accepted route change closes Task dialog and discards local draft only',async t=>{
 const ui=await setup(t);await ui.edit();ui.fill('title','未保存');ui.w.confirm=()=>false;ui.w.location.hash='#/settings';await tick();assert.equal(ui.w.location.hash,'#/tasks');assert.equal(ui.w.document.getElementById('editor').open,true);
 ui.w.confirm=()=>true;ui.w.location.hash='#/settings';await tick();await tick();assert.equal(ui.w.document.getElementById('editor').open,false);assert.equal(ui.writes().length,0);
});

test('Late POST after close and return cannot close a new editor or move its focus',async t=>{
 let finish;const ui=await setup(t,(url,opts)=>opts.method==='PATCH'?new Promise(r=>finish=r):undefined);await ui.edit();ui.fill('title','先の入力');const pending=ui.submit();await tick();await ui.click('#dialog-cancel');await ui.edit();assert.equal(ui.w.document.getElementById('dialog-submit').disabled,true);
 const focus=ui.w.document.querySelector('[data-action="task-recheck"]');focus.focus();finish(reply(base({revision:8,title:'先の入力'})));await pending;
 assert.equal(ui.w.document.getElementById('editor').open,true);assert.equal(ui.w.document.activeElement,focus);assert.equal(ui.writes().length,1);await ui.click('[data-action="task-recheck"]');assert.notEqual(ui.w.document.querySelector('.task-comparison'),null);assert.equal(ui.writes().length,1);
});

test('Late GET and same-route reopened editor cannot replace draft, comparison or Focus',async t=>{
 let finish;const ui=await setup(t,(url,opts)=>url==='/api/v1/tasks/'+id&&!opts.method?new Promise(r=>finish=r):undefined);await ui.edit();await ui.click('[data-action="task-recheck"]');await ui.click('#dialog-cancel');await ui.edit();ui.fill('next_action','新しい入力');const focus=ui.w.document.getElementById('field-next_action');focus.focus();finish(reply(base({revision:9})));await tick();
 assert.equal(focus.value,'新しい入力');assert.equal(ui.w.document.activeElement,focus);assert.equal(ui.w.document.querySelector('.task-comparison'),null);
});

test('Restore blocks open and pending Task actions; old responses never revive the screen',async t=>{
 let finish;const ui=await setup(t,(url,opts)=>opts.method==='PATCH'?new Promise(r=>finish=r):undefined);await ui.edit();ui.fill('title','保留');const pending=ui.submit();await tick();ui.evaluate('state.restoreBusy=true;restoreBlocking()');assert.equal(ui.w.document.getElementById('editor').open,false);
 finish(reply(base({revision:8})));await pending;assert.match(ui.text(),/復元中/);assert.equal(ui.evaluate('taskUI.active'),null);await ui.edit();assert.equal(ui.w.document.getElementById('editor').open,false);
 ui.evaluate('state.restoreBusy=false;state.restoreBlock={restart_required:true};restoreBlocking()');await ui.edit();assert.equal(ui.w.document.getElementById('editor').open,false);
});

test('Create unknown outcome GETs list, never asserts success or automatically duplicates',async t=>{
 const ui=await setup(t,(url,opts)=>opts.method==='POST'?Promise.reject(Error('lost')):undefined);await ui.edit(null);ui.fill('title','作成予定');await ui.submit();assert.equal(ui.writes().length,1);await ui.click('[data-action="task-recheck"]');assert.match(ui.text(),/成功したとは断定できません/);assert.equal(ui.writes().length,1);assert.equal(ui.w.document.getElementById('dialog-submit').disabled,true);
 await ui.click('[data-action="task-abandon-create"]');assert.equal(ui.w.document.getElementById('editor').open,false);
});

test('Existing Task completion confirm remains explicit; cancel sends nothing and accept pins revision',async t=>{
 const ui=await setup(t);ui.evaluate(`state.selected='${id}'`);ui.w.confirm=()=>false;await ui.evaluate("perform('complete',document.body)");assert.equal(ui.writes().length,0);
 ui.w.confirm=()=>true;await ui.evaluate("perform('complete',document.body)");assert.deepEqual(JSON.parse(ui.writes()[0].opts.body),{expected_revision:7});
});

test('A GET started before newer typing cannot freeze input, display old intent, or move Focus',async t=>{
 let finish;const ui=await setup(t,(url,opts)=>url==='/api/v1/tasks/'+id&&!opts.method?new Promise(r=>finish=r):undefined);await ui.edit();await ui.click('[data-action="task-recheck"]');ui.fill('next_action','取得中に入力');const input=ui.w.document.getElementById('field-next_action');input.focus();finish(reply(base({revision:8})));await tick();assert.equal(ui.w.document.activeElement,input);assert.equal(input.disabled,false);assert.equal(ui.w.document.querySelector('.task-comparison'),null);assert.equal(ui.w.document.getElementById('dialog-submit').disabled,false);
});

test('Queued close event from old dialog must not invalidate a freshly opened Task editor',async t=>{
 const ui=await setup(t);await ui.edit();ui.w.document.getElementById('editor').dispatchEvent(new ui.w.Event('close'));assert.equal(ui.w.document.getElementById('editor').open,true);assert.equal(ui.evaluate('taskUI.active!==null'),true);ui.fill('title','保持');await ui.submit();assert.equal(ui.writes().length,1);
});

test('Double submit while Task request is pending sends exactly one write',async t=>{
 let finish;const ui=await setup(t,(url,opts)=>opts.method==='PATCH'?new Promise(r=>finish=r):undefined);await ui.edit();ui.fill('title','一度');const first=ui.submit();await tick();await ui.submit();assert.equal(ui.writes().length,1);finish(reply(base({title:'一度',revision:8})));await first;
});

test('Obsolete relation-load failure after Project switch never opens a dialog or paints an error',async t=>{
 let reject,delay=false;const ui=await setup(t,(url,opts)=>delay&&url.includes('/goals')?new Promise((resolve,r)=>reject=r):undefined);delay=true;const opening=ui.edit();await tick();delay=false;const select=ui.w.document.getElementById('project-select');select.value=q;select.dispatchEvent(new ui.w.Event('change'));await tick();reject(Error('late old load'));await opening;assert.equal(ui.w.document.getElementById('editor').open,false);assert.equal(ui.w.document.getElementById('toast').textContent.includes('late old load'),false);
});

test('Task dialog explicitly cycles forward and reverse Tab inside the active modal',async t=>{
 const ui=await setup(t);await ui.edit();const dialog=ui.w.document.getElementById('editor'),first=ui.w.document.getElementById('dialog-close'),last=ui.w.document.getElementById('dialog-submit');last.focus();const forward=new ui.w.KeyboardEvent('keydown',{key:'Tab',bubbles:true,cancelable:true});last.dispatchEvent(forward);assert.equal(ui.w.document.activeElement,first);assert.equal(forward.defaultPrevented,true);const reverse=new ui.w.KeyboardEvent('keydown',{key:'Tab',shiftKey:true,bubbles:true,cancelable:true});first.dispatchEvent(reverse);assert.equal(ui.w.document.activeElement,last);assert.equal(dialog.contains(ui.w.document.activeElement),true);
});
