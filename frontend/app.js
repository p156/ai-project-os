const API = "/api/v1";
const fragment = new URLSearchParams(window.location.hash.replace(/^#/, "").replace(/^\//, ""));
const sessionToken = fragment.get("session");
if (sessionToken) {
  sessionStorage.setItem("ai-project-os.session", sessionToken);
  history.replaceState(null, "", window.location.pathname + window.location.search);
}
const session = () => sessionStorage.getItem("ai-project-os.session") || "";
const state = {projects: [], projectId: localStorage.getItem("ai-project-os.project") || "", view: "", items: [], selected: "", approvalSelected: "", approvalBusy: false, backupBusy: false, filter: "", goalFilter: "", priorityFilter: "", operationFilter: "", search: "", searchResults: []};
const main = document.getElementById("main");
state.restoreReview = null;
state.restoreBusy = false;
state.restoreBlock = null;
state.validationBusy = false;
let reviewTimer;
const restoreMessages = {
  CONFIRMATION_REQUIRED: "置換内容を確認し、チェックボックスで同意してください。",
  REVIEW_EXPIRED: "内容確認の有効期限が切れたか、すでに使用されています。もう一度検証してください。",
  INVALID_BACKUP: "このバックアップは復元できません。検証結果を確認してください。",
  NOT_FOUND: "バックアップが見つかりません。一覧から選び直してください。",
  BACKUP_CHANGED: "バックアップが内容確認後に変更されました。もう一度検証してください。",
  RESTORE_BUSY: "別のバックアップ／復元が実行中です。完了後にもう一度検証してください。",
  INSUFFICIENT_SPACE: "安全な復元に必要な空き容量が不足しています。",
  EMERGENCY_BACKUP_FAILED: "緊急バックアップに失敗したため、復元を中止しました。",
  MIGRATION_FAILED: "作業用DBのデータ形式の更新に失敗したため、復元を中止しました。",
  FINAL_VERIFICATION_FAILED: "作業用データの最終検証に失敗したため、復元を中止しました。",
  SWITCH_FAILED: "データの切替に失敗しました。再起動／復旧の表示を確認してください。",
  RECOVERY_REQUIRED: "復旧が必要です。復旧が完了するまでアプリを使用しないでください。",
  RESTART_REQUIRED: "利用を続ける前にアプリを終了して再起動してください。",
  RESTORE_FAILED: "復元に失敗しました。新しい検証からやり直してください。"
};
const restoreLocked = () => state.restoreBusy || state.restoreBlock !== null;
function discardReview() {
  clearTimeout(reviewTimer);
  state.restoreReview = null;
}
function restoreFacts(rows) {
  return `<dl class="facts">${rows.map(([label,value])=>`<dt>${esc(label)}</dt><dd>${esc(typeof value==='boolean'?(value?'はい':'いいえ'):value ?? "—")}</dd>`).join("")}</dl>`;
}
function restoreNotice(error) {
  // 復元 never renders a raw backend message, SQL, path, or unknown code.
  const code = Object.hasOwn(restoreMessages,error.code) ? error.code : "RESTORE_FAILED";
  return `<div class="restore-warning" role="alert"><strong>${esc(code)}</strong><p>${esc(restoreMessages[code])}</p>${error.requestId?`<p class="request-id">照会ID: ${esc(error.requestId)}</p>`:""}</div>`;
}
function lockRestoreShell(locked) {
  document.getElementById("sidebar").inert = locked;
  document.querySelector(".topbar").inert = locked;
  if (locked && dialog.open) dialog.close();
}
function restoreBlocking() {
  if (typeof stepUI !== "undefined") closeStepConfirmation();
  if (!restoreLocked()) return;
  discardTaskEditor();
  lockRestoreShell(true);
  const result = state.restoreBlock || {};
  const recovery = result.manual_recovery_required === true;
  const uncertain = result.uncertain === true;
  const title = state.restoreBusy ? "復元中…" : recovery ? "復旧が必要です" : uncertain ? "復元結果を確認できません" : "アプリの再起動が必要です";
  const description = state.restoreBusy ? "処理が完了するまで、アプリを終了せずお待ちください。" : recovery ? "復元は正常完了していません。復旧が完了するまで通常利用を続けないでください。" : uncertain ? "通信が途切れ、復元の結果が不明です。再実行せず、アプリを終了して再起動し、起動時の復旧案内に従ってください。" : "アプリを終了して再起動してください。再起動時に開く新しい画面から利用を再開してください。この画面の再読み込みだけでは再起動できません。";
  const ids = Array.isArray(result.emergency_backup_ids) ? result.emergency_backup_ids : [];
  main.innerHTML = `<section class="panel restore-block" tabindex="-1" aria-labelledby="restore-block-title"><h1 id="restore-block-title">${esc(title)}</h1>${result.status==="COMPLETED"?"<h2>復元が正常に完了しました。</h2>":""}<p>${esc(description)}</p>${result.code?restoreNotice(result):""}${ids.length?`<h2>緊急バックアップ ID</h2><ul class="restore-ids">${ids.map(id=>`<li>${esc(id)}</li>`).join("")}</ul>`:""}${result.request_id?`<p class="request-id">照会ID: ${esc(result.request_id)}</p>`:""}<p>緊急バックアップは保持されます。通常のバックアップ一覧には含まれません。</p></section>`;
  main.querySelector(".restore-block").focus();
}
function handleRestoreFailure(error) {
  const uncertain = !error.apiResponse || !Object.hasOwn(restoreMessages,error.code);
  if (error.manual_recovery_required || error.code === "RECOVERY_REQUIRED" || error.restart_required || error.code === "RESTART_REQUIRED" || uncertain) {
    state.restoreBlock = {...error, code:uncertain?undefined:error.code, uncertain};
    restoreBlocking();
    return;
  }
  lockRestoreShell(false);
  main.innerHTML = heading("バックアップ", "復元を中止しました。再実行には新しい検証が必要です。") + '<section class="panel" id="backup-detail"></section>';
  const host = document.getElementById("backup-detail");
  if (host) {
    host.innerHTML = `<div class="detail" tabindex="-1"><h2>復元を中止しました</h2>${restoreNotice(error)}${button("もう一度検証", "restore-validate", "primary")}${button("バックアップ一覧", "retry")}</div>`;
    host.firstElementChild.focus();
  }
}
const dialog = document.getElementById("editor");
const form = document.getElementById("editor-form");
// Step 5E: Task intent, revisions and outstanding writes remain in memory only.
const taskUI = {active:null, serial:0, operations:new Map()};
const taskOwnership = {HUMAN:'人', AI:'AI', UNASSIGNED:'未割当'};
const taskRevision = value => Number.isSafeInteger(value) && value > 0;
const taskFields = ['title','description','goal_id','priority','status','block_reason','ownership','next_action'];
function taskText(value) {
  const text=String(value??'').replace(/\r\n?/g,'\n');
  for(const char of text) {
    const cp=char.codePointAt(0);
    if((cp<32&&cp!==9&&cp!==10)||(cp>=127&&cp<=159)||(cp>=0xd800&&cp<=0xdfff))throw Error('使用できない制御文字またはUnicodeが含まれています。');
  }
  // Match Python str.strip; U+FEFF is content, not whitespace.
  const normalized=text.replace(/^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/gu,'');
  if([...normalized].length>1000||new Blob([normalized]).size>4096)throw Error('1,000文字かつUTF-8で4,096バイト以内にしてください。');
  return normalized||null;
}
function taskCurrent(ctx) {return taskUI.active===ctx&&ctx.serial===taskUI.serial&&ctx.current()&&dialog.open&&!restoreLocked();}
function taskRaw() {return Object.fromEntries([...form.querySelectorAll('input[name],select[name],textarea[name]')].map(input=>[input.name,input.value]));}
function taskDirty() {
  const ctx=taskUI.active;
  return [...taskUI.operations.values()].some(op=>op.pending) || Boolean(ctx&&(ctx.blockOpen||ctx.frozen||ctx.pending||(ctx.operation==='edit'&&JSON.stringify(taskRaw())!==ctx.initial)));
}
function allowTaskLeave() {return !taskDirty()||window.confirm('タスクに未保存の入力または結果未確認の要求があります。画面を離れますか？送信済み要求はサーバーで完了する場合があります。');}
function discardTaskEditor() {
  if(!taskUI.active)return;
  taskUI.active=null;taskUI.serial++;
  if(dialog.open)dialog.close();
  dialog.classList.remove('task-editor');dialog.removeAttribute('aria-labelledby');dialog.removeAttribute('aria-describedby');
}
function taskTarget(ctx) {return ctx.base?`/tasks/${encodeURIComponent(ctx.base.id)}`:`/projects/${encodeURIComponent(ctx.project)}/tasks`;}
function taskPendingPayload(ctx) {
  if(ctx.operation==='complete')return {status:'COMPLETED'};
  if(ctx.operation==='archive')return {archived_at:'保管する'};
  const raw=taskRaw(),payload={title:String(raw.title||'').trim(),description:String(raw.description||'').trim()||null,goal_id:raw.goal_id||null,priority:Number(raw.priority)};
  if(!payload.title||[...payload.title].length>200)throw Error('タスク名は1〜200文字で入力してください。');
  if(!Number.isSafeInteger(payload.priority))throw Error('優先度は整数で入力してください。');
  for(const key of ['block_reason','next_action'])payload[key]=taskText(raw[key]);
  if(!Object.hasOwn(taskOwnership,raw.ownership))throw Error('担当区分を選択してください。');
  payload.ownership=raw.ownership;
  if(ctx.base)payload.status=raw.status;
  if(ctx.base)return Object.fromEntries(Object.entries(payload).filter(([key,value])=>value!==(ctx.base[key]??(key==='ownership'?'UNASSIGNED':null))));
  return Object.fromEntries(Object.entries(payload).filter(([,value])=>value!==null));
}
function taskPlanned(ctx) {
  try{return taskPendingPayload(ctx);}catch{return taskRaw();}
}
function taskDisplay(key,value) {
  if(key==='status'&&value)return uiLabel(value,'tasks');
  if(key==='ownership'&&Object.hasOwn(taskOwnership,value))return taskOwnership[value];
  if(key==='archived_at'&&value&&value!=='保管する')return date(value);
  return structuredValue(value);
}
const taskWaitReasonLabel = "待ち・詰まりの理由";
const taskWaitExplanation = "何を待っているか、何が原因で進めないかを書きます。";
function taskRecordedWaitReason(status) {
  return status === "BLOCKED" ? "記録した待ち・詰まりの理由（現在も有効か未確認）" : "前回の待ち・詰まりの理由";
}
function taskMaturityFacts(item) {
  return restoreFacts([
    ['版',item.revision],['状態',uiLabel(item.status,'tasks')],['担当区分',taskOwnership[item.ownership]||'取得できません'],
    [taskRecordedWaitReason(item.status),item.block_reason||'理由の記録なし'],
    ['このタスクで次にやること',item.next_action||'未記録'],['更新時刻',date(item.updated_at)],['保管日時',date(item.archived_at)]
  ]);
}
function taskFeedback(ctx,message,kind='status') {
  if(!taskCurrent(ctx))return;
  const host=document.getElementById('task-feedback');
  host.innerHTML=`<div class="${kind==='alert'?'error-panel':'task-notice'}" role="${kind}"><h3 tabindex="-1">${esc(message)}</h3>${ctx.requestId?`<p>照会ID: ${esc(ctx.requestId)}</p>`:''}</div>`;
}
function taskFreeze(ctx) {
  if(!taskCurrent(ctx))return;
  document.getElementById('task-inputs').disabled=Boolean(ctx.pending||ctx.frozen);
  const submit=document.getElementById('dialog-submit');
  submit.disabled=Boolean(ctx.pending||ctx.frozen||(ctx.base&&!taskRevision(ctx.base.revision)));
  form.setAttribute('aria-busy',String(Boolean(ctx.pending)));
}
function taskBlockPrompt(ctx) {
  ctx.blockOpen=true;ctx.blockPriorStatus=ctx.lastStatus||ctx.base.status;
  const host=document.getElementById('task-block-review');
  host.hidden=false;
  const previous=ctx.base.block_reason;
  host.innerHTML=`<h3 id="task-block-title" tabindex="-1">「待ち・詰まり」に移す</h3>
    <p>${taskWaitExplanation}たとえば「参考画像が届くのを待っている」です。</p>
    ${previous ? `<p>前回の理由が今も当てはまるか確認してください。</p><pre class="task-text">${esc(previous)}</pre>` : ""}
    <div class="task-actions">
      ${button('理由を書く・直す','task-block-edit')}
      ${button('入力した理由で続ける','task-block-edited')}
      ${previous ? button('前回の理由を使う','task-block-use') : ""}
      ${button('理由なしで続ける','task-block-clear')}
      ${button('移動をやめる','task-block-cancel')}
    </div>`;
  host.querySelector('h3').focus();
}
function taskBlockChoice(ctx,action) {
  if(!taskCurrent(ctx)||ctx.pending||ctx.frozen||!ctx.blockOpen)return;
  ctx.readSerial++;ctx.intent=null;
  const reason=document.getElementById('field-block_reason'),status=document.getElementById('field-status');
  if(action==='edit'){reason.focus();return;}
  if(action==='cancel') {status.value=ctx.blockPriorStatus;ctx.lastStatus=status.value;ctx.blockApproval=null;}
  else {
    if(action==='use')reason.value=ctx.base.block_reason||'';
    if(action==='clear')reason.value='';
    try {ctx.blockApproval=taskText(reason.value);}catch(error){taskFeedback(ctx,error.message,'alert');reason.focus();return;}
    ctx.blockAccepted=true;
  }
  ctx.blockOpen=false;document.getElementById('task-block-review').hidden=true;
  taskFeedback(ctx,action==='cancel'?'移動を取り消しました。ほかの入力は保持しています。':'「変更を保存」で「待ち・詰まり」に移します。');
  status.focus();
}
async function taskEditor(existing=null,operation='edit') {
  if(restoreLocked()||state.validationBusy)return;
  if(taskUI.active&&!allowTaskLeave())return;
  discardTaskEditor();
  const current=viewReadCurrent(),projectId=state.projectId,serial=++taskUI.serial;
  let goals=[];
  try {if(operation==='edit')goals=await request(`/projects/${projectId}/goals`);}
  catch(error){if(!current()||serial!==taskUI.serial)return;throw error;}
  if(!current()||serial!==taskUI.serial||restoreLocked())return;
  const base=existing?{...existing}:null;
  const key=`${projectId}:${base?.id||'new'}`,outstanding=taskUI.operations.get(key);
  const display={...(base||{}),...(outstanding?.payload||{})};
  const ctx={base,intent:outstanding?.payload||null,project:projectId,operation,current,serial,key,pending:outstanding?.pending||false,frozen:Boolean(outstanding),lastStatus:base?.status,requestId:null,readSerial:0,trigger:document.activeElement,blockAccepted:false};
  taskUI.active=ctx;
  const editing=Boolean(base),verb=operation==='complete'?'完了を保存':operation==='archive'?'保管を保存':editing?'変更を保存':'作成';
  const fields=operation==='edit'?
    field('title','タスク名','text',display.title,true)+field('description','説明','textarea',display.description)+field('goal_id','関連目標','select',display.goal_id||'',false,[{value:'',label:'関連なし'},...goals.map(g=>({value:g.id,label:g.title}))])+field('priority','優先度','number',display.priority??100)+(editing?field('status','状態','select',display.status,false,statusOptions(taskStatusValues)):'')+
    field('ownership','担当区分（認可権限とは別）','select',display.ownership||'UNASSIGNED',false,Object.entries(taskOwnership).map(([value,label])=>({value,label})))+
    field('block_reason',taskWaitReasonLabel,'textarea',display.block_reason)+`<p id="task-reason-help">${taskWaitExplanation}${base?.block_reason&&base.status!=='BLOCKED'?'表示されているのは前回の理由です。':''}</p>`+
    field('next_action','このタスクで次にやること','textarea',display.next_action)+`<p id="task-next-help">「作業再開」にある前回の続きのメモとは別です。片方を変えても、もう片方は変わりません。</p>`:
    `<p>${operation==='complete'?'このタスクを完了にします。':'このタスクを保管します。'}新3項目は保持します。内容を確認してから保存してください。</p>${taskMaturityFacts(base)}`;
  document.getElementById('dialog-title').textContent=operation==='edit'?(editing?'タスクを編集':'タスクを作成'):(operation==='complete'?'タスクの完了を確認':'タスクの保管を確認');
  document.getElementById('dialog-kicker').textContent=project()?.name||'タスク管理';
  document.getElementById('dialog-fields').innerHTML=`<p id="task-editor-description">${editing?`取得したタスクの版：${esc(base.revision??'不明')}`:'新規タスク'}。保存は明示操作で行います。</p><fieldset id="task-inputs" class="task-inputs"><legend class="sr-only">タスクの内容</legend>${fields}<section id="task-block-review" aria-labelledby="task-block-title" hidden></section></fieldset><div id="task-feedback" aria-live="polite"></div><div class="task-actions">${button('現在値を取得して比較','task-recheck')}</div>`;
  dialog.classList.add('task-editor');dialog.setAttribute('aria-labelledby','dialog-title');dialog.setAttribute('aria-describedby','task-editor-description');
  document.getElementById('dialog-submit').textContent=verb;
  form.onsubmit=async event=>{event.preventDefault();await taskSave(ctx);};
  dialog.showModal();ctx.initial=JSON.stringify(taskRaw());taskFreeze(ctx);
  for(const [key,help] of [['block_reason','task-reason-help'],['next_action','task-next-help']]) {
    const input=document.getElementById(`field-${key}`);if(input)input.setAttribute('aria-describedby',help);
  }
  if(outstanding)taskFeedback(ctx,'先の要求が処理中、または結果未確認です。再送せず現在値を取得してください。','alert');
  else if(base&&!taskRevision(base.revision))taskFeedback(ctx,'取得したタスクの版を確認できません。現在値を再取得してください。','alert');
  dialog.querySelector('input,select,textarea')?.focus();
}
async function taskSave(ctx) {
  if(!taskCurrent(ctx)||ctx.pending||ctx.frozen||state.validationBusy)return;
  if(ctx.base&&!taskRevision(ctx.base.revision))return;
  let payload;
  try{payload=taskPendingPayload(ctx);}catch(error){taskFeedback(ctx,error.message,'alert');return;}
  if(ctx.operation==='edit'&&ctx.base&&document.getElementById('field-status').value==='BLOCKED'&&ctx.base.status!=='BLOCKED') {
    const reason=taskText(document.getElementById('field-block_reason').value);
    if(!ctx.blockAccepted||ctx.blockApproval!==reason) {taskBlockPrompt(ctx);return;}
    payload.status='BLOCKED';payload.block_reason=reason;
  }
  if(ctx.operation==='edit'&&ctx.base&&!Object.keys(payload).length) {ctx.saved=true;discardTaskEditor();toast('変更はありません。保存要求は送っていません。');return;}
  const path=taskTarget(ctx)+(ctx.operation==='edit'?'':`/${ctx.operation}`);
  const wire=ctx.operation==='edit'?{...payload}:{};
  if(ctx.base)wire.expected_revision=ctx.base.revision;
  const op={pending:true,payload:{...payload},operation:ctx.operation,base:ctx.base};
  taskUI.operations.set(ctx.key,op);ctx.pending=true;ctx.intent={...payload};taskFreeze(ctx);
  try {
    const result=await request(path,{method:ctx.operation==='edit'&&ctx.base?'PATCH':'POST',body:JSON.stringify(wire)});
    if(!result||!taskRevision(result.revision)||typeof result.id!=='string'||(ctx.base&&result.id!==ctx.base.id)||result.project_id!==ctx.project)throw Error('結果を照合できません。');
    op.pending=false;op.result=result;taskUI.operations.delete(ctx.key);
    if(!taskCurrent(ctx))return;
    ctx.pending=false;ctx.saved=true;discardTaskEditor();toast('サーバーの保存応答を確認しました。');
    if(ctx.current()) {
      if(state.view==='workboard') await renderWorkboard();
      else await collection();
      if(state.view==='tasks'&&!workCardRoute()&&state.projectId===ctx.project&&state.items.some(t=>t.id===result.id)) {state.selected=result.id;await detail();}
    }
  } catch(error) {
    op.pending=false;
    if(!taskCurrent(ctx))return;
    ctx.pending=false;ctx.requestId=error.requestId||null;
    if(error.manual_recovery_required||error.restart_required||['RECOVERY_REQUIRED','RESTART_REQUIRED'].includes(error.code)) {state.restoreBlock=error;restoreBlocking();return;}
    if(error.httpStatus===409||!error.apiResponse||error.httpStatus>=500) {
      ctx.frozen=true;ctx.intent={...payload};
      taskFeedback(ctx,error.httpStatus===409?'競合しました（HTTP 409）。入力を保持しました。現在値を取得して比較してください。':'保存結果は不明です。成功と断定せず、GETで現在値を照合してください。再送はしていません。','alert');
    } else {taskUI.operations.delete(ctx.key);taskFeedback(ctx,errorText(error),'alert');}
    taskFreeze(ctx);
  }
}
async function taskRecheck(ctx,trigger) {
  if(!taskCurrent(ctx))return;
  ctx.pending=Boolean(taskUI.operations.get(ctx.key)?.pending);
  if(ctx.pending)return;
  const serial=++ctx.readSerial,focus=document.activeElement,planned=ctx.intent||taskPlanned(ctx);
  try {
    const data=await request(ctx.base?taskTarget(ctx):`${taskTarget(ctx)}?limit=200`);
    if(!taskCurrent(ctx)||serial!==ctx.readSerial)return;
    if(!ctx.base) {
      if(!Array.isArray(data.items))throw Error('一覧を照合できません。');
      ctx.frozen=true;
      document.getElementById('task-feedback').innerHTML=`<h3 tabindex="-1">作成結果を一覧で確認</h3><p>今回の要求が成功したとは断定できません。タイトルが同じでも別のタスクの可能性があります。自動再作成はしません。</p><ul>${data.items.map(t=>`<li>${esc(t.title)}（${esc(t.id)}）</li>`).join('')}</ul>${button('一覧を確認して作成を中止','task-abandon-create')}`;
    } else {
      if(data.id!==ctx.base.id||data.project_id!==ctx.project||!taskRevision(data.revision))throw Error('現在値の版または対象を確認できません。');
      ctx.server=data;ctx.frozen=true;
      const labels={title:'タスク名',description:'説明',goal_id:'関連目標',priority:'優先度',status:'状態',block_reason:taskWaitReasonLabel,ownership:'担当区分',next_action:'このタスクで次にやること',archived_at:'保管日時'};
      const keys=[...new Set([...taskFields,'archived_at'])];
      document.getElementById('task-feedback').innerHTML=`<h3 tabindex="-1">送信予定値と現在のServer値の比較</h3><p>現在の版：${esc(data.revision)}。今回の要求の成功を証明するものではありません。入力は保持しています。</p><dl class="task-comparison">${keys.map(key=>`<dt>${esc(labels[key])}</dt><dd><strong>現在値</strong><pre class="task-text">${esc(taskDisplay(key,data[key]))}</pre><strong>送信予定値</strong><pre class="task-text">${esc(taskDisplay(key,Object.hasOwn(planned,key)?planned[key]:ctx.base[key]))}</pre></dd>`).join('')}</dl><label class="task-review-check"><input type="checkbox" id="task-review-ack">現在値と送信予定値を比較しました</label>${button('この版で編集・確認を続ける','task-review-continue')}`;
    }
    taskFreeze(ctx);
    if(document.activeElement===focus&&focus===trigger)document.querySelector('#task-feedback h3')?.focus();
  } catch(error) {
    if(!taskCurrent(ctx)||serial!==ctx.readSerial)return;
    if(error.manual_recovery_required||error.restart_required){state.restoreBlock=error;restoreBlocking();return;}
    taskFeedback(ctx,'現在値を取得できません。入力を保持しています。取得できるまで保存しないでください。','alert');
    ctx.frozen=true;taskFreeze(ctx);
  }
}
form.addEventListener('click',async event=>{
  const action=event.target.closest('[data-action]')?.dataset.action,ctx=taskUI.active;
  if(!ctx||!taskCurrent(ctx)||!action?.startsWith('task-'))return;
  if(action.startsWith('task-block-')){taskBlockChoice(ctx,action.slice(11));return;}
  if(action==='task-recheck'){await taskRecheck(ctx,event.target);return;}
  if(action==='task-abandon-create') {taskUI.operations.delete(ctx.key);ctx.saved=true;discardTaskEditor();return;}
  if(action==='task-review-continue') {
    if(!document.getElementById('task-review-ack')?.checked){document.querySelector('#task-feedback h3').textContent='比較した内容を確認するチェックが必要です。';document.getElementById('task-review-ack')?.focus();return;}
    ctx.base=ctx.server;ctx.frozen=false;ctx.blockAccepted=false;ctx.intent=null;taskUI.operations.delete(ctx.key);
    taskFeedback(ctx,'現在値の版を採用しました。入力は保持しています。必要な内容を再確認して、保存を明示してください。');taskFreeze(ctx);
    document.getElementById('dialog-submit').focus();
  }
});
form.addEventListener('input',()=>{
  const ctx=taskUI.active;if(!ctx||!taskCurrent(ctx)||ctx.pending||ctx.frozen)return;
  ctx.readSerial++;ctx.intent=null;ctx.blockAccepted=false;
  for(const key of ['block_reason','next_action']) {
    const input=document.getElementById(`field-${key}`);if(!input)continue;
    try {taskText(input.value);input.setAttribute('aria-invalid','false');}catch{input.setAttribute('aria-invalid','true');}
  }
});
form.addEventListener('change',event=>{
  const ctx=taskUI.active;if(!ctx||!taskCurrent(ctx)||ctx.pending||ctx.frozen)return;
  ctx.readSerial++;
  if(event.target.id==='field-status') {
    ctx.blockAccepted=false;
    if(event.target.value==='BLOCKED'&&ctx.base?.status!=='BLOCKED')taskBlockPrompt(ctx);
    else {ctx.lastStatus=event.target.value;ctx.blockOpen=false;document.getElementById('task-block-review').hidden=true;}
  }
});
for(const id of ['dialog-close','dialog-cancel'])document.getElementById(id).addEventListener('click',event=>{
  if(taskUI.active&&!allowTaskLeave()){event.preventDefault();event.stopImmediatePropagation();}
},true);
dialog.addEventListener('keydown',event=>{
  const ctx=taskUI.active;if(!ctx||!taskCurrent(ctx)||event.key!=='Tab')return;
  const controls=[...dialog.querySelectorAll('button,input:not([type="hidden"]),select,textarea,a[href],[tabindex]')].filter(el=>!el.disabled&&!el.closest('[hidden],fieldset[disabled]')&&el.getAttribute('tabindex')!=='-1');
  const first=controls[0],last=controls.at(-1);if(!first)return;
  if(!dialog.contains(document.activeElement)||(event.shiftKey&&document.activeElement===first)||(!event.shiftKey&&document.activeElement===last)){
    event.preventDefault();(event.shiftKey?last:first).focus();
  }
});
dialog.addEventListener('cancel',event=>{if(taskUI.active&&!allowTaskLeave())event.preventDefault();});
dialog.addEventListener('close',()=>{
  if(dialog.open)return; // A queued close from a previous editor must not close its successor.
  const ctx=taskUI.active;discardTaskEditor();
  if(ctx&&ctx.current()&&!restoreLocked()&&ctx.trigger?.isConnected)ctx.trigger.focus();
});
window.addEventListener('beforeunload',event=>{if(taskDirty()){event.preventDefault();event.returnValue='';}});

let viewGeneration = 0;
const obsoleteRead = () => Object.assign(new Error("Obsolete view response"), {obsoleteView:true});
function viewReadCurrent() {
  const generation = viewGeneration, hash = location.hash, projectId = state.projectId;
  return () => generation === viewGeneration && hash === location.hash && projectId === state.projectId && !restoreLocked();
}
function beginViewRead() { viewGeneration++; return viewReadCurrent(); }
async function viewRequest(current, path, options) {
  try {
    const result = await request(path, options);
    if (!current()) throw obsoleteRead();
    return result;
  } catch (error) {
    if (!current()) throw obsoleteRead();
    throw error;
  }
}
const esc = value => String(value ?? "").replace(/[&<>"']/g, character => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[character]));
const taskStatusLabels = {TODO:"次にやる", IN_PROGRESS:"進行中", BLOCKED:"待ち・詰まり", COMPLETED:"完了", CANCELLED:"取消済み"};
const taskStatusValues = Object.keys(taskStatusLabels);
const displayTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'Asia/Tokyo';
function date(value, timezone=displayTimezone) {
  if (!value) return '—';
  const instant = new Date(value);
  if (Number.isNaN(instant.getTime())) return `日時を表示できません（${esc(value)}）`;
  const parts = Object.fromEntries(new Intl.DateTimeFormat('ja-JP', {timeZone:timezone,year:'numeric',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'}).formatToParts(instant).map(part=>[part.type,part.value]));
  const zone = timezone==='Asia/Tokyo' ? '日本時間' : timezone;
  return `${parts.year}年${parts.month}月${parts.day}日 ${parts.hour}:${parts.minute}:${parts.second}（${zone}）`;
}
function calendarDate(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value || '');
  return match ? `${match[1]}年${Number(match[2])}月${Number(match[3])}日` : value;
}

// Translate only typed application metadata. User and AI text is never passed here.
function uiLabel(value, domain=state.view) {
  if(typeof value!=='string')return value;
  if(Object.hasOwn(taskStatusLabels,value))return taskStatusLabels[value];
  const labels={ACTIVE:domain==='decisions'?'確定済み':'進行中',PENDING:domain==='approvals'?'承認待ち':'未判断',PAUSED:'一時停止',PLANNED:'計画中',ARCHIVED:'保管済み',DRAFT:'下書き',SUPERSEDED:'置換済み',REJECTED:'却下済み',APPROVED:'承認済み',EXECUTED:'実行済み',CONFLICTED:'競合あり',INBOX:'未整理',ORGANIZED:'整理済み',REQUIREMENT:'要件',CONSTRAINT:'制約',BACKGROUND:'背景',RESEARCH:'調査',CHARACTER:'登場人物',WORLD_SETTING:'世界設定',TECHNICAL:'技術情報',REFERENCE:'参照資料',SUMMARY:'要約',OTHER:'その他',OWNER:'利用者',AI_AGENT:'AI',SYSTEM:'システム',TASK:'タスク',GOAL:'目標',DECISION:'決定',CONTEXT:'参考情報',NOTE:'メモ',ARTIFACT:'成果物',APPROVAL:'承認',WORK_SESSION:'作業記録',VALID:'検証済み',VALID_REQUIRES_MIGRATION:'データ形式の更新が必要',INVALID:'検証不合格',FAILED:'失敗',ABANDONED:'中断',ACTIVATE:'決定の確定',SUPERSEDE:'決定の置換',ACCEPTED:'採用済み',MODIFIED:'修正済み',DEFERRED:'保留',SNAPSHOT:'取得時点の情報'};
  if(Object.hasOwn(labels,value))return labels[value];
  const entities={PROJECT:'プロジェクト',FILE:'ファイル',task:'タスク',goal:'目標',decision:'決定',context:'参考情報',note:'メモ',artifact:'成果物',approval:'承認',work_session:'作業記録',PASSED:'検証合格',HISTORY:'履歴'};
  if(Object.hasOwn(entities,value))return entities[value];
  const operations={PROJECT:'プロジェクト',GOAL:'目標',TASK:'タスク',DECISION:'決定',CONTEXT:'参考情報',NOTE:'メモ',ARTIFACT:'成果物',APPROVAL:'承認',WORK_SESSION:'作業記録',TODAY:'今日の作業'};
  const actions={CREATE:'作成',UPDATE:'更新',ARCHIVE:'保管',MOVE:'移動',COMPLETE:'完了',DRAFT_CREATE:'下書き作成',DRAFT_UPDATE:'下書き更新',ACTIVATE:'確定',SUPERSEDE:'置換',REQUEST:'申請',CONFLICT:'競合による中止',EXECUTED:'実行',REJECTED:'却下',START:'開始',HEARTBEAT:'継続確認',HANDOFF:'引き継ぎ記録',FAIL:'失敗',ABANDON:'中断',OWNER_DECISION:'利用者の判断記録',SELECTION:'当日の取扱記録',VERSION_CREATE:'版の追加',VERSION_ADD:'版の追加',UPLOAD:'追加',INBOX_CREATE:'受信箱へ作成',TASK_SELECTION:'当日の取扱記録',TOUCH:'継続確認',ADD_CONTEXT:'参考情報の関連付け',ADD_ENTITY_CHANGE:'変更記録の関連付け'};
  for(const [prefix,name] of Object.entries(operations))if(value?.startsWith(prefix+'_')&&actions[value.slice(prefix.length+1)])return name+'：'+actions[value.slice(prefix.length+1)];
  return value;
}
function publicErrorMessage(status,code) {
  if(status===401||status===403)return 'セッションが無効か、この操作が許可されていません。アプリを再起動して確認してください。';
  return ({404:'対象が見つかりません。一覧を再取得してください。',409:'現在の情報と競合したか、処理中のため保存できません。再取得して確認してください。',413:'送信内容が大きすぎます。内容を減らしてください。',421:'接続先が正しくありません。アプリから画面を開き直してください。',422:'入力内容を確認してください。',500:'処理に失敗しました。照会IDを添えて状況を確認してください。'})[status] || '操作に失敗しました。再取得して現在の状態を確認してください。';
}

const badge = (value,domain=state.view) => value ? `<span class="badge ${esc(String(value).toLowerCase())}">${esc(uiLabel(value,domain))}</span>` : "";
const empty = (title, text) => `<div class="empty"><strong>${esc(title)}</strong><span>${esc(text)}</span></div>`;
const button = (label, action, cls = "secondary") => `<button type="button" class="button ${cls}" data-action="${action}">${label}</button>`;
const project = () => state.projects.find(item => item.id === state.projectId);
const toast = (message, error = false) => {
  const node = document.getElementById("toast");
  node.textContent = error ? errorText(message) : message;
  node.className = "show" + (error ? " error" : "");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => node.className = "", 5000);
};
function errorText(error) {
  return String(error?.message ?? error).replace(/\nRequest ID: /g,"\n照会ID: ");
}

async function request(path, options = {}) {
  const headers = {...(options.headers || {})};
  const token = session();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body && !(options.body instanceof FormData)) headers["Content-Type"] = "application/json";
  let response;
  try { response = await fetch(API + path, {...options, headers}); }
  catch { throw new Error("アプリに接続できません。アプリが起動しているか確認してください。"); }
  if (!response.ok) {
    let error = {};
    try { error = (await response.json()).error || {}; } catch {}
    const message = response.status === 401 || response.status === 403
      ? publicErrorMessage(response.status,error.code)
      : publicErrorMessage(response.status,error.code);
    const failure = new Error(message + (error.request_id ? `\nRequest ID: ${error.request_id}` : ""));
    Object.assign(failure, {code:error.code, requestId:error.request_id, apiResponse: true, httpStatus:response.status,
      restart_required:error.restart_required === true, manual_recovery_required:error.manual_recovery_required === true,
      topActionDayChanged:path.includes("/top-action?") && error.code === "CONFLICT" && error.message === "Plan date changed; reload Top Action.",
      emergency_backup_ids:error.emergency_backup_ids});
    if (error.code === "CONFLICT" && error.message === "Restore maintenance or application restart required.") {
      failure.code = "RECOVERY_REQUIRED";
      failure.manual_recovery_required = true; // Marker state cannot be distinguished by this response.
    }
    throw failure;
  }
  if (response.status === 204) return null;
  return response.json();
}

function heading(title, description, actions = "") {
  return `<div class="page-head"><div><h1>${esc(title)}</h1><p>${esc(description)}</p></div><div class="page-actions">${actions}</div></div>`;
}
function errorPanel(error) {
  if (error.obsoleteView) return;
  if (restoreLocked()) { restoreBlocking(); return; }
  if (error.manual_recovery_required || error.restart_required) { state.restoreBlock=error; restoreBlocking(); return; }
  const [message, requestId] = String(error.message || error).split("\nRequest ID: ");
  main.innerHTML = `<div class="error-panel"><strong>${esc(message)}</strong>${requestId ? `<code>照会ID: ${esc(requestId)}</code>` : ""}<p>再読み込みしても続く場合は、この照会IDを確認してください。</p>${button("再試行", "retry")}</div>`;
}
async function loadProjects() {
  const result = await request("/projects?limit=200");
  setProjects(result.items);
}
function setProjects(projects) {
  state.projects = projects;
  if (!state.projects.some(item => item.id === state.projectId)) state.projectId = state.projects[0]?.id || "";
  const select = document.getElementById("project-select");
  select.innerHTML = state.projects.length
    ? state.projects.map(item => `<option value="${esc(item.id)}">${esc(item.name)}</option>`).join("")
    : '<option value="">プロジェクトなし</option>';
  select.value = state.projectId;
  localStorage.setItem("ai-project-os.project", state.projectId);
  document.getElementById("breadcrumb-project").textContent = project()?.name || "プロジェクト未選択";
}
async function refreshApprovalBadge() {
  const approvals = await request("/approvals");
  showPendingApprovalCount(approvals);
}
function showPendingApprovalCount(approvals) {
  document.getElementById("approval-count").textContent = approvals.filter(item => item.status === "PENDING").length;
}
function viewName(view) {
  return ({home:"ホーム",workboard:"作業ボード",dashboard:"概要",today:"今日の作業",ownerReview:"提案の確認",resume:"作業再開",projects:"プロジェクト",goals:"目標",tasks:"タスク",decisions:"決定",contexts:"参考情報",notes:"受信箱・メモ",artifacts:"成果物",activity:"活動履歴",preview:"AIに渡す情報の確認",search:"検索",approvals:"承認",backups:"バックアップ",settings:"設定・状態"})[view] || "概要";
}
function navigate(view) { if (!restoreLocked() && !state.validationBusy) location.hash = "#/" + view; }
function requestedView() { return location.hash.replace(/^#\//, "").split("?")[0] || "home"; }
async function route() { return renderRoute(); }
async function renderRoute() {
  if (restoreLocked()) { restoreBlocking(); return; }
  if(taskUI.active) {if(!allowTaskLeave())return;discardTaskEditor();}
  const current = beginViewRead();
  closeStepConfirmation();
  stepUI.context = null;
  discardReview();
  state.view = requestedView();
  state.selected = "";
  document.querySelectorAll("[data-view]").forEach(link => link.classList.toggle("active", link.dataset.view === state.view));
  document.getElementById("breadcrumb-view").textContent = viewName(state.view);
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("menu-toggle").setAttribute("aria-expanded", "false");
  main.innerHTML = '<div class="loading">読み込み中…</div>';
  try {
    if (state.view === "home") await renderGoalHome(current);
    else if (state.view === "workboard") await renderWorkboard(current);
    else if (state.view === "dashboard") await dashboard(current);
    else if (state.view === "resume") await resumePage(current);
    else if (state.view === "today") await todayPage(current);
    else if (state.view === "ownerReview") await ownerReviewPage(current);
    else if (state.view === "settings") await settings(current);
    else if (state.view === "approvals") await approvalsPage(current);
    else if (state.view === "backups") await backupsPage(current);
    else if (state.view === "search") await searchPage(current);
    else if (state.view === "preview") await previewPage(current);
    else await collection(current);
  } catch (error) { if (current()) errorPanel(error); }
  if (current() && (state.view!=='dashboard' || document.activeElement===document.body || document.activeElement===main)) main.focus({preventScroll:true});
}
function needProject() {
  if (state.projectId) return false;
  main.innerHTML = heading(viewName(state.view), "プロジェクトを選ぶと内容を表示できます。", button("プロジェクトを作成", "new-project", "primary")) +
    empty("プロジェクトがありません", "最初のプロジェクトを作成してください。");
  return true;
}

const workLanes = Object.entries(taskStatusLabels).filter(([status]) => status !== "CANCELLED");
const workBadge = '<span class="work-approval">確認が必要</span>';
const workCardDragType = "application/x-ai-project-os-card";
const workNext = card => (card.status === "BLOCKED" ? card.block_reason : card.next_action);
const progressText = cards => `小目標 ${cards.filter(card => card.status === "COMPLETED").length} / ${cards.filter(card => card.status !== "CANCELLED").length} 件完了`;
const pendingProjects = approvals => new Set(approvals.filter(item => item.status === "PENDING").map(item => item.project_id));

async function workCards(current, projectId) {
  const cards = [];
  for (let offset = 0;;) {
    const page = await viewRequest(current, `/projects/${encodeURIComponent(projectId)}/tasks?limit=200${offset ? `&offset=${offset}` : ""}`);
    cards.push(...page.items.filter(card => !card.archived_at && Object.hasOwn(taskStatusLabels,card.status)));
    offset += page.items.length;
    if (!page.items.length || offset >= page.total || page.total === undefined) return cards;
  }
}

async function renderGoalHome(current = beginViewRead()) {
  const projects = state.projects.filter(item => item.status !== "ARCHIVED");
  const [approvals, rows] = await Promise.all([
    viewRequest(current, "/approvals", {cache:"no-store"}),
    Promise.allSettled(projects.map(item => workCards(current, item.id))),
  ]);
  if (!current()) return;
  showPendingApprovalCount(approvals);
  const pending = pendingProjects(approvals);
  main.innerHTML = heading("最終目標を選ぶ", "", button("最終目標を追加", "new-project", "primary")) +
    (projects.length ? `<div class="goal-home-grid">${projects.map((item, index) => {
      const row = rows[index];
      const cards = row.status === "fulfilled" ? row.value : [];
      const next = ["IN_PROGRESS", "TODO", "BLOCKED"].map(status => cards.find(card => card.status === status)).find(Boolean);
      const text = next ? `${taskStatusLabels[next.status]}　${next.title}${workNext(next) ? " ／ " + workNext(next) : ""}` : "";
      return `<button type="button" class="goal-home-card" data-action="open-workboard" data-id="${esc(item.id)}">
        <strong>${esc(item.name)}</strong>${pending.has(item.id) ? workBadge : ""}
        <span>${row.status === "fulfilled" ? progressText(cards) : "進捗を取得できませんでした"}</span>
        ${text ? `<span>${esc(text)}</span>` : ""}</button>`;
    }).join("")}</div>` : empty("最終目標がありません", "「最終目標を追加」から始められます。"));
}

let homeApprovalGeneration = 0;
async function refreshHomeApprovals() {
  const cards = [...main.querySelectorAll(".goal-home-card")];
  if (state.view !== "home" || !cards.length || restoreLocked()) return;
  const generation = ++homeApprovalGeneration;
  try {
    const approvals = await viewRequest(viewReadCurrent(), "/approvals", {cache:"no-store"});
    if (generation !== homeApprovalGeneration) return;
    const pending = pendingProjects(approvals);
    showPendingApprovalCount(approvals);
    for (const card of cards) {
      const mark = card.querySelector(".work-approval");
      if (!pending.has(card.dataset.id)) mark?.remove();
      else if (!mark) card.querySelector("strong").insertAdjacentHTML("afterend", workBadge);
    }
  } catch (error) {
    if (!error.obsoleteView && (error.restart_required || error.manual_recovery_required)) errorPanel(error);
  }
}
window.addEventListener("focus", refreshHomeApprovals);

async function renderWorkboard(current = beginViewRead()) {
  if (needProject()) return;
  const [cards, approvals] = await Promise.all([
    workCards(current, state.projectId), viewRequest(current, "/approvals", {cache:"no-store"}),
  ]);
  const pending = approvals.filter(item => item.project_id === state.projectId && item.status === "PENDING");
  const active = cards.find(card => card.status === "IN_PROGRESS");
  const cancelled = cards.filter(card => card.status === "CANCELLED");
  const cardLink = (card, label) => `<a class="work-card${card === active ? " work-current" : ""}" href="#/tasks?task_id=${encodeURIComponent(card.id)}&from=workboard"${label || card.status === "CANCELLED" ? ' draggable="false"' : ` draggable="true" data-work-card="${esc(card.id)}"`}><strong>${esc(label || card.title)}</strong>${!label && workNext(card) ? `<span>${esc(workNext(card))}</span>` : ""}</a>`;
  main.innerHTML = `<a class="button secondary work-back" href="#/home">‹ 最終目標の一覧に戻る</a>` +
    heading(project()?.name || "作業ボード", progressText(cards), button("小目標を追加", "new-task") + button("対話で小目標を作る", "work-plan", "primary")) +
    (active ? `<section class="work-now" aria-label="現在の作業"><strong>今ここ</strong><span>${esc(active.title)}${active.next_action ? " ／ " + esc(active.next_action) : ""}</span>${cardLink(active, "作業を開く")}</section>` : "") +
    `<p class="work-drag-help">カードを別の列へドラッグして状態を変更できます。</p><div class="work-lanes">${workLanes.map(([status, label]) => {
      const tasks = cards.filter(card => card.status === status);
      const requests = status === "BLOCKED" ? pending : [];
      return `<section class="work-lane" data-work-lane="${status}"><h2>${label}<span>${tasks.length + requests.length}</span></h2>
        ${status === "BLOCKED" ? '<p class="work-lane-help">返事待ちや、問題があって進められない作業。</p>' : ""}
        ${tasks.map(card => cardLink(card)).join("")}
        ${requests.map(item => `<a class="work-card" draggable="false" href="#/approvals?approval_id=${encodeURIComponent(item.id)}">${workBadge}<strong>${esc(uiLabel(item.operation))}</strong>${item.reason ? `<span>${esc(item.reason)}</span>` : ""}</a>`).join("")}
        ${tasks.length || requests.length ? "" : "<p>項目なし</p>"}</section>`;
    }).join("")}</div>` + (cancelled.length ?
      `<details class="work-cancelled"><summary>${taskStatusLabels.CANCELLED}（${cancelled.length}件）</summary>${cancelled.map(card => cardLink(card)).join("")}</details>` : "");
  bindWorkboardDrag(main.querySelector(".work-lanes"), cards, current);
}

function workboardCanMove(card, status) {
  return card.status !== status && !(card.status === "COMPLETED" && status === "BLOCKED");
}

async function moveWorkboardCard(card, status, current) {
  try {
    if (status === "BLOCKED") {
      await taskEditor(card);
      const ctx = taskUI.active;
      if (current() && ctx?.base?.id === card.id && !ctx.frozen) {
        document.getElementById("field-status").value = status;
        taskBlockPrompt(ctx);
      }
      return;
    }
    if (!taskRevision(card.revision)) throw Error("カードの版を確認できません。ボードを再読み込みしてください。");
    const result = await viewRequest(current, `/tasks/${encodeURIComponent(card.id)}`, {
      method:"PATCH", body:JSON.stringify({status, expected_revision:card.revision}),
    });
    if (result?.id !== card.id || result.project_id !== card.project_id ||
        result.status !== status || !taskRevision(result.revision)) {
      throw Error("移動結果を確認できません。");
    }
    await renderWorkboard(current);
    toast(`「${taskStatusLabels[status]}」に移動しました。`);
    [...main.querySelectorAll("[data-work-card]")].find(link => link.dataset.workCard === card.id)?.focus();
  } catch (error) {
    if (!current() || error.obsoleteView) return;
    if (error.manual_recovery_required || error.restart_required) { errorPanel(error); return; }
    toast(`移動の保存を確認できませんでした。 ${errorText(error)}`, true);
    try { await renderWorkboard(current); }
    catch (refreshError) { if (current()) errorPanel(refreshError); }
  }
}

function bindWorkboardDrag(board, cards, current) {
  const byId = new Map(cards.map(card => [card.id, card]));
  let drag = null;
  let highlighted = null;
  let saving = false;
  const available = () => current() && !state.validationBusy && !saving;
  const highlight = lane => {
    if (lane === highlighted) return;
    highlighted?.classList.remove("work-drop-target");
    highlighted = lane;
    highlighted?.classList.add("work-drop-target");
  };
  const stopDrag = () => {
    drag?.link.classList.remove("work-dragging");
    highlight(null);
    drag = null;
  };
  const destination = event => {
    const lane = event.target.closest("[data-work-lane]");
    return drag && lane && available() && workboardCanMove(drag.card, lane.dataset.workLane) ? lane : null;
  };
  board.addEventListener("dragstart", event => {
    const link = event.target.closest("[data-work-card]");
    if (!link) return;
    const card = byId.get(link.dataset.workCard);
    const transfer = event.dataTransfer;
    if (!card || !available() || !transfer) {
      event.preventDefault();
      return;
    }
    stopDrag();
    drag = {card, link};
    transfer.effectAllowed = "move";
    transfer.setData(workCardDragType, card.id);
    transfer.setData("text/plain", card.id);
    link.classList.add("work-dragging");
  });
  board.addEventListener("dragover", event => {
    const lane = destination(event);
    highlight(lane);
    if (!lane || !event.dataTransfer) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
  });
  board.addEventListener("dragleave", event => {
    if (highlighted && !highlighted.contains(event.relatedTarget)) highlight(null);
  });
  board.addEventListener("dragend", stopDrag);
  board.addEventListener("drop", async event => {
    if (!drag) return;
    event.preventDefault();
    const lane = destination(event);
    const {card} = drag;
    const transfer = event.dataTransfer;
    const id = transfer?.getData(workCardDragType) || transfer?.getData("text/plain");
    stopDrag();
    if (!lane || id !== card.id) return;
    saving = true;
    try { await moveWorkboardCard(card, lane.dataset.workLane, current); }
    finally { saving = false; }
  });
}

async function copyWorkText(input, status, label) {
  if (!input.value) return;
  try { await navigator.clipboard.writeText(input.value); status.textContent = label + "をコピーしました。"; }
  catch { input.select(); status.textContent = label + "を選択しました。Ctrl+Cでコピーできます。"; }
}

function workPlan() {
  const projectId = state.projectId;
  const title = project()?.name || "";
  openDialog("対話で小目標を作る", title, `
    <div class="work-exchange">
      <label>今回は何を完成させますか？<input id="work-plan-scope"></label>
      <label>誰に使ってもらいますか？<input id="work-plan-audience"></label>
      <button type="button" class="button secondary" id="work-plan-copy">ChatGPTへの相談文をコピー</button>
      <label>相談文<textarea id="work-plan-prompt" rows="4" readonly></textarea></label>
      <label>ChatGPTからの小目標案（1行に1件、項目はタブ区切り）<textarea id="work-plan-import" rows="4"></textarea></label>
      <button type="button" class="button secondary" id="work-plan-review">案を確認欄に取り込む</button>
      <p role="status" id="work-plan-status"></p>
      <div id="work-plan-rows"></div>
      <button type="button" class="button secondary" id="work-plan-add">案に小目標を追加</button>
    </div>`, "確認した小目標を登録", async () => {
    const rows = [...document.querySelectorAll("[data-work-draft]")].map(row =>
      [...row.querySelectorAll("input")].map(input => input.value.trim()));
    if (!rows.length || rows.some(row => row.some(value => !value))) throw new Error("小目標、完了条件、最初の一手を入力してください。");
    await request(`/projects/${encodeURIComponent(projectId)}/tasks/batch`, {method:"POST", body:JSON.stringify(
      rows.map(([title, description, next_action]) => ({title, description, next_action})),
    )});
  });
  const fieldArea = document.getElementById("work-plan-rows");
  const status = document.getElementById("work-plan-status");
  const addRow = (values = []) => {
    const row = document.createElement("fieldset");
    row.dataset.workDraft = "";
    row.innerHTML = `<legend>小目標案</legend>${["小目標", "完了条件", "最初の一手"].map((label, index) =>
      `<label>${label}<input required value="${esc(values[index])}"></label>`).join("")}<button type="button" class="button secondary">この案を外す</button>`;
    row.querySelector("button").onclick = () => { row.remove(); document.getElementById("work-plan-add").focus(); };
    fieldArea.append(row);
    return row;
  };
  document.getElementById("work-plan-add").onclick = () => {
    if (fieldArea.children.length >= 30) { status.textContent = "一度に登録できる案は30件までです。"; return; }
    addRow().querySelector("input").focus();
  };
  document.getElementById("work-plan-review").onclick = () => {
    const lines = document.getElementById("work-plan-import").value.trim().split(/\r?\n/).map(line => line.split("\t"));
    if (lines.length + fieldArea.children.length > 30 || lines.some(row => row.length !== 3 || row.some(value => !value.trim()))) {
      status.textContent = "1行に小目標・完了条件・最初の一手の3項目をタブで区切り、合計30件以内にしてください。";
      return;
    }
    lines.forEach(addRow);
    document.getElementById("work-plan-import").value = "";
    status.textContent = "確認欄に取り込みました。登録する内容を見直してください。";
  };
  const prompt = document.getElementById("work-plan-prompt");
  const updatePrompt = () => {
    const scope = document.getElementById("work-plan-scope").value.trim();
    const audience = document.getElementById("work-plan-audience").value.trim();
    prompt.value = [`最終目標：${title}`, scope && `最初に完成させたいもの：${scope}`, audience && `対象：${audience}`,
      "必要なら先に質問してください。必要な小目標を相談し、最後に小目標、完了条件、最初の一手の3項目をタブで区切って1行に1件ずつ出力してください。"].filter(Boolean).join("\n");
  };
  for (const id of ["work-plan-scope", "work-plan-audience"]) document.getElementById(id).oninput = updatePrompt;
  updatePrompt();
  document.getElementById("work-plan-copy").onclick = () => copyWorkText(prompt, status, "相談文");
}

let readGeneration = 0;
const validSessionId = value => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
function actionLink(label, href, topKey = '') {
  return `<a class="button secondary action-link" href="${esc(href)}"${topKey?` data-top-key="${esc(topKey)}"`:''}>${esc(label)}</a>`;
}
function resumeLink(id) {
  return validSessionId(id) ? actionLink('この作業の再開地点を見る',`#/resume?session_id=${encodeURIComponent(id)}`) : '';
}
function structuredValue(value) {
  return value == null ? '—' : typeof value === 'object' ? JSON.stringify(value,null,2) : String(value);
}
const uiStates = {...taskStatusLabels,ACTIVE:'進行中',FAILED:'失敗',ABANDONED:'中断',PENDING:'未判断',DEFERRED:'保留',ACCEPTED:'採用済み',MODIFIED:'修正済み',REJECTED:'却下済み',DRAFT:'下書き',EXECUTED:'実行済み',APPROVED:'承認済み',CONFLICTED:'競合あり',SUPERSEDED:'置換済み',ARCHIVED:'保管済み',SNAPSHOT:'取得時点の情報'};
const uiReferences = {NONE:'参照先の指定なし',AVAILABLE:'参照可能',FOUND:'参照可能',ARCHIVED:'保管済み',MISSING:'参照先が見つかりません'};
const uiTodayStates = {SELECTED:'今日の対象',DEFERRED:'当日の延期扱い',HELD:'保留',REMOVED:'対象から外した記録'};
const uiReason = value => ({OVERDUE:'期限到達',DUE_TODAY:'当日期限',IN_PROGRESS:'進行中',OPEN:'未完了の作業',TASK_LIST:'タスク管理から選択'})[value] || value;
function displayField(key,value,domain=state.view) {
  if(['due_at','created_at','updated_at','started_at','completed_at','last_seen_at','archived_at','decided_at','selected_at','captured_at','ended_at','generated_at','source_updated_at','expected_task_updated_at','as_of','snapshot_at'].includes(key))return date(value);
  if(key==='plan_date')return calendarDate(value);
  if(typeof value==='boolean')return value?'はい':'いいえ';
  if(key==='status')return uiLabel(value,domain);
  if(key==='owner_decision')return uiStates[value]||value;
  if(key==='operation')return uiLabel(value);
  if(key==='source_field')return ({handoff_json:'引き継ぎ記録',open_questions_json:'未解決事項の記録'})[value]||value;
  if(key==='reference_status')return uiReferences[value] || value;
  if(key==='kind')return ({TASK:'タスク',GOAL:'目標',DECISION:'決定',text:'本文',reference:'参照',section:'節',line:'行',checkpoint:'確認地点'})[value] || value;
  if(key==='stage')return ({draft:'下書き',paused:'中断中'})[value] || value;
  if(key==='actor_type'||key==='artifact_type')return uiLabel(value);
  if(key==='entity_type'||key==='target_type')return uiLabel(value);
  return value;
}
function readValue(value, translateEnums=true, domain=state.view) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) return `<p class="continuity-value">${esc(structuredValue(value))}</p>`;
  const labels = {as_of:'参照時刻',snapshot_at:'取得時刻',plan_date:'計画日',archived_at:'保管日時',artifact_type:'成果物の種別',current_version:'現在の版',owner_modified_value:'利用者による修正文',decision_history:'判断履歴',decided_at:'判断日時',id:'ID',name:'名前',title:'タイトル',status:'状態',purpose:'目的',priority:'優先度',due_at:'期限',created_at:'作成時刻',updated_at:'更新時刻',started_at:'開始時刻',completed_at:'終了時刻',last_seen_at:'最終確認時刻',result_summary:'結果の要約',input_query:'依頼内容',actor_type:'実行者',project_id:'プロジェクトID',text:'内容',entity_type:'参照種別',entity_id:'参照ID',operation:'操作',activity_id:'活動ID',source_session_id:'質問の作業記録ID',source_field:'質問の記録元',context_id:'参考情報ID',selection_reason:'選択理由',selected_at:'選択時刻',freshness:'参照の更新時刻',reference_status:'参照状態',position:'中断した位置',state:'状態',captured_at:'記録時刻',owner_decision:'利用者の判断',reason:'理由',action_id:'提案ID',kind:'種別',parent_goal_id:'親目標ID',goal_id:'目標ID',task_id:'タスクID',decision_id:'決定ID',supersedes_decision_id:'置換元の決定ID',sort_order:'表示順',actor_name:'実行者名',target_type:'対象種別',target_id:'対象ID',request_id:'照会ID',operation_id:'操作ID',ended_at:'終了時刻',summary:'要約',line:'行',stage:'段階',proposal:'提案内容',decision:'判断',expected_revision:'取得時の版',expected_handoff_revision:'取得時の引き継ぎ版',modified_value:'修正文',timezone:'タイムゾーン',expected_task_updated_at:'取得時のタスク更新時刻',message:'説明',generated_at:'取得時刻',source_updated_at:'表示対象の更新時刻',untrusted_data:'外部の申告を含む情報'};
  return `<dl class="facts continuity-value">${Object.entries(value).sort(([a],[b])=>{const priority=['title','name','purpose','text','result_summary','status','position','state','reference_status'];const rank=key=>priority.includes(key)?priority.indexOf(key):priority.length;return rank(a)-rank(b);}).map(([key,item])=>`<dt>${esc(labels[key] || key)}</dt><dd${['title','name','purpose','text','result_summary'].includes(key)?' class="continuity-primary"':''}>${item!==null&&typeof item==='object'?readValue(item,translateEnums&&!['position','state','proposal'].includes(key),domain):esc(structuredValue(translateEnums?displayField(key,item,domain):item))}</dd>`).join('')}</dl>`;
}
const ownerDecisionMeaning = '「採用」は判断を記録する操作です。タスク作成、AIの実行開始、承認の実行、正式な決定の確定は行いません。';
function ownerDecisionExplanation() {
  return `<section class="panel panel-pad" aria-labelledby="owner-decision-explanation-title"><h2 id="owner-decision-explanation-title">判断を記録する前に</h2><p id="owner-decision-meaning">${esc(ownerDecisionMeaning)}</p></section>`;
}
function readSnapshot(data) {
  return `<section class="panel panel-pad"><h2>表示情報の取得時点</h2>${restoreFacts([["取得時刻",date(data.generated_at)],["表示対象の更新時刻",date(data.source_updated_at)]])}${readValue(data.freshness)}<p>表示対象由来の時刻です。プロジェクト全体の最終更新時刻ではありません。</p></section>`;
}
function resumeFocus(data) {
  return `<section class="panel panel-pad resume-focus" aria-labelledby="resume-point-title"><h2 id="resume-point-title">再開地点</h2><p>前回どこまで進めたかを確認して、作業を再開できます。</p>${data.resume_point==null?'<p>再開地点はありません。</p>':readValue(data.resume_point)}</section>${nextActionPanel(data.next_action)}`;
}
function nextActionPanel(value, referenceOnly = false) {
  return `<section class="panel panel-pad next-action-panel"><h2>${referenceOnly?'次にやること（参照専用）':'次にやること'}</h2>${value==null?'<p>次の行動は未記録です。</p>':`<p class="next-action-text">${esc(structuredValue(value))}</p>`}<p class="action-note">※ 前回の続きのメモです。タスクの次の行動とは別に記録されます。</p><p class="action-note">※ AIの提案です。表示しただけでは実行されません。利用者の確定判断・実行指示ではありません。</p>${referenceOnly?'<p class="action-note">このメモは判断保存・実行の対象ではありません。</p>':''}</section>`;
}
function readCollection(title, data, view, description = '') {
  const rows = data?.items || [];
  return `<section class="panel panel-pad"><div class="panel-head"><h2>${esc(title)}</h2>${view?actionLink('一覧へ',`#/${view}`):''}</div>${description?`<p>${esc(description)}</p>`:''}<p>表示 ${rows.length}件 / 上限 ${esc(data?.limit ?? '—')}件</p>${data?.truncated?'<p class="approval-warning">表示上限に達しています。ほかにも項目があります。</p>':''}${data?.source_session_limit!=null?`<p>質問の探索対象: 最大 ${esc(data.source_session_limit)} 作業記録${data.source_scope_truncated?'。探索範囲外にも作業記録があります。':''}</p>`:''}${rows.length?`<ul class="continuity-list">${rows.map(item=>`<li>${readValue(item,true,view)}${item?.source_session_id?resumeLink(item.source_session_id):''}</li>`).join('')}</ul>`:empty('項目がありません','この表示対象に項目はありません。')}</section>`;
}
async function continuityRead(kind, viewCurrent = beginViewRead(), host = main) {
  if(kind==='overview' && host===main)return dashboard(viewCurrent);
  if (needProject()) return;
  const generation = ++readGeneration;
  const projectId = state.projectId;
  const hash = location.hash;
  const current = () => generation === readGeneration && projectId === state.projectId && hash === location.hash && viewCurrent() && !restoreLocked();
  const sessionId = new URLSearchParams(hash.split('?')[1] || '').get('session_id');
  const ownedFocus=kind==='overview' && host.contains(document.activeElement);
  host.innerHTML = '<div class="continuity-surface">' + heading(kind === 'overview'?'概要':'作業再開','読み取り専用') + '<div class="loading" role="status">読み込み中…</div></div>';
  if(ownedFocus)main.focus({preventScroll:true});
  try {
    if (kind === 'resume' && sessionId !== null && !validSessionId(sessionId)) throw new Error('作業記録IDが不正です。UUIDを確認してください。');
    const data = await request(`/projects/${encodeURIComponent(projectId)}/${kind}${kind==='resume'&&sessionId!==null?'?session_id='+encodeURIComponent(sessionId):''}`);
    if (!current()) return;
    if (kind === 'overview') {
      const groups = [['active_goals','現在の目標','goals'],['open_tasks','未完了のタスク','tasks'],['blocked_tasks','待ち・詰まりのタスク','tasks'],['due_tasks','期限に達したタスク','tasks'],['stale_tasks','長期間未更新のタスク','tasks'],['pending_approvals','承認待ち','approvals'],['decision_drafts','決定の下書き','decisions'],['recent_decisions','最近の決定','decisions'],['recent_activities','最近の活動','activity'],['recent_artifacts','最近の成果物','artifacts'],['open_questions','複数の作業記録の未解決事項',null]];
      host.innerHTML = heading(data.project.name,'プロジェクトの現在の状況を確認します。',button('再取得','read-refresh')+'<a class="button secondary" href="#/today">今日の作業へ</a><a class="button secondary" href="#/tasks">タスク管理へ</a>') + `<section class="panel panel-pad resume-entry" aria-labelledby="resume-entry-title"><h2 id="resume-entry-title">前回の作業を再開</h2><p>中断した位置と、次にやることを確認できます。</p>${data.last_ai_work_session?resumeLink(data.last_ai_work_session.id):actionLink('作業再開を確認','#/resume')}</section>` + readValue(data.project) + `<div class="dashboard-grid">${groups.map(([key,title,view])=>readCollection(title,data[key],view)).join('')}<section class="panel panel-pad"><h2>直近のAI作業記録</h2>${data.last_ai_work_session?readValue(data.last_ai_work_session)+resumeLink(data.last_ai_work_session.id)+ownerReviewLink(data.last_ai_work_session.id):empty('作業記録がありません','AIの作業記録はまだありません。')}<p>${actionLink('最新の作業再開へ','#/resume')}</p></section></div>`+readSnapshot(data);
    } else {
      const judgement=data.owner_judgement_needed;
      const previous=data.previous_work_session;
      host.innerHTML = heading('作業再開','AIの申告と記録を読み取り専用で確認します。',button(sessionId?'この作業記録を再取得':'最新を再取得','read-refresh')+(sessionId?actionLink('最新へ戻る','#/resume'):'')) + resumeFocus(data) + `<section class="panel panel-pad" data-session-details><h2>AIの作業記録</h2>${previous?readValue(previous)+ownerReviewLink(previous.id)+(data.has_resume_information?'':'<p>作業記録はありますが、継続情報はありません。</p>'):empty('作業記録がありません','プロジェクトの判断待ちは概要で確認してください。')}${actionLink('概要へ','#/dashboard')}</section><div class="dashboard-grid">` +
        [['completed','完了したこと'],['blocked','進行を妨げていること'],['decision_needed','判断が必要なこと']].map(([key,title])=>readCollection(title,data[key],null,'AIの引き継ぎ申告です。タスク完了や確定した決定の証明ではありません。')).join('')+
        readCollection('AIが申告した変更',data.changed.handoff,null)+readCollection('活動に関連付く変更記録',data.changed.entity_changes,'activity')+
        readCollection('利用者の判断待ち',judgement.handoff,null,'利用者に選択や判断が求められている内容です。担当者からの回答などを待つタスクとは別です。'+ownerDecisionMeaning)+readCollection('判断待ちのAI提案',judgement.proposed_actions,null,'未判断の提案のみです。全判断履歴ではありません。')+
        readCollection('プロジェクト全体の現在の承認待ち',judgement.pending_approvals,'approvals','選択した作業記録への帰属や因果を示しません。承認は承認確認画面で確認してください。')+
        readCollection('プロジェクト全体の現在の決定の下書き',judgement.decision_drafts,'decisions','選択した作業記録への帰属や因果を示しません。')+
        readCollection('選択した作業記録の未解決事項',data.open_questions,null)+readCollection('選択した参考情報',data.context_selections,'contexts','参考情報の本文は取得していません。参照の利用可能性を保証する表示ではありません。')+
        `</div>`+readSnapshot(data);
    }
    host.innerHTML = `<div class="continuity-surface">${host.innerHTML}</div>`;
    if(kind==='resume')main.focus({preventScroll:true});
  } catch (error) {
    if (!current()) return;
    if (kind==='overview' && (error.httpStatus===401 || error.httpStatus===403)) { dashboardUI=null; viewGeneration++; errorPanel(error); return; }
    if (error.manual_recovery_required || error.restart_required) { errorPanel(error); return; }
    const message = /作業記録IDが不正/.test(error.message) ? error.message : '取得に失敗しました。認証、プロジェクトと作業記録の組合せ、または保存情報を確認してください。';
    host.innerHTML = heading(kind==='overview'?'概要':'作業再開','取得失敗')+`<div class="error-panel" role="alert"><p>${esc(message)}</p>${error.httpStatus?`<p>HTTP ${esc(error.httpStatus)}</p>`:''}${error.requestId?`<p>照会ID: ${esc(error.requestId)}</p>`:''}${button('再試行','read-refresh')}${actionLink('最新の作業再開へ','#/resume')}</div>`;
  }
}
// Independent read surfaces: an Overview refresh must not invalidate Top Action.
let dashboardUI=null;
function topCurrent(ctx) {
  return dashboardUI===ctx && ctx.current() && ctx.project===state.projectId &&
    ctx.timezone===stepUI.timezone && location.hash===ctx.hash && !restoreLocked();
}
function topExpired(ctx) {
  if(!topCurrent(ctx))return false;
  if(stepDay(ctx.timezone)===ctx.day)return false;
  ctx.serial++;ctx.data=null;ctx.status='day';renderTop(ctx);return true;
}
function renderTop(ctx) {
  if(!topCurrent(ctx))return;
  const host=document.getElementById('top-action');if(!host)return;
  const active=document.activeElement,owned=host.contains(active),key=active?.dataset.topKey;
  let body='';
  if(ctx.status==='loading')body='<p role="status">今日の先頭対象を読込中…</p>';
  else if(ctx.status==='day')body='<p role="alert">日付が変わったか、Serverの当日と一致しません。当日を再取得してください。前日の対象は使用できません。</p>';
  else if(ctx.status==='error')body=`<p role="alert">先頭対象の取得に失敗しました。対象なしとは断定できません。</p>${ctx.error?.httpStatus?`<p>HTTP ${esc(ctx.error.httpStatus)}</p>`:''}${ctx.error?.requestId?`<p>照会ID: ${esc(ctx.error.requestId)}</p>`:''}`;
  else {
    const data=ctx.data,task=data.target?.task;
    body=`<p>計画日: ${esc(calendarDate(data.plan_date))} / ${esc(data.timezone)}</p><p>Top Action取得時刻: ${esc(date(data.snapshot_at,ctx.timezone))}（概要とは別取得）</p>`;
    if(task)body+=`<h3>${esc(task.title)}</h3>${restoreFacts([
      ['状態',uiLabel(task.status,'tasks')],['担当区分',taskOwnership[task.ownership]],
      ['このタスクで次にやること',task.next_action??'未記録'],
      [taskRecordedWaitReason(task.status),task.block_reason??'理由の記録なし']
    ])}${task.status==='BLOCKED'?'<p>「待ち・詰まり」のタスクです。実行可能とは限りません。</p>':''}<p>担当区分は実行許可ではありません。AI担当でも自動実行しません。</p>${actionLink('タスク管理で開く',`#/tasks?task_id=${encodeURIComponent(task.id)}`,'task')}`;
    else body+=`<p>${data.empty_reason==='NO_SELECTED'?'今日の対象に選ばれたタスクはありません。':'選ばれたタスクはすべて完了・取消・保管済みで、表示できる対象がありません。'}</p>`;
    body+=actionLink('今日の作業で確認','#/today','today');
  }
  host.setAttribute('aria-busy',String(ctx.status==='loading'));
  host.innerHTML=`<h2 id="top-action-title">今日の先頭対象</h2><p>今日の対象から、タスクの優先度順で先頭を表示します。数値が小さいほど先です。期限や選択した順番では並べません。</p>${body}<div class="top-action-controls">${button('先頭対象を再取得','top-refresh')}</div>`;
  host.querySelector('[data-action="top-refresh"]').dataset.topKey='refresh';
  // Only restore focus when the replaced subtree owned it. Never steal outside focus.
  if(owned)(host.querySelector(`[data-top-key="${key==='task'||key==='today'?key:'refresh'}"]`)||host.querySelector('[data-top-key="refresh"]')).focus({preventScroll:true});
}
async function readTop(ctx) {
  if(!topCurrent(ctx))return;
  const serial=++ctx.serial;ctx.day=stepDay(ctx.timezone);const day=ctx.day;
  ctx.status='loading';ctx.data=null;ctx.error=null;renderTop(ctx);
  try {
    const data=await request(`/projects/${encodeURIComponent(ctx.project)}/top-action?date=${encodeURIComponent(day)}&timezone=${encodeURIComponent(ctx.timezone)}`);
    if(!topCurrent(ctx)||serial!==ctx.serial)return;
    if(topExpired(ctx))return;
    if(data.project_id!==ctx.project||data.plan_date!==day||data.timezone!==ctx.timezone||data.selection_method!=='TODAY_PRIORITY_ORDER'||!Number.isFinite(Date.parse(data.snapshot_at))||
      (data.target===null?!['NO_SELECTED','ALL_SELECTED_INVALID'].includes(data.empty_reason):!data.target?.selection||!data.target?.task||data.empty_reason!==null))throw Error('Invalid Top Action response');
    ctx.data=data;ctx.status='ready';renderTop(ctx);
  } catch(error) {
    if(!topCurrent(ctx)||serial!==ctx.serial)return;
    if(error.manual_recovery_required||error.restart_required){errorPanel(error);return;}
    if(error.httpStatus===401||error.httpStatus===403){dashboardUI=null;viewGeneration++;errorPanel(error);return;}
    if(topExpired(ctx))return;
    ctx.error=error;ctx.status=error.topActionDayChanged?'day':'error';renderTop(ctx);
  }
}
async function dashboard(current=beginViewRead()) {
  if(needProject())return;
  const ctx={current,project:state.projectId,hash:location.hash,timezone:stepUI.timezone,day:stepDay(stepUI.timezone),serial:0};
  dashboardUI=ctx;
  main.innerHTML='<div class="continuity-surface"><div id="top-action" class="panel panel-pad top-action" role="region" aria-labelledby="top-action-title" aria-live="polite"></div><div id="dashboard-overview"></div></div>';
  await Promise.all([readTop(ctx),continuityRead('overview',current,document.getElementById('dashboard-overview'))]);
}
main.addEventListener('click',event=>{
  const target=event.target.closest('#top-action a, #top-action button');
  if(!target)return;
  const ctx=dashboardUI;
  if(!ctx||!topCurrent(ctx)){event.preventDefault();return;}
  if(target.dataset.action==='top-refresh'){event.preventDefault();void readTop(ctx);return;}
  if(topExpired(ctx))event.preventDefault();
},true);
function checkTopDay(){const ctx=dashboardUI;if(ctx&&topCurrent(ctx))topExpired(ctx);}
window.addEventListener('focus',checkTopDay);
window.addEventListener('pageshow',checkTopDay);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)checkTopDay();});

async function resumePage(current) { return continuityRead('resume', current); }
const configurations = {
  projects:{title:"プロジェクト",description:"作業の単位を管理します。",endpoint:()=>"/projects?limit=200",unwrap:data=>data.items,name:item=>item.name,body:item=>item.description},
  goals:{title:"目標",description:"達成目標と階層を確認します。",endpoint:()=>`/projects/${state.projectId}/goals`,name:item=>item.title,body:item=>item.description},
  tasks:{title:"タスク",description:"進行状況を更新します。",endpoint:()=>`/projects/${state.projectId}/tasks?limit=200`,unwrap:data=>data.items,name:item=>item.title,body:item=>item.description},
  decisions:{title:"決定",description:"下書きと確定済みの判断を区別して管理します。",endpoint:()=>`/projects/${state.projectId}/decisions`,name:item=>item.title,body:item=>item.decision},
  contexts:{title:"参考情報",description:"プロジェクトに残す前提・調査・参照情報です。",endpoint:()=>`/projects/${state.projectId}/contexts`,name:item=>item.title,body:item=>item.content},
  notes:{title:"受信箱・メモ",description:"未整理の情報を集め、整理します。",endpoint:()=>`/projects/${state.projectId}/notes`,name:item=>item.title || "無題のメモ",body:item=>item.content},
  artifacts:{title:"成果物",description:"成果物と版を管理します。",endpoint:()=>`/projects/${state.projectId}/artifacts`,name:item=>item.name,body:item=>item.description},
  activity:{title:"活動履歴",description:"プロジェクトで行われた操作の記録です。",endpoint:()=>`/projects/${state.projectId}/activities`,name:item=>uiLabel(item.operation),body:item=>uiLabel(item.target_type)}
};
function filterOptions(view) {
  const options = {
    projects:["ALL","ACTIVE","PAUSED","COMPLETED","ARCHIVED"],goals:["ALL","PLANNED","ACTIVE","BLOCKED","COMPLETED","ARCHIVED"],
    tasks:["ALL",...taskStatusValues],decisions:["ALL","DRAFT","ACTIVE","SUPERSEDED","REJECTED"],
    contexts:["ALL","REQUIREMENT","CONSTRAINT","BACKGROUND","RESEARCH","REFERENCE","SUMMARY","OTHER"],
    notes:["ALL","INBOX","ORGANIZED","ARCHIVED"],artifacts:["ALL"],activity:["ALL","OWNER","AI_AGENT","SYSTEM"]
  };
  if ((options[view] || []).length < 2) return "";
  return `<select id="list-filter" aria-label="状態または種別で絞り込み">${options[view].map(item => `<option value="${item}" ${state.filter===item?"selected":""}>${item==="ALL"?"すべて":uiLabel(item)}</option>`).join("")}</select>`;
}
function extraFilters(view, items) {
  if (view === "tasks") {
    const goals = [...new Map(items.filter(item=>item.goal_id).map(item=>[item.goal_id, state.goals?.find(goal=>goal.id===item.goal_id)?.title || item.goal_id])).entries()];
    return `<select id="goal-filter" aria-label="関連目標で絞り込み"><option value="">すべての目標</option><option value="NONE" ${state.goalFilter==="NONE"?"selected":""}>目標なし</option>${goals.map(([id,title])=>`<option value="${esc(id)}" ${state.goalFilter===id?"selected":""}>${esc(title)}</option>`).join("")}</select><select id="priority-filter" aria-label="優先度で絞り込み"><option value="">すべての優先度</option><option value="HIGH" ${state.priorityFilter==="HIGH"?"selected":""}>高（1–49）</option><option value="NORMAL" ${state.priorityFilter==="NORMAL"?"selected":""}>標準（50–149）</option><option value="LOW" ${state.priorityFilter==="LOW"?"selected":""}>低（150以上）</option></select>`;
  }
  if (view === "activity") {
    const operations=[...new Set(items.map(item=>item.operation))].sort();
    return `<select id="operation-filter" aria-label="操作で絞り込み"><option value="">すべての操作</option>${operations.map(value=>`<option value="${esc(value)}" ${state.operationFilter===value?"selected":""}>${esc(uiLabel(value))}</option>`).join("")}</select>`;
  }
  return "";
}
function decisionList(items) {
  const sections=[
    ["ACTIVE","確定した判断",items.filter(item=>item.status==="ACTIVE")],
    ["DRAFT","確認待ち",items.filter(item=>item.status==="DRAFT")],
    ["HISTORY","置換・却下された履歴",items.filter(item=>["SUPERSEDED","REJECTED"].includes(item.status))]
  ];
  const config=configurations.decisions;
  return sections.map(([title,description,rows])=>`<section class="decision-section decision-${title.toLowerCase()}"><div class="decision-section-head"><div><h3>${esc(uiLabel(title))}</h3><p>${description}</p></div><strong>${rows.length}件</strong></div>${rows.length?rows.map(item=>`<button type="button" class="record ${item.id===state.selected?"selected":""}" data-action="select" data-id="${esc(item.id)}"><span class="record-title">${esc(config.name(item))} ${badge(item.status)}</span><span class="record-sub">${date(item.updated_at||item.created_at)}</span>${config.body(item)?`<span class="record-body">${esc(config.body(item))}</span>`:""}</button>`).join(""):empty(`${uiLabel(title)}はありません`,description)}</section>`).join("");
}
async function markdownSourcePanel(current, container) {
  const endpoint = `/projects/${encodeURIComponent(state.projectId)}/markdown-source`;
  const statusLabels = {SUCCESS:"取得成功", CHANGED:"変更を検出して更新", FAILED:"取得失敗",
    UNAVAILABLE:"参照不能", UNVERIFIED:"取得状態は未確認"};
  const errorLabels = {NOT_FOUND:"フォルダーまたは資料が見つかりません。",
    ACCESS_DENIED:"読み取り権限がありません。", INVALID_ENCODING:"UTF-8ではない資料があります。",
    LIMIT_EXCEEDED:"件数または容量の上限を超えています。", READ_FAILED:"安全に読み取れませんでした。"};
  try {
    const source = await viewRequest(current, endpoint);
    if (!current()) return;
    container.innerHTML = `<div class="panel-head"><h2>Markdown資料</h2></div><div class="panel-pad">` +
      (source
        ? `<p>${esc(source.root_path)}</p><p>${esc(statusLabels[source.status] || statusLabels.UNVERIFIED)}</p>
           <dl><dt>最終取得試行</dt><dd>${esc(date(source.last_attempt_at))}</dd>
           <dt>最終取得成功</dt><dd>${esc(date(source.retrieved_at))}</dd></dl>
           ${source.retrieval_error ? `<p role="status">${esc(errorLabels[source.retrieval_error] || errorLabels.READ_FAILED)} 最後に取得できた資料を表示しています。</p>` : ""}
           <p>再読込後の原本の更新は未確認です。${source.possibly_stale ? " 保存済みの内容は古くなっている可能性があります。" : ""}</p>
           ${source.documents.length
             ? `<ul>${source.documents.map(doc => `<li>${esc(doc.path)}（原本更新 ${esc(date(doc.modified_at))}）</li>`).join("")}</ul>`
             : "<p>対象のMarkdownファイルはありません。</p>"}
           <button type="button" class="button" data-markdown-reload>再読込</button>
           <button type="button" class="button" data-markdown-remove>登録解除</button>`
        : `<p>資料は未取得です。</p><form><label for="markdown-root">ローカルフォルダーの絶対パス</label>
           <input id="markdown-root" name="root_path" required maxlength="1024">
           <p>直下のUTF-8 Markdownを読み取ります。取得した本文はMCPから参照でき、バックアップにも含まれます。</p>
           <button class="button">登録して読み込む</button></form>`) + "</div>";
    let changing = false;
    const change = async (path, options) => {
      if (changing || !current() || restoreLocked()) return;
      changing = true;
      const controls = container.querySelectorAll("button");
      controls.forEach(control => { control.disabled = true; });
      try {
        await request(path, options);
        if (current()) await markdownSourcePanel(current, container);
      } catch (error) {
        if (current()) {
          if (source && error.httpStatus === 422) await markdownSourcePanel(current, container);
          if (!current()) return;
          const message = error.httpStatus === 422
            ? "Markdown資料を読み込めませんでした。フォルダーのパス、ファイルの形式と容量を確認してください。"
            : error.message;
          toast(message, true);
        }
      } finally {
        changing = false;
        controls.forEach(control => { control.disabled = false; });
      }
    };
    container.querySelector("form")?.addEventListener("submit", event => {
      event.preventDefault();
      const rootPath = new FormData(event.currentTarget).get("root_path");
      void change(endpoint, {method:"POST", body:JSON.stringify({root_path:rootPath})});
    });
    container.querySelector("[data-markdown-reload]")?.addEventListener("click", () => {
      void change(endpoint + "/reload", {method:"POST"});
    });
    container.querySelector("[data-markdown-remove]")?.addEventListener("click", () => {
      if (window.confirm("このプロジェクトからMarkdown資料の登録を解除しますか？")) {
        void change(endpoint, {method:"DELETE"});
      }
    });
  } catch (error) {
    if (current()) container.textContent = error.message;
  }
}

function taskRouteParams() {
  return new URLSearchParams(location.hash.split("?")[1] || "");
}
function workCardRoute(params = taskRouteParams()) {
  return state.view === "tasks" && params.get("from") === "workboard" && params.has("task_id");
}
async function readProjectTask(current, id) {
  if (!validSessionId(id)) throw new Error("タスク IDが不正です。");
  const task = await viewRequest(current, `/tasks/${encodeURIComponent(id)}`);
  if (task.project_id !== state.projectId) throw new Error("同じプロジェクトのタスクを選んでください。");
  return task;
}
function taskActions(item) {
  if (item.archived_at) return "";
  return button("編集","edit") +
    (item.status !== "COMPLETED" ? button("完了にする","complete","primary") : "") +
    button("保管","archive","danger") +
    (["TODO","IN_PROGRESS","BLOCKED"].includes(item.status)
      ? `<a class="button secondary" href="#/today?task_id=${encodeURIComponent(item.id)}">今日の作業で選ぶ</a>` : "");
}
async function workCardPage(current, id) {
  const task = await readProjectTask(current, id);
  state.items = [task];
  state.selected = task.id;
  const next = restoreFacts([
    [task.status === "BLOCKED" ? taskWaitReasonLabel : "次の一手", workNext(task) || "未記録"],
  ]);
  main.innerHTML = `<a href="#/workboard" class="button secondary work-back">‹ 作業ボードに戻る</a>
    <section class="panel detail">
      <h1>${esc(task.title)}</h1>${badge(task.status)}
      ${task.description ? `<p class="body-text">${esc(task.description)}</p>` : ""}
      ${next}<div class="detail-actions">${taskActions(task)}</div>
      <div id="work-exchange"><p class="loading">資料と成果物を読み込み中…</p></div>
    </section>`;
  const exchange = document.getElementById("work-exchange");
  try { await taskExchange(task, current, exchange); }
  catch (error) {
    if (!current()) return;
    if (error.manual_recovery_required || error.restart_required) { errorPanel(error); return; }
    exchange.innerHTML = `<div class="error-panel"><p>${esc(errorText(error))}</p>${button("資料と成果物を再取得","retry")}</div>`;
  }
}

async function collection(current = beginViewRead()) {
  const view = state.view;
  const config = configurations[view];
  if (!config) { navigate("dashboard"); return; }
  if (view !== "projects" && needProject()) return;
  const params = taskRouteParams();
  if (workCardRoute(params)) { await workCardPage(current, params.get("task_id")); return; }
  if (view === "tasks") state.goals=await viewRequest(current, `/projects/${state.projectId}/goals`);
  let items = config.unwrap ? config.unwrap(await viewRequest(current, config.endpoint())) : await viewRequest(current, config.endpoint());
  if (state.view !== view) return;
  state.items = items;
  if (state.filter && state.filter !== "ALL") items = items.filter(item => (state.view==="activity" ? item.actor_type : item.status || item.type) === state.filter);
  if (state.view==="tasks" && state.goalFilter) items=items.filter(item=>state.goalFilter==="NONE"?!item.goal_id:item.goal_id===state.goalFilter);
  if (state.view==="tasks" && state.priorityFilter) items=items.filter(item=>state.priorityFilter==="HIGH"?item.priority<50:state.priorityFilter==="NORMAL"?item.priority>=50&&item.priority<150:item.priority>=150);
  if (state.view==="activity" && state.operationFilter) items=items.filter(item=>item.operation===state.operationFilter);
  const term = (document.getElementById("list-search")?.value || "").trim().toLowerCase();
  if (term) items = items.filter(item => JSON.stringify(item).toLowerCase().includes(term));
  const actions = state.view === "activity" ? "" : button(state.view === "artifacts" ? "ファイルを追加" : "新規作成", "new", "primary");
  main.innerHTML = heading(config.title, config.description, actions) +
    (view === "contexts" ? '<section class="panel" id="markdown-source"></section>' : "") +
    (state.view==="goals" ? '<section class="panel" style="margin-bottom:18px"><div class="panel-head"><h2>目標の階層</h2></div><div class="panel-pad" id="goal-tree"></div></section>' : "") +
    `<div class="toolbar"><input id="list-search" type="search" placeholder="この一覧を絞り込む" aria-label="一覧を絞り込む" value="${esc(term)}">${filterOptions(state.view)}${extraFilters(state.view,state.items)}</div>
    <div class="grid"><section class="panel"><div class="panel-head"><h2>一覧</h2><span>${items.length}件</span></div>
    ${state.view==="decisions"?decisionList(items):(items.length ? items.map(item => `<button type="button" class="record ${item.id===state.selected?"selected":""}" data-action="select" data-id="${esc(item.id)}"><span class="record-title">${esc(config.name(item))} ${badge(item.status || (state.view==="contexts" ? item.type : ""))}</span><span class="record-sub">${date(item.updated_at || item.created_at)}</span>${config.body(item) ? `<span class="record-body">${esc(config.body(item))}</span>` : ""}</button>`).join("") : empty("まだありません","新規作成から追加できます。"))}</section>
    <aside class="panel" id="detail">${empty("項目を選択","一覧から選ぶと詳細を表示します。")}</aside></div>`;
  if (view === "contexts") {
    await markdownSourcePanel(current, document.getElementById("markdown-source"));
    if (!current()) return;
  }
  const targetId = params.get("task_id");
  if (view === 'tasks' && targetId !== null) {
    const target = await readProjectTask(current, targetId);
    if (!state.items.some(row => row.id === target.id)) state.items.push(target);
    state.selected = target.id;
  }
  if (state.selected && state.items.some(item => item.id === state.selected)) await detail(current);
  if (state.view==="goals") {
    const tree=await viewRequest(current, `/projects/${state.projectId}/goals/tree`);
    const node=item=>`<li><strong>${esc(item.title)}</strong> ${badge(item.status)}${item.children?.length?`<ul class="tree">${item.children.map(node).join("")}</ul>`:""}</li>`;
    document.getElementById("goal-tree").innerHTML=tree.length?`<ul class="tree">${tree.map(node).join("")}</ul>`:empty("目標がありません","最初の目標を作成してください。");
  }
}
async function detail(current = viewReadCurrent()) {
  const item = state.items.find(row => row.id === state.selected);
  const host = document.getElementById("detail");
  if (!item || !host) return;
  document.querySelectorAll(".record").forEach(node => node.classList.toggle("selected",node.dataset.id===item.id));
  const title = configurations[state.view].name(item);
  const fields = [];
  const add = (label,value) => {if(value!==null && value!==undefined && value!=="")fields.push(`<dt>${label}</dt><dd>${esc(value)}</dd>`);};
  add("状態",uiLabel(item.status)); add("種別",uiLabel(item.type || item.artifact_type)); add("更新",date(item.updated_at || item.created_at)); add("作成者",uiLabel(item.created_by)); add("関連目標",item.goal_id); add("関連タスク",item.task_id); add("親目標",item.parent_goal_id);
  let actions = "";
  if (state.view==="projects") actions = button("編集","edit")+button("保管","archive")+button("削除","delete-project","danger");
  if (state.view==="goals") actions = button("編集","edit")+button("移動","move")+button("保管","archive","danger");
  if (state.view==="tasks") actions = taskActions(item);
  if (state.view==="decisions" && item.status==="DRAFT") actions = button("下書きを編集","edit")+button("決定を確定する","activate","primary");
  if (state.view==="decisions" && item.status==="ACTIVE") actions = button("置換案を作成","supersede","primary");
  if (state.view==="contexts") actions = button("編集","edit");
  if (state.view==="notes") actions = button("編集","edit")+(item.status!=="ARCHIVED"?button("保管","archive","danger"):"");
  if (state.view==="artifacts") actions = button("新版","new-version","primary")+button("現行版をダウンロード","download");
  const body = item.decision || item.content || item.description || item.reason || "";
  host.innerHTML = `<div class="detail"><h2>${esc(title)}</h2>${badge(item.status)}
    ${body ? `<p class="body-text">${esc(body)}</p>` : ""}
    ${item.reason ? `<p><span class="meta-label">理由</span><br>${esc(item.reason)}</p>` : ""}
    <div class="detail-actions">${actions}</div>${state.view==='tasks'?`<section class="task-detail" aria-label="タスク固有の作業情報">${taskMaturityFacts(item)}<p>「作業再開」のメモとは別です。タスクの次の行動を変えても自動同期しません。</p></section>`:''}<dl class="facts">${fields.join("")}</dl>
    ${state.view==="artifacts" ? '<div id="versions" class="section-stack"></div>' : ""}
    ${state.view==="activity" ? `<h3>変更内容</h3><pre class="preview-text">${esc(item.after_json || item.before_json || "詳細はありません")}</pre>` : ""}
    ${state.view==="goals" ? '<div id="goal-relations" class="section-stack related-records"></div>' : ""}
    </div>`;
  if (state.view==="artifacts") {
    try {
      const versions = await viewRequest(current, `/artifacts/${item.id}/versions`);
      state.versions=versions;
      document.getElementById("versions").innerHTML = `<h3>版履歴</h3>${versions.map(v => `<div class="version-row"><strong>v${v.version}</strong>　${esc(v.file_name)}<br><small>${date(v.created_at)} / ${v.size_bytes} バイト</small><br><button type="button" class="text-button" data-action="download-version" data-version="${v.version}">ダウンロード</button></div>`).join("")}`;
    } catch(error) { if (current()) document.getElementById("versions").textContent = errorText(error); }
  }
  if (state.view==="goals") {
    const [tasksResult,decisions]=await Promise.all([viewRequest(current, `/projects/${state.projectId}/tasks?limit=200`),viewRequest(current, `/projects/${state.projectId}/decisions`)]);
    const related=(title,rows,view)=>`<section><h3>${esc(uiLabel(title))}</h3>${rows.length?`<ul class="mini-list">${rows.map(row=>`<li><a href="#/${view}">${esc(row.title)}</a><small>${esc(uiLabel(row.status))}</small></li>`).join("")}</ul>`:empty("関連項目はありません",`${title}はまだ関連付けられていません。`)}</section>`;
    document.getElementById("goal-relations").innerHTML=related("関連タスク",tasksResult.items.filter(row=>row.goal_id===item.id),"tasks")+related("関連する決定",decisions.filter(row=>row.goal_id===item.id),"decisions");
  }
}

const workResultSource = "workboard-chatgpt-result";
const workOutputDescription = "カードの成果物";
async function taskExchange(task, current, host) {
  const base = `/projects/${encodeURIComponent(task.project_id)}/contexts`;
  const artifactPath = `/projects/${encodeURIComponent(task.project_id)}/artifacts`;
  const [rows, artifactRows] = await Promise.all([
    viewRequest(current, `${base}?task_id=${encodeURIComponent(task.id)}`),
    viewRequest(current, `${artifactPath}?task_id=${encodeURIComponent(task.id)}`),
  ]);
  if (!host.isConnected) return;
  const materials = rows.filter(row => row.source !== workResultSource);
  const results = rows.filter(row => row.source === workResultSource);
  host.innerHTML = `<section class="work-exchange">
    <h3>ChatGPTへの依頼</h3>
    <label>今回の指示<textarea data-work-instruction rows="3"></textarea></label>
    <fieldset><legend>今回渡す資料</legend>
      ${materials.map((row, index) => `<label><input type="checkbox" value="${index}"> ${esc(row.title)}</label>`).join("") || "<p>タスクに関連付けた参考情報はありません。</p>"}
      <div data-work-file-materials></div>
      <a href="#/contexts">参考情報を管理</a>
    </fieldset>
    <label>資料ファイルを追加<input type="file" data-work-upload="material"></label>
    <button class="button secondary" type="button" data-work-folder>エクスプローラーで資料フォルダを開く</button>
    <p role="status" data-work-folder-status></p>
    <label>送る内容<textarea data-work-preview rows="5" readonly></textarea></label>
    <button class="button secondary" type="button" data-work-copy>依頼文をコピー</button>
    <p role="status" data-work-copy-status></p></section>
    <section class="work-exchange"><h3>結果・成果物</h3>
    <form><label>ChatGPTの回答<textarea name="answer" rows="4" required></textarea></label>
      <label>採用した内容<textarea name="adopted" rows="2"></textarea></label>
      <button class="button primary" type="submit">このカードに結果を保存</button><p role="status" data-work-save-status></p>
    </form><div data-work-results></div>
    <label>成果物ファイルを追加<input type="file" data-work-upload="output"></label>
    <div data-work-file-outputs></div>
    <p role="status" data-work-upload-status></p></section>`;
  const instruction = host.querySelector("[data-work-instruction]");
  const preview = host.querySelector("[data-work-preview]");
  const updatePreview = () => {
    const chosen = [...host.querySelectorAll("input[type=checkbox]:checked")];
    const text = chosen.filter(input => !input.dataset.file).map(input => materials[Number(input.value)]);
    const files = chosen.filter(input => input.dataset.file).map(input => input.value);
    preview.value = [instruction.value.trim(), ...text.map(row => `【${row.title}】\n${row.content}`),
      files.length ? "【ChatGPTに手動で添付するファイル】\n" + files.join("\n") : ""].filter(Boolean).join("\n\n");
  };
  host.addEventListener("input", updatePreview);
  const addArtifact = artifact => {
    const output = artifact.description === workOutputDescription;
    const row = document.createElement("div");
    if (!output) {
      const label = document.createElement("label");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.dataset.file = "true";
      checkbox.value = artifact.name;
      label.append(checkbox, " " + artifact.name);
      row.append(label);
    }
    const link = document.createElement("button");
    link.className = "text-button";
    link.type = "button";
    link.textContent = output ? artifact.name + " をダウンロード" : "ダウンロード";
    link.onclick = () => download(artifact).catch(error => toast(errorText(error), true));
    row.append(link);
    host.querySelector(output ? "[data-work-file-outputs]" : "[data-work-file-materials]").append(row);
  };
  artifactRows.forEach(addArtifact);
  for (const input of host.querySelectorAll("[data-work-upload]")) input.onchange = async () => {
    if (!current() || !host.isConnected || state.validationBusy || !input.files.length) return;
    const status = host.querySelector("[data-work-upload-status]");
    const upload = new FormData();
    upload.append("file", input.files[0]);
    upload.append("task_id", task.id);
    upload.append("description", input.dataset.workUpload === "output" ? workOutputDescription : "カードの資料");
    input.disabled = true;
    try {
      const result = await request(artifactPath, {method:"POST", body:upload});
      if (!current() || !host.isConnected) return;
      addArtifact(result.artifact);
      status.textContent = "ファイルを保存しました。";
    } catch (error) {
      if (current()) status.textContent = errorText(error);
    } finally { input.value = ""; input.disabled = false; }
  };
  host.querySelector("[data-work-folder]").onclick = async () => {
    if (!current() || !host.isConnected || state.validationBusy) return;
    const message = host.querySelector("[data-work-folder-status]");
    try {
      await request(`/projects/${encodeURIComponent(task.project_id)}/markdown-source/open-folder`, {method:"POST"});
      message.textContent = "登録済みの資料フォルダを開きました。";
    } catch (error) {
      message.textContent = error.httpStatus === 404 ? "先に「参考情報」でこのプロジェクトの資料フォルダを登録してください。" : errorText(error);
    }
  };
  host.querySelector("[data-work-copy]").onclick = () =>
    copyWorkText(preview, host.querySelector("[data-work-copy-status]"), "依頼文");
  const history = host.querySelector("[data-work-results]");
  const renderResults = () => {
    history.innerHTML = results.map(row => `<details><summary>保存した回答 ${esc(date(row.created_at))}</summary><pre class="task-text">${esc(row.content)}</pre></details>`).join("");
  };
  renderResults();
  const resultForm = host.querySelector("form");
  resultForm.onsubmit = async event => {
    event.preventDefault();
    if (!current() || !host.isConnected || state.validationBusy) return;
    const submit = resultForm.querySelector("button");
    if (submit.disabled) return;
    const values = new FormData(resultForm);
    const answer = values.get("answer").trim();
    const adopted = values.get("adopted").trim();
    if (!answer) return;
    const status = host.querySelector("[data-work-save-status]");
    submit.disabled = true;
    try {
      const saved = await request(base, {method:"POST", body:JSON.stringify({
        title:"ChatGPTの回答", type:"SUMMARY", task_id:task.id, source:workResultSource,
        content: adopted ? `${answer}\n\n採用した内容\n${adopted}` : answer,
      })});
      if (!current() || !host.isConnected) return;
      results.unshift(saved);
      renderResults();
      resultForm.reset();
      status.textContent = "このカードに結果を保存しました。";
    } catch (error) {
      if (current()) status.textContent = errorText(error);
    } finally { submit.disabled = false; }
  };
}

const field = (name,label,type="text",value="",required=false,options=[]) => {
  const id = "field-" + name;
  const attributes = `name="${esc(name)}" id="${id}" ${required?"required":""}`;
  let input;
  if (type==="textarea") input = `<textarea ${attributes} rows="5">${esc(value)}</textarea>`;
  else if (type==="select") input = `<select ${attributes}>${options.map(option => `<option value="${esc(option.value)}" ${String(value)===String(option.value)?"selected":""}>${esc(option.label)}</option>`).join("")}</select>`;
  else input = `<input type="${type}" ${attributes} value="${type==="file"?"":esc(value)}">`;
  return `<div class="field"><label for="${id}">${esc(label)}</label>${input}</div>`;
};
const statusOptions = list => list.map(value => ({value,label:uiLabel(value)}));
const goalOptions = () => [{value:"",label:"関連なし"}, ...state.goals.map(item => ({value:item.id,label:item.title}))];
async function prepareRelations() {
  if (!state.projectId) {state.goals=[]; state.tasks=[]; return;}
  const [goals,tasks] = await Promise.all([
    request(`/projects/${state.projectId}/goals`),
    request(`/projects/${state.projectId}/tasks?limit=200`)
  ]);
  state.goals=goals; state.tasks=tasks.items;
}
function openDialog(title,kicker,fields,submitLabel,handler) {
  if(taskUI.active){if(!allowTaskLeave())return;discardTaskEditor();}
  if (restoreLocked() || state.validationBusy) return;
  document.getElementById("dialog-title").textContent=title;
  document.getElementById("dialog-kicker").textContent=kicker;
  document.getElementById("dialog-fields").innerHTML=fields;
  document.getElementById("dialog-submit").textContent=submitLabel;
  form.onsubmit=async event => {
    if (restoreLocked() || state.validationBusy) { event.preventDefault(); return; }
    event.preventDefault();
    const submit=document.getElementById("dialog-submit");
    submit.disabled=true;
    try {
      const data=new FormData(form);
      const feedback = await handler(data);
      dialog.close();
      toast(feedback?.message || submitLabel+"しました。", feedback?.error === true);
      if (state.view==="dashboard") await dashboard();
      else if (["home","workboard","search","preview"].includes(state.view)) await route();
      else await collection();
    } catch(error) {toast(error.message,true);}
    finally {submit.disabled=false;}
  };
  dialog.showModal();
  dialog.querySelector("input,select,textarea")?.focus();
}
const pick = (data,names) => Object.fromEntries(names.map(name => [name,data.get(name) || null]));
const clean = object => Object.fromEntries(Object.entries(object).filter(([,value]) => value!==null && value!==""));
async function confirmProjectDeletion(item) {
  const current = viewReadCurrent();
  const endpoint = `/projects/${encodeURIComponent(item.id)}`;
  const summary = await viewRequest(current, endpoint + "/deletion");
  if (state.selected !== item.id) return;
  const counts = restoreFacts([
    ["目標", summary.goals], ["タスク", summary.tasks], ["参考情報・回答", summary.contexts],
    ["資料・成果物", summary.artifacts], ["メモ", summary.notes], ["決定", summary.decisions],
    ["承認申請", summary.approvals], ["作業記録", summary.work_sessions],
    ["登録したMarkdown資料", summary.markdown_source ? "あり" : "なし"],
  ]);
  openDialog("プロジェクトを削除", summary.name,
    `<p>プロジェクトと以下の関連データを削除します。カードもカンバンとホームから消えます。</p>
    ${counts}
    <p>アプリに取り込んだファイルも削除します。登録した資料フォルダの原本と既存のバックアップは残ります。</p>
    <p>削除を確定するには、プロジェクト名「${esc(summary.name)}」を入力してください。</p>
    ${field("confirm_name","プロジェクト名を入力","text","",true)}`,
    "削除", async data => {
      const name = data.get("confirm_name");
      if (name !== summary.name) throw new Error("入力した名前がプロジェクト名と一致しません。");
      const result = await request(endpoint, {method:"DELETE", body:JSON.stringify({name})});
      state.selected = "";
      setProjects(state.projects.filter(project => project.id !== item.id));
      return result.files_removed
        ? {message:"プロジェクトと関連データを削除しました。"}
        : {message:"プロジェクトを削除しました。残ったファイルの削除は、アプリの再起動時に再試行します。", error:true};
    });
}
async function editor(kind,existing=null) {
  if(kind==="tasks")return taskEditor(existing);
  if (["goals","decisions","contexts"].includes(kind)) await prepareRelations();
  const editing=Boolean(existing);
  const endpoint=kind==="projects"?"/projects":`/projects/${state.projectId}/${kind}`;
  let fields="",submitLabel=editing?"変更を保存":"作成";
  const fromHome=kind==="projects" && !editing && state.view==="home";
  if(kind==="projects") fields=field("name",fromHome?"最終目標":"プロジェクト名","text",existing?.name,true)+field("description","説明","textarea",existing?.description)+(editing?field("status","状態","select",existing.status,false,statusOptions(["ACTIVE","PAUSED","COMPLETED","ARCHIVED"])):"");
  if(kind==="goals") fields=field("title","目標名","text",existing?.title,true)+field("description","説明","textarea",existing?.description)+(!editing?field("parent_goal_id","親目標","select","",false,goalOptions()):field("status","状態","select",existing.status,false,statusOptions(["PLANNED","ACTIVE","BLOCKED","COMPLETED","ARCHIVED"])))+field("priority","優先度","number",existing?.priority??100);
  if(kind==="decisions") fields=field("title","決定名","text",existing?.title,true)+field("decision","決定内容","textarea",existing?.decision,true)+field("reason","理由","textarea",existing?.reason)+field("goal_id","関連目標","select",existing?.goal_id||"",false,goalOptions());
  if(kind==="contexts") fields=field("title","タイトル","text",existing?.title,true)+field("type","参考情報の種別","select",existing?.type||"REFERENCE",false,statusOptions(["REQUIREMENT","CONSTRAINT","BACKGROUND","RESEARCH","CHARACTER","WORLD_SETTING","TECHNICAL","REFERENCE","SUMMARY","OTHER"]))+field("content","本文","textarea",existing?.content,true)+field("source","情報源","text",existing?.source)+field("goal_id","関連目標","select",existing?.goal_id||"",false,goalOptions())+field("task_id","関連タスク","select",existing?.task_id||"",false,[{value:"",label:"関連なし"},...state.tasks.map(item=>({value:item.id,label:item.title}))]);
  if(kind==="notes") fields=field("title","タイトル（任意）","text",existing?.title)+field("content","本文","textarea",existing?.content,true)+(editing?field("status","状態","select",existing.status,false,statusOptions(["INBOX","ORGANIZED","ARCHIVED"])):"");
  if(kind==="artifacts") {fields=field("file","ファイル","file","",true)+field("description","説明","textarea");submitLabel="アップロード";}
  const title=fromHome?"最終目標を追加":existing ? `${viewName(kind)}を編集` : kind==="artifacts"?"ファイルを追加":`${viewName(kind)}を作成`;
  openDialog(title,project()?.name||"作業場所",fields,submitLabel,async data=>{
    if(kind==="artifacts"){
      const upload=new FormData();
      upload.append("file",data.get("file"));
      if(data.get("description"))upload.append("description",data.get("description"));
      await request(endpoint,{method:"POST",body:upload});
      return;
    }
    let payload=pick(data,kind==="projects"?["name","description","status"]:kind==="goals"?["title","description","parent_goal_id","status","priority"]:kind==="decisions"?["title","decision","reason","goal_id"]:kind==="contexts"?["title","type","content","source","goal_id","task_id"]:["title","content","status"]);
    if(kind==="goals")payload.priority=Number(data.get("priority"));
    if(!editing){
      payload=clean(payload);
      if(kind==="notes" && !payload.title)delete payload.title;
      if(kind==="decisions" && state.supersedesId) {payload.supersedes_decision_id=state.supersedesId;state.supersedesId="";}
    } else {
      const allowed=kind==="goals"?["title","description","status","priority"]:Object.keys(payload);
      payload=Object.fromEntries(allowed.filter(name=>String(payload[name]??"")!==String(existing[name]??"")).map(name=>[name,payload[name]]));
      if(!Object.keys(payload).length){dialog.close();return;}
    }
    const target=editing?`/${kind}/${existing.id}`:endpoint;
    await request(target,{method:editing?"PATCH":"POST",body:JSON.stringify(payload)});
    if(kind==="projects")await loadProjects();
  });
}
async function versionEditor(artifact) {
  openDialog("新しい版を追加",artifact.name,field("file","ファイル","file","",true),"追加",async data=>{
    const upload=new FormData();upload.append("file",data.get("file"));
    await request(`/artifacts/${artifact.id}/versions`,{method:"POST",body:upload});
  });
}
async function moveGoal(goal) {
  const options=[{value:"",label:"最上位へ移動"},...state.goals.filter(item=>item.id!==goal.id).map(item=>({value:item.id,label:item.title}))];
  openDialog("目標を移動",goal.title,field("new_parent_goal_id","移動先の親目標","select",goal.parent_goal_id||"",false,options),"移動",async data=>{
    await request(`/goals/${goal.id}/move`,{method:"POST",body:JSON.stringify({parent_goal_id:data.get("new_parent_goal_id")||null})});
  });
}
async function download(artifact,version=null) {
  const path=`/artifacts/${artifact.id}`+(version===null?"/download":`/versions/${version}/download`);
  const token=session();
  const response=await fetch(API+path,{headers:token?{Authorization:`Bearer ${token}`}:{}});
  if(!response.ok){
    let body={};try{body=await response.json();}catch{}
    const error=body.error||{};
    throw new Error((publicErrorMessage(response.status,error.code))+(error.request_id?`\nRequest ID: ${error.request_id}`:""));
  }
  const blob=await response.blob();
  const metadata=state.versions?.find(item=>item.version===version);
  const fileName=metadata?.file_name||artifact.name||"download";
  const url=URL.createObjectURL(blob);
  const link=document.createElement("a");
  link.href=url;link.download=fileName;document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),60000);
}
async function searchPage(current = beginViewRead()) {
  const query=state.search||"";
  main.innerHTML=heading("検索","プロジェクト内の情報を横断して探します。")+
    `<form id="search-page-form" class="toolbar"><input id="search-page-input" type="search" value="${esc(query)}" placeholder="検索語を入力" aria-label="検索語"><button class="button primary">検索</button></form><div id="search-result" class="panel">${empty("検索語を入力","決定、参考情報、タスクなどを探せます。")}</div>`;
  if(!query)return;
  const result=await viewRequest(current, `/search?q=${encodeURIComponent(query)}&project_id=${encodeURIComponent(state.projectId)}`);
  document.getElementById("search-result").innerHTML=result.items.length?result.items.map(item=>`<div class="record search-results"><span class="record-title">${esc(item.title)} ${badge(item.status,item.entity_type==='decision'?'decisions':state.view)}</span><span class="record-sub">${esc(uiLabel(item.entity_type))} / ${date(item.updated_at)}</span><span class="record-body">${esc(item.content)}</span></div>`).join(""):empty("結果がありません","別の語で検索してください。");
}
function uiSelectionReason(reason) {
  if(reason==='same goal')return '同じ目標に関連';
  const match=/^(decision|task) status: ([A-Z_]+)$/.exec(reason);
  if(match)return (match[1]==='decision'?'決定の状態：':'タスクの状態：')+uiLabel(match[2],match[1]==='decision'?'decisions':'tasks');
  return ({'text match':'検索語に一致','candidate':'候補','query match':'検索語に一致','recent':'最近更新','explicit selection':'明示的に選択'})[reason]||reason;
}
async function previewPage(current = beginViewRead()) {
  if(needProject())return;
  main.innerHTML=heading("AIに渡す情報の確認","AIに渡す情報の選択結果と上限を確認します。")+
    `<form id="preview-form" class="panel panel-pad"><div class="field"><label for="preview-query">調べたいこと</label><input id="preview-query" name="query" required placeholder="例：現在のプロジェクト方針"></div><div class="split"><div class="field"><label for="preview-items">最大件数</label><input id="preview-items" name="max_context_items" type="number" min="1" max="200" value="10"></div><div class="field"><label for="preview-chars">最大文字数</label><input id="preview-chars" name="max_characters" type="number" min="1" max="200000" value="10000"></div></div><button class="button primary">確認を作成</button></form><div id="preview-result" style="margin-top:18px"></div>`;
}
async function settings(current = beginViewRead()) {
  let online=false;
  try{const response=await fetch("/health",{cache:"no-store"});online=response.ok;}catch{}
  if (!current()) return;
  main.innerHTML=heading("設定・状態","この端末の接続状態を確認します。")+
    `<section class="panel panel-pad"><h2>接続</h2><p><span class="status-pill ${online?"":"offline"}"></span>Backend: ${online?"Online":"Offline"}</p><p>MCP: 状態はBackendから取得します（stdio）。</p><p>保存場所やバックアップの設定は、現在のアプリ設定を使用します。</p></section>`;
}
async function approvalsPage(current = beginViewRead()) {
  const approvals = await viewRequest(current, "/approvals");
  const target = new URLSearchParams(location.hash.split("?")[1] || "").get("approval_id");
  if (target && approvals.some(item => item.id === target) && !state.approvalSelected) state.approvalSelected = target;
  const pending = approvals.filter(item => item.status === "PENDING");
  document.getElementById("approval-count").textContent = pending.length;
  const list = approvals.length ? approvals.map(item => `<button type="button" class="record ${item.id===state.approvalSelected?"selected":""}" data-action="approval-select" data-id="${esc(item.id)}"><span class="record-title">${esc(uiLabel(item.operation))} ${badge(item.status)}</span><span class="record-sub">${esc(uiLabel(item.requested_by))}　${date(item.created_at)}</span>${item.reason ? `<span class="record-body">${esc(item.reason)}</span>` : ""}</button>`).join("") : empty("承認待ちはありません","承認待ちの変更申請はありません。");
  main.innerHTML = heading("承認","AIから届いた承認が必要な変更申請を確認し、利用者として判断します。") + `<div class="grid"><section class="panel"><div class="panel-head"><h2>承認一覧</h2><span>${pending.length}件の承認待ち / ${approvals.length}件（全件）</span></div>${list}</section><aside class="panel" id="approval-detail">${empty("承認申請を選択","一覧から選ぶと内容確認を表示します。")}</aside></div>`;
  if (state.approvalSelected && approvals.some(item => item.id === state.approvalSelected)) await approvalDetail(approvals.find(item => item.id === state.approvalSelected), current);
}
async function backupsPage(current = beginViewRead()) {
  const result = await viewRequest(current, "/backups");
  if (restoreLocked()) return;
  const rows = result.length ? result.map(item => `<button type="button" class="record" data-action="backup-select" data-id="${esc(item.backup_id)}"><span class="record-title">${esc(item.backup_id)} ${badge(item.status)}</span><span class="record-sub">${date(item.created_at)}　${esc(uiLabel(item.verification_result))}　${esc(item.backup_size)} バイト</span></button>`).join("") : empty("バックアップがありません","「バックアップを作成」から作成できます。");
  main.innerHTML = heading("バックアップ","現在のデータを検証済みのファイルとして保存します。",button("バックアップを作成","backup-create","primary")) + `<div class="grid"><section class="panel"><div class="panel-head"><h2>バックアップ一覧</h2><span>${result.length}件</span></div>${rows}</section><aside class="panel" id="backup-detail">${empty("バックアップを選択","一覧から選ぶと詳細を表示します。")}</aside></div>`;
}
async function backupDetail(item) {
  if (restoreLocked() || state.validationBusy) return;
  discardReview();
  state.backupSelected = item;
  const host = document.getElementById("backup-detail");
  if (!host) return;
  host.innerHTML = `<div class="detail"><h2>バックアップの詳細</h2>${badge(item.status)}${restoreFacts([["バックアップ ID",item.backup_id],["作成日時",date(item.created_at)],["状態",uiLabel(item.status)],["検証結果",uiLabel(item.verification_result)],["バックアップの容量",`${item.backup_size} バイト`],["形式の版",item.format_version],["アプリの版",item.application_version],["データ構造の版",item.schema_version],["データベースの検証結果",uiLabel(item.database?.verification)],["成果物の数",item.artifact_count],["成果物の合計容量",`${item.artifact_total_size} バイト`]])}<div class="detail-actions">${item.status==="COMPLETED"?button("復元できるか検証","restore-validate","primary"):"<p>未完了のバックアップは復元できません。</p>"}</div></div>`;
}

async function validateForRestore() {
  if (state.validationBusy || restoreLocked() || !state.backupSelected) return;
  if (state.backupBusy) { toast("バックアップ完了後に検証してください。",true); return; }
  discardReview();
  state.validationBusy = true;
  lockRestoreShell(true);
  const id = state.backupSelected.backup_id;
  const host = document.getElementById("backup-detail");
  host.innerHTML = '<div class="loading" role="status">復元できるか検証中…</div>';
  document.querySelectorAll('[data-action="backup-select"], [data-action="backup-create"]').forEach(node=>node.disabled=true);
  const started = performance.now();
  try {
    const review = await request(`/backups/${encodeURIComponent(id)}/validate`,{method:"POST"});
    if (restoreLocked() || state.view!=="backups" || state.backupSelected?.backup_id!==id) return;
    const valid = ["VALID","VALID_REQUIRES_MIGRATION"].includes(review.status) && /^[0-9a-f]{64}$/.test(review.review_token || "") && review.backup_id===id && review.review_expires_in>0;
    const warnings = `<div class="restore-warning"><strong>現在のプロジェクトデータと成果物を置き換えます</strong><p>復元開始前に緊急バックアップを作成します。処理中は通常操作を行えません。完了後はアプリの再起動が必要です。</p></div>`;
    host.innerHTML = `<section class="detail restore-review" tabindex="-1" aria-labelledby="restore-review-title"><h2 id="restore-review-title">復元内容の確認</h2>${badge(review.status)}${restoreFacts([["バックアップ ID",review.backup_id],["作成日時",date(review.created_at)],["バックアップの状態",uiLabel(review.backup_status)],["バックアップの容量",`${review.backup_size ?? 0} バイト`],["形式の版",review.format_version],["アプリの版",review.application_version],["データ構造の版",review.schema_version],["検証結果",uiLabel(review.status)],["データ形式の更新が必要",review.requires_migration?"はい":"いいえ"],["データベースの検証",review.database_valid],["成果物の検証",review.artifacts_valid],["成果物の数",review.artifact_count],["成果物の合計容量",`${review.artifact_total_size} バイト`],["復元用作業領域の推定容量",`${review.restore_space_required} バイト`]])}<p>容量は作業領域の概算です。実行時には緊急バックアップと安全余裕も含めて空き容量を確認します。</p>${review.requires_migration?'<p class="approval-warning">このバックアップは復元中に現在のデータ構造へ更新されます。</p>':""}${valid?warnings:`<div class="restore-warning" role="alert"><strong>検証不合格 — 復元できません</strong><p>バックアップの構造・互換性・整合性の検証に失敗しました。</p><ul>${(review.errors||[]).map(code=>`<li>${esc(/^[A-Z_]{1,80}$/.test(code)?code:"INVALID_PACKAGE")}</li>`).join("")}</ul></div>`}${review.request_id?`<p class="request-id">照会ID: ${esc(review.request_id)}</p>`:""}${valid?'<p id="review-expiry" role="status">内容確認は最大10分間・1回限り有効です。</p><label class="restore-confirm"><input type="checkbox" id="restore-confirm">現在のデータがこのバックアップの状態へ置き換えられることを理解しました</label><div class="detail-actions"><button type="button" class="button danger" data-action="restore-execute" disabled>このバックアップで現在のデータを置き換える</button>': '<div class="detail-actions">'}${button("取消してバックアップの詳細へ","restore-cancel")}</div></section>`;
    if (valid) {
      state.restoreReview = {...review, expires:started+review.review_expires_in*1000};
      reviewTimer = setTimeout(expireReview,Math.max(0,state.restoreReview.expires-performance.now()));
    }
    host.firstElementChild.focus();
  } catch(error) {
    if (!restoreLocked() && state.view==="backups") {
      host.innerHTML = `<div class="detail" tabindex="-1"><h2>検証に失敗しました</h2>${restoreNotice(error)}${button("もう一度検証","restore-validate")}</div>`;
      host.firstElementChild.focus();
    }
  } finally {
    state.validationBusy = false;
    lockRestoreShell(restoreLocked());
    document.querySelectorAll('[data-action="backup-select"], [data-action="backup-create"]').forEach(node=>node.disabled=restoreLocked());
  }
}
function expireReview() {
  if (!state.restoreReview) return;
  discardReview();
  const box = document.getElementById("restore-confirm");
  if (box) { box.checked=false; box.disabled=true; }
  const button = main.querySelector('[data-action="restore-execute"]');
  if (button) button.disabled=true;
  const note = document.getElementById("review-expiry");
  if (note) { note.textContent=restoreMessages.REVIEW_EXPIRED; note.insertAdjacentHTML("afterend",buttonMarkupForRevalidation()); }
}
function buttonMarkupForRevalidation() { return button("もう一度検証","restore-validate","primary"); }
async function executeRestore() {
  const review = state.restoreReview;
  if (restoreLocked() || state.validationBusy || state.backupBusy || !review || !document.getElementById("restore-confirm")?.checked) return;
  if (performance.now()>=review.expires) { expireReview(); return; }
  discardReview(); // One attempt only; never retain the nonce after submitting.
  state.restoreBusy = true;
  restoreBlocking();
  try {
    const result = await request(`/backups/${encodeURIComponent(review.backup_id)}/restore`,{method:"POST",body:JSON.stringify({confirmed:true,review_token:review.review_token})});
    state.restoreBusy = false;
    state.restoreBlock = result.status==="COMPLETED" && result.restart_required===true ? result : {uncertain:true};
    restoreBlocking();
  } catch(error) {
    state.restoreBusy = false;
    handleRestoreFailure(error);
  }
}

function snapshotFields(decision) {
  return [["タイトル", decision.title], ["決定", decision.decision], ["理由", decision.reason], ["状態", uiLabel(decision.status,'decisions')], ["関連目標", decision.goal_id], ["置換元の決定", decision.supersedes_decision_id]].filter(([, value]) => value !== null && value !== undefined && value !== "").map(([label, value]) => `<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join("");
}
async function approvalDetail(approval, current = viewReadCurrent()) {
  const host = document.getElementById("approval-detail");
  if (!host || !approval) return;
  document.querySelectorAll(".record[data-action='approval-select']").forEach(node => node.classList.toggle("selected", node.dataset.id === approval.id));
  const decision = await viewRequest(current, `/decisions/${approval.decision_id}`);
  const previous = approval.operation === "SUPERSEDE" && decision.supersedes_decision_id
    ? await viewRequest(current, `/decisions/${decision.supersedes_decision_id}`) : null;
  const fields = [["操作", uiLabel(approval.operation)], ["対象の種別", "決定"], ["対象ID", approval.decision_id], ["申請者", uiLabel(approval.requested_by)], ["申請日時", date(approval.created_at)], ["理由", approval.reason], ["状態", uiLabel(approval.status,'approvals')]];
  const fieldRows = fields.filter(([, value]) => value !== null && value !== undefined && value !== "").map(([label, value]) => `<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join("");
  const beforeView = previous ? `<h3>旧決定 変更前</h3><div class="approval-snapshot"><strong>${esc(uiLabel(previous.status,'decisions'))}</strong><dl class="facts">${snapshotFields(previous)}</dl></div><h3>旧決定 変更後</h3><div class="approval-snapshot"><strong>置換済み</strong><dl class="facts">${snapshotFields({...previous, status: "SUPERSEDED"})}</dl></div><h3>新決定 変更前</h3>` : "<h3>変更前</h3>";
  const afterStatus = "ACTIVE";
  const actions = approval.status === "PENDING" ? `<div class="detail-actions"><button type="button" class="button primary" data-action="approval-approve" data-id="${esc(approval.id)}" ${state.approvalBusy?"disabled":""}>承認して実行</button><button type="button" class="button danger" data-action="approval-reject" data-id="${esc(approval.id)}" ${state.approvalBusy?"disabled":""}>却下</button></div>` : "";
  const note = approval.status === "CONFLICTED" ? `<p class="approval-warning">申請作成後に対象決定が変更されたため、実行されませんでした。</p>` : "";
  host.innerHTML = `<div class="detail"><h2>承認内容の確認</h2>${badge(approval.status)}${note}<dl class="facts">${fieldRows}</dl>${beforeView}<div class="approval-snapshot"><strong>${esc(uiLabel(decision.status,'decisions'))}</strong><dl class="facts">${snapshotFields(decision)}</dl></div><h3>新決定 変更後</h3><div class="approval-snapshot"><strong>${esc(uiLabel(afterStatus,'decisions'))}</strong><dl class="facts">${snapshotFields({...decision, status: afterStatus})}</dl></div>${actions}</div>`;
}

async function perform(action, element) {
  if (action.startsWith("step-")) { await stepAction(action, element); return; }
  if (restoreLocked() || state.validationBusy) return;
  if(action==="restore-validate"){await validateForRestore();return;}
  if(action==="restore-execute"){await executeRestore();return;}
  if(action==="restore-cancel"){discardReview();await backupDetail(state.backupSelected);main.querySelector('[data-action="restore-validate"]')?.focus();return;}
  if(action==="retry"){await route();return;}
  if(action==="approval-select"){state.approvalSelected=element.dataset.id;await approvalDetail((await request("/approvals")).find(item=>item.id===state.approvalSelected));return;}
  if(action==="backup-select"){await backupDetail((await request(`/backups/${encodeURIComponent(element.dataset.id)}`)));return;}
  if(action==="backup-create"){
    if(state.backupBusy)return;
    state.backupBusy=true; element.disabled=true; element.textContent="バックアップを作成中…";
    if (state.restoreReview) await backupDetail(state.backupSelected);
    try{await request("/backups",{method:"POST"});toast("バックアップを作成しました。");await backupsPage();}
    catch(error){if (!error.obsoleteView) toast(error.message,true);}
    finally{state.backupBusy=false;}
    return;
  }
  if(action==="approval-approve" || action==="approval-reject"){
    if(state.approvalBusy)return;
    if(!window.confirm(action==="approval-approve"?"この変更申請を承認して実行しますか？確認した変更内容が反映されます。":"この変更申請を却下しますか？変更は実行されません。"))return;
    state.approvalBusy=true;
    try{await request(`/approval-requests/${element.dataset.id}/${action==="approval-approve"?"approve":"reject"}`,{method:"POST"});toast(action==="approval-approve"?"承認して実行しました。":"承認申請を却下しました。");await approvalsPage();}finally{state.approvalBusy=false;}
    return;
  }
  if(action==="read-refresh"){if(dashboardUI&&topCurrent(dashboardUI)){await continuityRead('overview',dashboardUI.current,document.getElementById('dashboard-overview'));}else await renderRoute();return;}
  if(action==="new-project"){await editor("projects");return;}
  if(action==="work-plan"){workPlan();return;}
  if(action==="open-workboard"){
    const picker=document.getElementById("project-select");
    if(!state.projects.some(item=>item.id===element.dataset.id))return;
    picker.value=element.dataset.id;
    if(changeProject(picker))navigate("workboard");
    return;
  }
  if(action==="new-task"){if(!needProject())await editor("tasks");return;}
  if(action==="new"){await editor(state.view);return;}
  if(action==="select"){state.selected=element.dataset.id;await detail();return;}
  const item=state.items.find(row=>row.id===state.selected);
  if(!item)return;
  if(action==="delete-project" && state.view==="projects"){await confirmProjectDeletion(item);return;}
  if(state.view==='tasks'&&['complete','archive'].includes(action)){
    if(!window.confirm(action==='complete'?'このタスクを完了にしますか？':'このタスクを保管しますか？'))return;
    await taskEditor(item,action);const ctx=taskUI.active;
    if(ctx?.base?.id===item.id&&ctx.operation===action)await taskSave(ctx);return;
  }
  if(action==="edit"){await editor(state.view,item);return;}
  if(action==="move"){await prepareRelations();await moveGoal(item);return;}
  if(action==="supersede"){state.supersedesId=item.id;await editor("decisions");return;}
  if(action==="new-version"){await versionEditor(item);return;}
  if(action==="download"){await download(item);return;}
  if(action==="download-version"){await download(item,Number(element.dataset.version));return;}
  const confirmText={
    activate:"この決定を確定します。確定後は内容を直接編集できません。続けますか？",
    complete:"このタスクを完了にしますか？",
    archive:"この項目を保管しますか？"
  };
  if(confirmText[action] && !window.confirm(confirmText[action]))return;
  const target=action==="activate"?`/decisions/${item.id}/activate`:action==="complete"?`/tasks/${item.id}/complete`:`/${state.view}/${item.id}/archive`;
  if(action==="archive" && state.view==="notes") await request(`/notes/${item.id}`,{method:"PATCH",body:JSON.stringify({status:"ARCHIVED"})});
  else await request(target,{method:"POST"});
  if(action==="archive" && state.view==="projects") await loadProjects();
  toast(action==="activate"?"確定しました。":action==="complete"?"完了にしました。":"保管しました。");
  state.selected="";
  await collection();
}

main.addEventListener("click",async event=>{
  const target=event.target.closest("[data-action]");
  if(!target)return;
  try{await perform(target.dataset.action,target);}catch(error){if (!error.obsoleteView) toast(error.message,true);}
});
main.addEventListener("change",async event=>{
  if (restoreLocked() || state.validationBusy) return;
  if(event.target.id==="restore-confirm"){
    if(state.restoreReview && performance.now()>=state.restoreReview.expires){expireReview();return;}
    main.querySelector('[data-action="restore-execute"]').disabled=!event.target.checked || !state.restoreReview;
    return;
  }
  const stateKeys={"list-filter":"filter","goal-filter":"goalFilter","priority-filter":"priorityFilter","operation-filter":"operationFilter"};
  if(stateKeys[event.target.id]){state[stateKeys[event.target.id]]=event.target.value;state.selected="";try{await collection();}catch(error){errorPanel(error);}}
});
main.addEventListener("input",event=>{
  if(event.target.id!=="list-search")return;
  const term=event.target.value.toLowerCase();
  let count=0;
  document.querySelectorAll(".record[data-id]").forEach(row=>{
    const show=row.textContent.toLowerCase().includes(term);
    row.hidden=!show;if(show)count++;
  });
  const counter=document.querySelector(".panel-head span");
  if(counter)counter.textContent=count+"件";
});
main.addEventListener("submit",async event=>{
  if (restoreLocked() || state.validationBusy) { event.preventDefault(); return; }
  if(event.target.id==="search-page-form"){
    event.preventDefault();
    state.search=document.getElementById("search-page-input").value.trim();
    try{await searchPage();}catch(error){errorPanel(error);}
  }
  if(event.target.id==="preview-form"){
    event.preventDefault();
    const data=new FormData(event.target);
    const host=document.getElementById("preview-result");
    host.innerHTML='<div class="loading">確認を作成中…</div>';
    try{
      const result=await request(`/projects/${state.projectId}/context-preview`,{
        method:"POST",body:JSON.stringify({
          query:data.get("query"),max_context_items:Number(data.get("max_context_items")),
          max_characters:Number(data.get("max_characters"))
        })
      });
      host.innerHTML=`<div class="stats"><div class="stat"><strong>${result.metadata.selected_count}</strong><span>選択した項目</span></div><div class="stat"><strong>${result.metadata.candidate_count}</strong><span>候補</span></div><div class="stat"><strong>${result.metadata.characters}</strong><span>使用文字数</span></div></div><div class="section-stack">${result.items.map(item=>`<section class="panel panel-pad"><h3>${esc(item.title)}</h3><p class="record-sub">${esc(uiLabel(item.entity_type))} / 関連度 ${esc(item.selection.score)} / ${esc(item.selection.reasons.map(uiSelectionReason).join("、"))}</p><pre class="preview-text">${esc(item.content)}</pre></section>`).join("")||empty("項目がありません","検索語を変えてください。")}</div>`;
    }catch(error){host.innerHTML=`<div class="error-panel">${esc(errorText(error))}</div>`;}
  }
});
function changeProject(picker){
  if (restoreLocked() || state.validationBusy) return false;
  if (!allowStepLeave()) { picker.value = state.projectId; return false; }
  clearStepDrafts();
  readGeneration++;
  if (location.hash.startsWith('#/ownerReview') || location.hash.startsWith('#/today?') || location.hash.startsWith('#/tasks?')) history.replaceState(null,'','#/'+(state.view === 'ownerReview' ? 'resume' : state.view));
  stepUI.hash = location.hash;
  if (location.hash.startsWith('#/resume?')) history.replaceState(null,'','#/resume');
  state.projectId=picker.value;
  localStorage.setItem("ai-project-os.project",state.projectId);
  document.getElementById("breadcrumb-project").textContent=project()?.name||"プロジェクト未選択";
  state.filter="";state.selected="";
  return true;
}
document.getElementById("project-select").addEventListener("change",event=>{
  if(changeProject(event.target))route();
});
document.getElementById("menu-toggle").addEventListener("click",()=>{
  const sidebar=document.getElementById("sidebar");
  const open=sidebar.classList.toggle("open");
  document.getElementById("menu-toggle").setAttribute("aria-expanded",String(open));
});
document.getElementById("global-search").addEventListener("submit",event=>{
  event.preventDefault();
  if (restoreLocked() || state.validationBusy) return;
  state.search=document.getElementById("search-input").value.trim();
  navigate("search");
  if(state.view==="search")searchPage().catch(error=>errorPanel(error));
});
document.getElementById("dialog-close").addEventListener("click",()=>dialog.close());
document.getElementById("dialog-cancel").addEventListener("click",()=>dialog.close());
dialog.addEventListener("close",()=>{state.supersedesId="";});
window.addEventListener("hashchange",()=>{
  if (!allowStepLeave()) { history.replaceState(null,'',stepUI.hash); return; }
  clearStepDrafts(); stepUI.hash=location.hash;
  state.approvalSelected="";
  state.filter="";state.goalFilter="";state.priorityFilter="";state.operationFilter="";route();});

async function checkHealth(){
  const node=document.getElementById("connection-status");
  try{const response=await fetch("/health",{cache:"no-store"});if(!response.ok)throw Error();
    node.innerHTML='<span class="status-pill"></span>接続中';
  }catch{node.innerHTML='<span class="status-pill offline"></span>接続できません';}
}
async function start(){
  await checkHealth();
  try {
    await loadProjects();
    if (!["home","approvals"].includes(requestedView())) await refreshApprovalBadge();
    await route();
  } catch (error) { errorPanel(error); }
}
// Step 3F: drafts and outstanding requests stay in memory, never in browser storage.
const stepUI = {context:null, hash:location.hash, timezone:'Asia/Tokyo', drafts:new Map(), operations:new Map(), confirmation:null};
const stepDialog = document.getElementById('step-confirm');
const stepDay = timezone => {
  const parts = new Intl.DateTimeFormat('en-CA',{timeZone:timezone,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());
  const part = name => parts.find(p=>p.type===name).value;
  return `${part('year')}-${part('month')}-${part('day')}`;
};
function stepTime(value, timezone=stepUI.timezone) {
  if (!value) return '—';
  return date(value,timezone);
}
function ownerReviewLink(id) {
  return validSessionId(id) ? actionLink('この作業の提案を確認',`#/ownerReview?session_id=${encodeURIComponent(id)}`) : '';
}
function stepDirty() { return Boolean(stepUI.context?.orphanDrafts?.length) || stepUI.drafts.size>0 || Boolean(stepUI.confirmation) || stepUI.operations.size>0; }
function allowStepLeave() { return allowTaskLeave() && (!stepDirty() || window.confirm('未保存の操作があります。保存中の要求はサーバーで完了する場合があります。画面を離れますか？')); }
function clearStepDrafts() { discardTaskEditor(); stepUI.drafts.clear(); closeStepConfirmation(); }
function closeStepConfirmation() {
  stepUI.confirmation=null;
  if (stepDialog?.open) stepDialog.close();
}
const stepKey = ctx => ctx.kind==='today' ? `today:${ctx.project}:${ctx.day}:${ctx.timezone}` : `review:${ctx.project}:${ctx.session}`;
function stepCurrent(ctx) { return stepUI.context===ctx && ctx.current() && !restoreLocked(); }
const stepFrozen = ctx => stepUI.operations.has(ctx.key) || Boolean(ctx.savedOrderUnknown);
const reviewDraftKey = (ctx,index) => JSON.stringify([ctx.key,ctx.data.proposed_actions[index].action_id]);
const reviewDecisions = [['ACCEPTED','採用'],['MODIFIED','修正'],['REJECTED','却下']];
function setReviewDraft(ctx, index, decision, modified) {
  const key=reviewDraftKey(ctx,index);
  // Returning both controls to their initial values leaves no unsaved edit.
  // Hidden correction text remains a draft even when another choice is displayed.
  if(decision==='ACCEPTED'&&modified==='')stepUI.drafts.delete(key);
  else stepUI.drafts.set(key,{decision,modified});
}
function stepErrorText(error) {
  if (!error.apiResponse) return '通信または応答の確認に失敗しました。保存操作の場合は結果不明です。再送前に再取得して現在値を確認してください。';
  const messages={401:'認証が無効です。アプリを再起動してください。',403:'接続元が許可されていません。通常の起動経路を確認してください。',421:'接続先が許可されていません。通常の起動経路を確認してください。',404:'対象が見つかりません。別の対象への自動切替は行いません。',422:'入力、対象の組合せ、または保存情報を確認してください。保存情報の自動補正は行いません。',409:'競合、日付、状態、または上限を確認してください。再取得後、現在値と入力を比較して再確認してください。',500:'処理に失敗しました。再取得して現在値を確認してください。'};
  return messages[error.httpStatus] || '要求を処理できませんでした。再取得して現在値を確認してください。';
}
function stepError(error) {
  const id=typeof error.requestId==='string' && /^[\x20-\x7e]{1,100}$/.test(error.requestId) ? error.requestId : '';
  return `<div class="error-panel" role="alert" tabindex="-1"><p>${esc(stepErrorText(error))}</p>${error.httpStatus?`<p>HTTP ${esc(error.httpStatus)}</p>`:''}${id?`<p>照会ID: ${esc(id)}</p>`:''}</div>`;
}
function stepFailure(ctx,error) {
  if (!stepCurrent(ctx)) return;
  if(error.manual_recovery_required || error.restart_required) { state.restoreBlock=error; restoreBlocking(); return; }
  ctx.error=error;
  renderStep(ctx);
  main.querySelector('.error-panel')?.focus();
}
async function stepRead(path) { return request(path,{cache:'no-store'}); }
function stepBase(ctx) { return `/projects/${encodeURIComponent(ctx.project)}`; }
function stepReadPath(ctx) { return ctx.kind==='today' ? `${stepBase(ctx)}/today?date=${encodeURIComponent(ctx.day)}&timezone=${encodeURIComponent(ctx.timezone)}` : `${stepBase(ctx)}/work-sessions/${encodeURIComponent(ctx.session)}/owner-review`; }
async function todayPage(current=beginViewRead()) {
  if(restoreLocked()) {restoreBlocking();return;}
  if(needProject()) return;
  const ctx={kind:'today',project:state.projectId,timezone:stepUI.timezone,current, data:null, extra:null, overview:null};
  ctx.day=stepDay(ctx.timezone); ctx.key=stepKey(ctx); stepUI.context=ctx;
  main.innerHTML=heading('今日の作業','計画を取得しています。')+'<p role="status">読み込み中…</p>';
  const target=new URLSearchParams(location.hash.split('?')[1]||'').get('task_id');
  try {
    const data=await stepRead(stepReadPath(ctx)); if(!stepCurrent(ctx)) return;
    ctx.data=data;
    if (target!==null) {
      if(!validSessionId(target)) throw Object.assign(new Error(),{apiResponse:true,httpStatus:422});
      const task=await stepRead(`/tasks/${encodeURIComponent(target)}`); if(!stepCurrent(ctx)) return;
      if(task.project_id!==ctx.project) throw Object.assign(new Error(),{apiResponse:true,httpStatus:422});
      ctx.extra=task;
    }
    renderStep(ctx);
  } catch(error) { stepFailure(ctx,error); return; }
  // Separate request and source timestamp: this is not the Today snapshot.
  try { const data=await stepRead(`${stepBase(ctx)}/overview`); if(stepCurrent(ctx)) { ctx.overview=data; renderStepKeepingFocus(ctx); } }
  catch(error) { if(stepCurrent(ctx)) { if(error.manual_recovery_required||error.restart_required) { stepFailure(ctx,error); return; } ctx.overviewError=true; renderStepKeepingFocus(ctx); } }
}
async function ownerReviewPage(current=beginViewRead()) {
  if(restoreLocked()) {restoreBlocking();return;}
  if(needProject()) return;
  const sessionId=new URLSearchParams(location.hash.split('?')[1]||'').get('session_id');
  const ctx={kind:'review',project:state.projectId,session:sessionId,current,data:null}; ctx.key=stepKey(ctx); stepUI.context=ctx;
  if(!sessionId) { main.innerHTML=heading('提案の確認','作業記録を選択してください。')+'<a href="#/resume">作業再開で対象の作業記録を確認</a>'; return; }
  if(!validSessionId(sessionId)) { stepFailure(ctx,Object.assign(new Error(),{apiResponse:true,httpStatus:422})); return; }
  main.innerHTML=heading('提案の確認','提案を取得しています。')+'<p role="status">読み込み中…</p>';
  try { const data=await stepRead(stepReadPath(ctx)); if(stepCurrent(ctx)) { ctx.data=data; renderStep(ctx); } }
  catch(error) { stepFailure(ctx,error); }
}
function stepButton(label,action,index,disabled=false) {
  return `<button type="button" class="button secondary" data-action="step-${action}"${index==null?'':` data-index="${index}"`}${disabled?' disabled':''}>${esc(label)}</button>`;
}
function taskFacts(task,ctx) {
  return restoreFacts([['タスクの状態',uiStates[task.status]||task.status],['優先度',task.priority],['期限',stepTime(task.due_at,ctx.timezone)],['実完了日時',stepTime(task.completed_at,ctx.timezone)],['タスク更新時刻',stepTime(task.updated_at,ctx.timezone)],['参照状態',uiReferences[task.reference_state || (task.archived_at?'ARCHIVED':'FOUND')] || task.reference_state]])+
    `${task.blocked?'<p class="approval-warning">待ち・詰まり：選択可能ですが、実行可能性を保証しません。</p>':''}${task.stale?'<p class="approval-warning">長期間未更新（168時間以上）</p>':''}`;
}
function renderToday(ctx) {
  const data=ctx.data;
  if(!data) return '<a href="#/tasks">タスク管理へ</a>';
  const frozen=stepFrozen(ctx), oldDay=stepDay(ctx.timezone)!==ctx.day;
  ctx.rows=[];
  const taskRow=(task,saved,reason)=>{
    const index=ctx.rows.push({task,saved})-1, open=!task.archived_at&&['TODO','IN_PROGRESS','BLOCKED'].includes(task.status);
    const key=`${ctx.key}:${task.id}`, draft=stepUI.drafts.get(key), selected=draft?.state || saved?.state || 'SELECTED';
    const states=saved?(open?['SELECTED','DEFERRED','HELD','REMOVED']:['REMOVED']):['SELECTED'];
    const disabled=frozen||oldDay||(!saved&&(!open||data.saved.length>=20));
    const labels={SELECTED:'今日の対象',DEFERRED:'当日の延期扱い',HELD:'保留',REMOVED:'対象から外した記録'};
    return `<li class="panel panel-pad" data-row="${index}"><h3>${esc(task.title)}</h3>${reason?`<p>確認する状況: ${esc(uiReason(reason))}</p>`:''}
      ${saved?`<p>当日の取扱: ${esc(uiTodayStates[saved.state]||saved.state)} / 版 ${esc(saved.revision)}</p><p>計画行更新時刻: ${esc(stepTime(saved.updated_at,ctx.timezone))}</p>`:'<p>未登録</p>'}${taskFacts(task,ctx)}
      <label for="today-state-${index}">当日の取扱</label><select id="today-state-${index}" data-step-state="${index}"${disabled?' disabled':''}>${states.map(value=>`<option value="${value}"${selected===value?' selected':''}>${labels[value]}</option>`).join('')}</select>
      ${stepButton(saved?'取扱を保存':'今日の対象にする','today-save',index,disabled)}<a class="button secondary" href="#/tasks?task_id=${encodeURIComponent(task.id)}">タスク管理で開く</a></li>`;
  };
  const savedIds=new Set(data.saved.map(row=>row.task_id));
  // Keep candidates in server order. Already-saved candidates have no duplicate form.
  ctx.rows=[];
  const saved=ctx.savedOrderUnknown?'<li role="status">保存は確認しました。優先度順の表示を再取得するまで、選択済み一覧は表示しません。</li>':data.saved.map(row=>taskRow(row.task,row)).join('');
  const remaining=data.candidates.map(row=>savedIds.has(row.task.id)?`<li class="panel panel-pad"><h3>${esc(row.task.title)}</h3><p>選択済みです。上の選択済みタスクで操作してください。</p><p>確認する状況: ${esc(uiReason(row.reason))}</p></li>`:taskRow(row.task,null,row.reason)).join('');
  const extra=ctx.extra&&!savedIds.has(ctx.extra.id)&&!data.candidates.some(row=>row.task.id===ctx.extra.id)?`<section><h2>タスク管理から選んだ対象</h2><ul class="step-list">${taskRow(ctx.extra,null,'TASK_LIST')}</ul></section>`:'';
  return `<section class="panel panel-pad"><h2>計画</h2>${restoreFacts([['計画日',calendarDate(data.plan_date)],['タイムゾーン',data.timezone],['今日の作業の取得時刻',stepTime(data.snapshot_at,ctx.timezone)],['保存枠',`${data.saved.length}/20（全4状態を含む）`]])}
    <p>延期・保留・解除は当日の取扱記録です。タスクの期限・状態は変えず、翌日へ自動登録しません。解除・完了後も枠は回復しません。</p>
    <label for="step-timezone">計画のタイムゾーン（IANA名）</label><input id="step-timezone" value="${esc(ctx.timezone)}" autocomplete="off">${stepButton('別のタイムゾーンの計画を取得','timezone',null,frozen)}
    ${oldDay?'<p class="approval-warning" role="alert">日付が変わりました。当日を再取得するまで保存できません。</p>':''}</section>
    <section><h2>選択済みのタスク</h2><p>タスクの優先度順です。数値が小さいほど先です。今日やる対象は自分で選びます。</p><p>今日の対象: ${data.saved.filter(row=>row.state==='SELECTED').length}件</p>${data.saved.length&&!data.saved.some(row=>row.state==='SELECTED')?'<p>今日の対象はありません。当日の取扱記録を表示しています。</p>':''}<ul class="step-list">${saved||'<li>選択がありません。</li>'}</ul></section>
    <section><h2>候補（最大20件）</h2><p>優先度順です。期限や進行状況は注意情報であり、並び順を変えません。</p>${data.truncated?'<p>候補は表示上限に達しています。タスク管理からほかの未完了タスクを選べます。</p>':''}<ul class="step-list">${remaining||'<li>候補がありません。</li>'}</ul></section>${extra}
    <section class="panel panel-pad"><h2>プロジェクト全体の判断待ち</h2>${ctx.overview?`<p>概要の取得時刻: ${esc(stepTime(ctx.overview.generated_at,ctx.timezone))}（今日の作業とは別取得）</p>${readCollection('承認待ち',ctx.overview.pending_approvals,'approvals')}${readCollection('決定の下書き',ctx.overview.decision_drafts,'decisions')}`:ctx.overviewError?'<p>判断待ちの取得に失敗しました。空とは断定できません。</p><a href="#/dashboard">概要で確認</a>':'<p role="status">判断待ちを別途取得中…</p>'}</section>`;
}
function renderOwnerReview(ctx) {
  if(!ctx.data) return actionLink('作業再開へ','#/resume');
  const data=ctx.data, frozen=stepFrozen(ctx);
  return ownerDecisionExplanation()+`<section class="panel panel-pad"><h2>対象のAI作業記録</h2>${readValue(data.session)}<p>提案の取得時刻: ${esc(stepTime(data.snapshot_at))}</p><p>作業記録の更新時刻は判断の鮮度・有効期限ではありません。指定された作業記録だけを表示しています。</p>${actionLink('同じ作業記録の作業再開へ',`#/resume?session_id=${encodeURIComponent(ctx.session)}`)}</section>
    <section><h2>AIからの提案</h2><p>最大20件。未判断のまま後で判断できます。採用・修正・却下した提案は確定済みです。過去の保留記録も表示し、改めて判断できます。</p>
    <p>未判断: ${data.proposed_actions.filter(a=>a.owner_decision==='PENDING').length}件 / 過去の保留: ${data.proposed_actions.filter(a=>a.owner_decision==='DEFERRED').length}件</p>
    ${data.proposed_actions.some(a=>a.owner_decision==='DEFERRED')?'<p>過去に保留した提案があります。採用・修正・却下を選ぶか、そのまま後で判断できます。</p>':''}${data.proposed_actions.length&&data.proposed_actions.every(a=>!['PENDING','DEFERRED'].includes(a.owner_decision))?'<p>全件判断済みです。</p>':''}
    ${data.proposed_actions.length?`<ul class="step-list">${data.proposed_actions.map((action,index)=>{
      const draft=stepUI.drafts.get(reviewDraftKey(ctx,index)), editable=['PENDING','DEFERRED'].includes(action.owner_decision);
      return `<li class="panel panel-pad" data-review="${index}"><h3>提案 ${index+1}</h3>${readValue(Object.fromEntries(Object.entries(action).filter(([key])=>!['decision_history','owner_modified_value'].includes(key))))}
        <h4>現在の修正文</h4><p class="continuity-value">${esc(action.owner_modified_value??'—')}</p><details><summary>判断履歴 ${action.decision_history.length}/20件</summary><ol>${action.decision_history.map(item=>`<li>${esc(uiStates[item.status]||item.status)} / ${esc(item.decided_at?stepTime(item.decided_at):'判断時刻の記録なし')}</li>`).join('')}</ol><p>過去の修正文全文を表示する履歴ではありません。</p></details>
        ${editable?`<label for="owner-decision-${index}">記録する判断</label><select id="owner-decision-${index}" data-step-decision="${index}" aria-describedby="owner-decision-meaning"${frozen?' disabled':''}>${reviewDecisions.map(([value,label])=>`<option value="${value}"${(draft?.decision||'ACCEPTED')===value?' selected':''}>${label}を記録</option>`).join('')}</select>
        <div${draft?.decision==='MODIFIED'?'':' hidden'} data-modified-box="${index}"><label for="owner-modified-${index}">修正文</label><textarea id="owner-modified-${index}" data-step-modified="${index}" aria-describedby="owner-count-${index}"${frozen?' disabled':''}>${esc(draft?.modified||'')}</textarea><p id="owner-count-${index}">${[...(draft?.modified||'')].length}/1000文字。空白のみは保存できません。</p></div>${stepButton('内容を確認','review-confirm',index,frozen)}`:'<p>確定済み。異なる判断へ変更できません。</p>'}</li>`;
    }).join('')}</ul>`:'<p>提案がありません。</p>'}</section>
    ${nextActionPanel(data.next_action,true)}`;
}
function renderStepKeepingFocus(ctx) {
  if(!stepCurrent(ctx))return;
  const active=document.activeElement,id=main.contains(active)?active.id:null;
  const caret=active?.selectionStart;
  const value=active?.value;
  renderStep(ctx);
  if(id) { const target=document.getElementById(id);if(target&&value!==undefined)target.value=value;target?.focus({preventScroll:true});if(typeof caret==='number'&&target?.setSelectionRange)target.setSelectionRange(caret,caret); }
}
function readComparison(value,kind) {
  const displayed={...value};
  if(kind==='today'&&Object.hasOwn(displayed,'state'))displayed.state=uiTodayStates[displayed.state]||displayed.state;
  if(kind==='review'&&Object.hasOwn(displayed,'decision'))displayed.decision=uiStates[displayed.decision]||displayed.decision;
  if(Object.hasOwn(displayed,'modified')) {
    displayed.modified_value=displayed.modified;
    delete displayed.modified;
  }
  return readValue(displayed);
}
function renderStep(ctx) {
  if(!stepCurrent(ctx)) return;
  const op=stepUI.operations.get(ctx.key);
  main.innerHTML=`<div class="step-surface" aria-busy="${op?.pending?'true':'false'}">${heading(ctx.kind==='today'?'今日の作業':'提案の確認','利用者の明示操作だけを保存します。',stepButton('再取得・現在値を確認','refresh'))}
    <div id="step-result" role="status" tabindex="-1">${esc(ctx.notice||'')}</div>${ctx.error?stepError(ctx.error):''}
    ${op?`<div class="approval-warning" role="status">${op.pending?'保存中です。':'保存結果の確認・競合解消が必要です。入力を自動再送しません。再取得して比較してください。'}</div>`:''}
    ${ctx.comparison?`<section class="panel panel-pad"><h2>送信予定値と再取得した現在値の比較</h2><h3>送信予定値</h3>${readComparison(ctx.comparison,ctx.kind)}<p>現在値は下の対象に表示しています。一致していても元の要求の成功を証明するものではありません。再保存は内容確認から行ってください。</p></section>`:''}
    ${ctx.orphanDrafts?.length?`<section><h2>取得対象からなくなった提案の未保存入力</h2>${ctx.orphanDrafts.map(draft=>readComparison(draft,'review')).join('')}<p>別の提案へ自動転用しません。</p></section>`:''}${ctx.kind==='today'?renderToday(ctx):renderOwnerReview(ctx)}</div>`;
}
async function refreshStep(ctx) {
  if(!stepCurrent(ctx)||stepUI.operations.get(ctx.key)?.pending||ctx.orderReadPending) return;
  const unresolved=stepUI.operations.get(ctx.key);
  if(!unresolved&&!allowStepLeave()) return;
  const drafts=new Map(stepUI.drafts);
  const oldData=ctx.data;
  const current=beginViewRead(); ctx.current=current;
  closeStepConfirmation(); ctx.error=null;
  try {
    const data=await stepRead(stepReadPath(ctx)); if(!stepCurrent(ctx)) return;
    ctx.data=data; ctx.comparison=unresolved?.payload || (drafts.size?{message:'未保存入力を保持しています。現在値と比較してください。'}:null);
    ctx.savedOrderUnknown=false;
    if(ctx.kind==='review'&&oldData) {
      // IDs are exact opaque strings. Never move a draft to another action after reorder.
      for(const action of oldData.proposed_actions) {
        const key=JSON.stringify([ctx.key,action.action_id]);
        if(drafts.has(key)&&!data.proposed_actions.some(item=>item.action_id===action.action_id)) {
          ctx.orphanDrafts=[...(ctx.orphanDrafts||[]),{action_id:action.action_id,...drafts.get(key)}];
          drafts.delete(key);
        }
      }
    }
    stepUI.operations.delete(ctx.key);
    // Retain draft text for comparison; saving always needs a new explicit confirmation.
    stepUI.drafts=drafts;
    ctx.notice='現在値を再取得しました。入力と比較してから操作してください。';
    renderStep(ctx); main.querySelector('#step-result')?.focus();
  } catch(error) { stepFailure(ctx,error); }
}
async function readTodayAfterSave(ctx) {
  // A write returns one row, not the canonical order. Never append it and label
  // that stale array as priority order. Keep confirmed save distinct from GET failure.
  ctx.savedOrderUnknown=true;
  ctx.orderReadPending=true;
  ctx.notice='保存を確認しました。優先度順の表示を再取得しています。';
  renderStep(ctx);
  try {
    const data=await stepRead(stepReadPath(ctx));
    if(!stepCurrent(ctx))return false;
    ctx.data=data;ctx.savedOrderUnknown=false;
    return true;
  } catch(error) {
    if(stepCurrent(ctx)) {
      ctx.error=error;
      ctx.notice='保存は確認しましたが、表示の再取得に失敗しました。「再取得・現在値を確認」で表示を確認してください。保存要求は再送しません。';
      renderStep(ctx);main.querySelector('#step-result')?.focus();
    }
    return false;
  } finally {
    ctx.orderReadPending=false;
  }
}
async function stepMutate(ctx,path,payload,kind) {
  if(!stepCurrent(ctx)||stepFrozen(ctx)) return;
  const op={pending:true,payload:{...payload},kind}; stepUI.operations.set(ctx.key,op);
  renderStep(ctx);
  try {
    const result=await request(path,{method:kind==='today'?'PUT':'POST',body:JSON.stringify(payload)});
    if(!result || typeof result.changed!=='boolean' || (kind==='today'?(!result.selection||typeof result.revision!=='number'):(!result.action||typeof result.handoff_revision!=='string'))) throw Error('Unreadable mutation result');
    // Server success is retained even when this view has been left.
    stepUI.operations.delete(ctx.key);
    if(!stepCurrent(ctx)) return;
    if(kind==='today') {
      const i=ctx.data.saved.findIndex(row=>row.task_id===result.selection.task_id);
      if(i<0)ctx.data.saved.push(result.selection); else ctx.data.saved[i]=result.selection;
      stepUI.drafts.delete(`${ctx.key}:${result.selection.task_id}`);
      if(!await readTodayAfterSave(ctx))return;
    } else {
      const i=ctx.data.proposed_actions.findIndex(row=>row.action_id===result.action.action_id);
      ctx.data.proposed_actions[i]=result.action; ctx.data.handoff_revision=result.handoff_revision;
      stepUI.drafts.delete(reviewDraftKey(ctx,i));
    }
    ctx.error=null; ctx.comparison=null;
    ctx.notice=result.changed?'保存を確認しました。':'変更なし（現在値と同じです）。';
    renderStep(ctx); main.querySelector('#step-result')?.focus();
  } catch(error) {
    op.pending=false;
    if(stepCurrent(ctx)) stepFailure(ctx,error);
  }
}
async function stepAction(action,element) {
  const ctx=stepUI.context;
  if(!ctx||!stepCurrent(ctx)||state.validationBusy) return;
  if(action==='step-refresh') {
    if(ctx.kind==='today'&&stepDay(ctx.timezone)!==ctx.day) {
      if(!allowStepLeave())return; clearStepDrafts(); await todayPage(beginViewRead()); return;
    }
    await refreshStep(ctx); return;
  }
  if(action==='step-timezone') {
    if(stepFrozen(ctx))return;
    const zone=document.getElementById('step-timezone').value;
    try { stepDay(zone); } catch { stepFailure(ctx,Object.assign(new Error(),{apiResponse:true,httpStatus:422})); return; }
    if(!allowStepLeave())return;
    clearStepDrafts();stepUI.timezone=zone;
    // A タスク query from the old plan must not auto-select a target in the new one.
    history.replaceState(null,'','#/today');stepUI.hash=location.hash;
    await todayPage(beginViewRead()); return;
  }
  if(stepFrozen(ctx)||!ctx.data) return;
  const index=Number(element.dataset.index);
  if(!Number.isInteger(index)||index<0)return;
  if(action==='step-today-save') {
    if(stepDay(ctx.timezone)!==ctx.day) {ctx.notice='日付が変わりました。当日を再取得してください。';renderStep(ctx);return;}
    const row=ctx.rows[index];if(!row)return;
    const payload={timezone:ctx.timezone,state:document.getElementById(`today-state-${index}`).value,expected_revision:row.saved?.revision||0};
    if(!row.task.archived_at&&['TODO','IN_PROGRESS','BLOCKED'].includes(row.task.status))payload.expected_task_updated_at=row.task.updated_at;
    await stepMutate(ctx,`${stepBase(ctx)}/today/${ctx.day}/tasks/${encodeURIComponent(row.task.id)}`,payload,'today');return;
  }
  if(action==='step-review-confirm') {
    const proposal=ctx.data.proposed_actions[index];if(!proposal)return;
    const decision=document.getElementById(`owner-decision-${index}`).value;
    const modified=document.getElementById(`owner-modified-${index}`).value;
    setReviewDraft(ctx,index,decision,modified);
    if(decision==='MODIFIED'&&(!modified.trim()||[...modified].length>1000)) {
      const input=document.getElementById(`owner-modified-${index}`);input.setAttribute('aria-invalid','true');input.focus();return;
    }
    const payload={action_id:proposal.action_id,decision,expected_handoff_revision:ctx.data.handoff_revision};
    if(decision==='MODIFIED')payload.modified_value=modified;
    stepUI.confirmation={ctx,payload,index,trigger:element};
    document.getElementById('step-confirm-values').innerHTML=restoreFacts([['プロジェクトID',ctx.project],['作業記録ID',ctx.session],['提案ID',proposal.action_id],['元提案',structuredValue(proposal.proposal??proposal)],['現在判断',uiStates[proposal.owner_decision]||proposal.owner_decision],['記録後判断',uiStates[decision]||decision],['修正文',decision==='MODIFIED'?modified:'—']]);
    stepDialog.showModal();document.getElementById('step-confirm-cancel').focus();
  }
}
document.getElementById('step-confirm-cancel').addEventListener('click',()=>{
  const confirmation=stepUI.confirmation;closeStepConfirmation();if(confirmation&&stepCurrent(confirmation.ctx))confirmation.trigger.focus();
});
stepDialog.addEventListener('cancel',()=>{stepUI.confirmation=null;});
document.getElementById('step-confirm-form').addEventListener('submit',async event=>{
  event.preventDefault(); const confirmation=stepUI.confirmation;
  if(!confirmation||!stepCurrent(confirmation.ctx)||stepFrozen(confirmation.ctx)) {closeStepConfirmation();return;}
  closeStepConfirmation();
  await stepMutate(confirmation.ctx,`${stepBase(confirmation.ctx)}/work-sessions/${encodeURIComponent(confirmation.ctx.session)}/owner-decisions`,confirmation.payload,'review');
});
main.addEventListener('change',event=>{
  const ctx=stepUI.context;if(!ctx||!stepCurrent(ctx)||stepFrozen(ctx))return;
  const target=event.target;
  if(target.dataset.stepState!==undefined) {
    const row=ctx.rows[Number(target.dataset.stepState)];if(row)stepUI.drafts.set(`${ctx.key}:${row.task.id}`,{state:target.value});
  }
  if(target.dataset.stepDecision!==undefined) {
    const index=Number(target.dataset.stepDecision), input=document.getElementById(`owner-modified-${index}`);
    setReviewDraft(ctx,index,target.value,input.value);
    main.querySelector(`[data-modified-box="${index}"]`).hidden=target.value!=='MODIFIED';
  }
});
main.addEventListener('input',event=>{
  const ctx=stepUI.context,index=event.target.dataset.stepModified;
  if(!ctx||!stepCurrent(ctx)||stepFrozen(ctx)||index===undefined)return;
  const modified=event.target.value,decision=document.getElementById(`owner-decision-${index}`).value;
  setReviewDraft(ctx,index,decision,modified);
  event.target.setAttribute('aria-invalid',String(!modified.trim()||[...modified].length>1000));
  document.getElementById(`owner-count-${index}`).textContent=`${[...modified].length}/1000文字。空白のみは保存できません。`;
});
window.addEventListener('beforeunload',event=>{if(stepDirty()){event.preventDefault();event.returnValue='';}});
document.addEventListener('visibilitychange',()=>{
  const ctx=stepUI.context;
  if(!document.hidden&&ctx?.kind==='today'&&stepCurrent(ctx)&&ctx.data&&stepDay(ctx.timezone)!==ctx.day)renderStep(ctx);
});

start();
