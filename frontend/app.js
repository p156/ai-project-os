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
  REVIEW_EXPIRED: "Reviewの有効期限が切れたか、すでに使用されています。もう一度Validationしてください。",
  INVALID_BACKUP: "このBackupはRestoreできません。Validation結果を確認してください。",
  NOT_FOUND: "Backupが見つかりません。一覧から選び直してください。",
  BACKUP_CHANGED: "BackupがReview後に変更されました。もう一度Validationしてください。",
  RESTORE_BUSY: "別のBackup／Restoreが実行中です。完了後にもう一度Validationしてください。",
  INSUFFICIENT_SPACE: "安全なRestoreに必要な空き容量が不足しています。",
  EMERGENCY_BACKUP_FAILED: "Emergency Backupに失敗したため、Restoreを中止しました。",
  MIGRATION_FAILED: "作業用DBのMigrationに失敗したため、Restoreを中止しました。",
  FINAL_VERIFICATION_FAILED: "作業用データの最終検証に失敗したため、Restoreを中止しました。",
  SWITCH_FAILED: "データの切替に失敗しました。再起動／Recoveryの表示を確認してください。",
  RECOVERY_REQUIRED: "Recoveryが必要です。復旧が完了するまでアプリを使用しないでください。",
  RESTART_REQUIRED: "利用を続ける前にアプリを終了して再起動してください。",
  RESTORE_FAILED: "Restoreに失敗しました。新しいValidationからやり直してください。"
};
const restoreLocked = () => state.restoreBusy || state.restoreBlock !== null;
function discardReview() {
  clearTimeout(reviewTimer);
  state.restoreReview = null;
}
function restoreFacts(rows) {
  return `<dl class="facts">${rows.map(([label,value])=>`<dt>${esc(label)}</dt><dd>${esc(value ?? "—")}</dd>`).join("")}</dl>`;
}
function restoreNotice(error) {
  // Restore never renders a raw backend message, SQL, path, or unknown code.
  const code = Object.hasOwn(restoreMessages,error.code) ? error.code : "RESTORE_FAILED";
  return `<div class="restore-warning" role="alert"><strong>${esc(code)}</strong><p>${esc(restoreMessages[code])}</p>${error.requestId?`<p class="request-id">Request ID: ${esc(error.requestId)}</p>`:""}</div>`;
}
function lockRestoreShell(locked) {
  document.getElementById("sidebar").inert = locked;
  document.querySelector(".topbar").inert = locked;
  if (locked && dialog.open) dialog.close();
}
function restoreBlocking() {
  if (typeof stepUI !== "undefined") closeStepConfirmation();
  if (!restoreLocked()) return;
  lockRestoreShell(true);
  const result = state.restoreBlock || {};
  const recovery = result.manual_recovery_required === true;
  const uncertain = result.uncertain === true;
  const title = state.restoreBusy ? "Restoring…" : recovery ? "Recovery required" : uncertain ? "Restore結果を確認できません" : "Application restart required";
  const description = state.restoreBusy ? "処理が完了するまで、アプリを終了せずお待ちください。" : recovery ? "Restoreは正常完了していません。復旧が完了するまで通常利用を続けないでください。" : uncertain ? "通信が途切れ、Restoreの結果が不明です。再実行せず、アプリを終了して再起動し、起動時のRecovery案内に従ってください。" : "アプリを終了して再起動してください。再起動時に開く新しい画面から利用を再開してください。この画面の再読み込みだけでは再起動できません。";
  const ids = Array.isArray(result.emergency_backup_ids) ? result.emergency_backup_ids : [];
  main.innerHTML = `<section class="panel restore-block" tabindex="-1" aria-labelledby="restore-block-title"><h1 id="restore-block-title">${esc(title)}</h1>${result.status==="COMPLETED"?"<h2>Restore completed successfully.</h2>":""}<p>${esc(description)}</p>${result.code?restoreNotice(result):""}${ids.length?`<h2>Emergency Backup ID</h2><ul class="restore-ids">${ids.map(id=>`<li>${esc(id)}</li>`).join("")}</ul>`:""}${result.request_id?`<p class="request-id">Request ID: ${esc(result.request_id)}</p>`:""}<p>Emergency Backupは保持されます。通常のBackup一覧には含まれません。</p></section>`;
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
  main.innerHTML = heading("Backup", "Restoreを中止しました。再実行には新しいValidationが必要です。") + '<section class="panel" id="backup-detail"></section>';
  const host = document.getElementById("backup-detail");
  if (host) {
    host.innerHTML = `<div class="detail" tabindex="-1"><h2>Restore stopped</h2>${restoreNotice(error)}${button("もう一度Validation", "restore-validate", "primary")}${button("Backup一覧", "retry")}</div>`;
    host.firstElementChild.focus();
  }
}
const dialog = document.getElementById("editor");
const form = document.getElementById("editor-form");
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
const date = value => value ? new Date(value).toLocaleString("ja-JP") : "—";
const badge = value => value ? `<span class="badge ${esc(String(value).toLowerCase())}">${esc(value)}</span>` : "";
const empty = (title, text) => `<div class="empty"><strong>${esc(title)}</strong><span>${esc(text)}</span></div>`;
const button = (label, action, cls = "secondary") => `<button type="button" class="button ${cls}" data-action="${action}">${label}</button>`;
const project = () => state.projects.find(item => item.id === state.projectId);
const toast = (message, error = false) => {
  const node = document.getElementById("toast");
  node.textContent = message;
  node.className = "show" + (error ? " error" : "");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => node.className = "", 5000);
};

async function request(path, options = {}) {
  const headers = {...(options.headers || {})};
  const token = session();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body && !(options.body instanceof FormData)) headers["Content-Type"] = "application/json";
  let response;
  try { response = await fetch(API + path, {...options, headers}); }
  catch { throw new Error("Backendに接続できません。アプリが起動しているか確認してください。"); }
  if (!response.ok) {
    let error = {};
    try { error = (await response.json()).error || {}; } catch {}
    const message = response.status === 401 || response.status === 403
      ? "セッションが無効です。アプリを再起動して再試行してください。"
      : error.message || `操作に失敗しました (HTTP ${response.status})`;
    const failure = new Error(message + (error.request_id ? `\nRequest ID: ${error.request_id}` : ""));
    Object.assign(failure, {code:error.code, requestId:error.request_id, apiResponse: true, httpStatus:response.status,
      restart_required:error.restart_required === true, manual_recovery_required:error.manual_recovery_required === true,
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
  main.innerHTML = `<div class="error-panel"><strong>${esc(message)}</strong>${requestId ? `<code>Request ID: ${esc(requestId)}</code>` : ""}<p>再読み込みしても続く場合は、このRequest IDを確認してください。</p>${button("再試行", "retry")}</div>`;
}
async function loadProjects() {
  const result = await request("/projects?limit=200");
  state.projects = result.items;
  if (!state.projects.some(item => item.id === state.projectId)) state.projectId = state.projects[0]?.id || "";
  const select = document.getElementById("project-select");
  select.innerHTML = state.projects.length
    ? state.projects.map(item => `<option value="${esc(item.id)}">${esc(item.name)}</option>`).join("")
    : '<option value="">Projectなし</option>';
  select.value = state.projectId;
  localStorage.setItem("ai-project-os.project", state.projectId);
  document.getElementById("breadcrumb-project").textContent = project()?.name || "Project未選択";
}
async function refreshApprovalBadge() {
  const approvals = await request("/approvals");
  document.getElementById("approval-count").textContent = approvals.filter(item => item.status === "PENDING").length;
  return approvals;
}
function viewName(view) {
  return ({dashboard:"概要",today:"Today",ownerReview:"Owner Review",resume:"Resume",projects:"Project",goals:"Goal",tasks:"Task",decisions:"Decision",contexts:"Context",notes:"Inbox・Note",artifacts:"Artifact",activity:"Activity",preview:"Context Preview",search:"検索",approvals:"Approvals",backups:"Backup",settings:"設定・状態"})[view] || "概要";
}
function navigate(view) { if (!restoreLocked() && !state.validationBusy) location.hash = "#/" + view; }
async function route() { return renderRoute(); }
async function renderRoute() {
  if (restoreLocked()) { restoreBlocking(); return; }
  const current = beginViewRead();
  closeStepConfirmation();
  stepUI.context = null;
  discardReview();
  state.view = location.hash.replace(/^#\//, "").split("?")[0] || "dashboard";
  state.selected = "";
  document.querySelectorAll("[data-view]").forEach(link => link.classList.toggle("active", link.dataset.view === state.view));
  document.getElementById("breadcrumb-view").textContent = viewName(state.view);
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("menu-toggle").setAttribute("aria-expanded", "false");
  main.innerHTML = '<div class="loading">読み込み中…</div>';
  try {
    if (state.view === "dashboard") await dashboard(current);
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
  if (current()) main.focus({preventScroll:true});
}
function needProject() {
  if (state.projectId) return false;
  main.innerHTML = heading(viewName(state.view), "Projectを選ぶと内容を表示できます。", button("Projectを作成", "new-project", "primary")) +
    empty("Projectがありません", "最初のProjectを作成してください。");
  return true;
}

let readGeneration = 0;
const validSessionId = value => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
function resumeLink(id) {
  return validSessionId(id) ? `<a href="#/resume?session_id=${encodeURIComponent(id)}">このSessionのResume</a>` : '';
}
function structuredValue(value) {
  return value == null ? '—' : typeof value === 'object' ? JSON.stringify(value,null,2) : String(value);
}
function readValue(value) {
  if (value === null || typeof value !== 'object') return `<p class="continuity-value">${esc(structuredValue(value))}</p>`;
  const labels = {id:'ID',name:'名前',title:'タイトル',status:'状態',purpose:'目的',priority:'優先度',due_at:'期限',created_at:'作成時刻',updated_at:'更新時刻',started_at:'開始時刻',completed_at:'終了時刻',last_seen_at:'最終確認時刻',result_summary:'結果の要約',input_query:'依頼内容',actor_type:'実行者',project_id:'Project ID',text:'内容',entity_type:'参照種別',entity_id:'参照ID',operation:'操作',activity_id:'Activity ID',source_session_id:'質問のSession ID',source_field:'質問の記録元',context_id:'Context ID',selection_reason:'選択理由',selected_at:'選択時刻',freshness:'参照の更新時刻',reference_status:'参照状態',position:'中断位置',state:'中断状態',captured_at:'記録時刻',owner_decision:'Ownerの判断',reason:'理由',action_id:'提案ID',kind:'種別',parent_goal_id:'親Goal ID',goal_id:'Goal ID',task_id:'Task ID',decision_id:'Decision ID',supersedes_decision_id:'置換元Decision ID',sort_order:'表示順',actor_name:'実行者名',target_type:'対象種別',target_id:'対象ID',request_id:'Request ID',operation_id:'操作ID',ended_at:'終了時刻'};
  return `<dl class="facts continuity-value">${Object.entries(value).sort(([a],[b])=>{const priority=['title','name','purpose','text','result_summary','status'];const rank=key=>priority.includes(key)?priority.indexOf(key):priority.length;return rank(a)-rank(b);}).map(([key,item])=>`<dt>${esc(labels[key] || key)}</dt><dd${['title','name','purpose','text','result_summary'].includes(key)?' class="continuity-primary"':''}>${item!==null&&typeof item==='object'?`<pre class="continuity-value">${esc(structuredValue(item))}</pre>`:esc(structuredValue(item))}</dd>`).join('')}</dl>`;
}
function readSnapshot(data) {
  return `<section class="panel panel-pad"><h2>Snapshot</h2>${restoreFacts([["取得時刻",date(data.generated_at)],["表示対象の更新時刻",date(data.source_updated_at)],["Freshness",structuredValue(data.freshness)]])}<p>表示対象由来の時刻です。Project全体の最終更新時刻ではありません。</p></section>`;
}
function readCollection(title, data, view, description = '') {
  const rows = data?.items || [];
  return `<section class="panel panel-pad"><div class="panel-head"><h2>${esc(title)}</h2>${view?`<a href="#/${view}">一覧へ</a>`:''}</div>${description?`<p>${esc(description)}</p>`:''}<p>表示 ${rows.length}件 / 上限 ${esc(data?.limit ?? '—')}件</p>${data?.truncated?'<p class="approval-warning">表示上限に達しています。ほかにも項目があります。</p>':''}${data?.source_session_limit!=null?`<p>質問の探索対象: 最大 ${esc(data.source_session_limit)} Session${data.source_scope_truncated?'。探索範囲外にもSessionがあります。':''}</p>`:''}${rows.length?`<ul class="continuity-list">${rows.map(item=>`<li>${readValue(item)}${item?.source_session_id?resumeLink(item.source_session_id):''}</li>`).join('')}</ul>`:empty('項目がありません','この表示対象に項目はありません。')}</section>`;
}
async function continuityRead(kind, viewCurrent = beginViewRead()) {
  if (needProject()) return;
  const generation = ++readGeneration;
  const projectId = state.projectId;
  const hash = location.hash;
  const current = () => generation === readGeneration && projectId === state.projectId && hash === location.hash && viewCurrent() && !restoreLocked();
  const sessionId = new URLSearchParams(hash.split('?')[1] || '').get('session_id');
  main.innerHTML = '<div class="continuity-surface">' + heading(kind === 'overview'?'概要':'Resume','読み取り専用') + '<div class="loading" role="status">読み込み中…</div></div>';
  try {
    if (kind === 'resume' && sessionId !== null && !validSessionId(sessionId)) throw new Error('Session IDが不正です。UUIDを確認してください。');
    const data = await request(`/projects/${encodeURIComponent(projectId)}/${kind}${kind==='resume'&&sessionId!==null?'?session_id='+encodeURIComponent(sessionId):''}`);
    if (!current()) return;
    if (kind === 'overview') {
      const groups = [['active_goals','現在のGoal','goals'],['open_tasks','未完了Task','tasks'],['blocked_tasks','Blocked Task','tasks'],['due_tasks','期限に達したTask','tasks'],['stale_tasks','長期間未更新Task','tasks'],['pending_approvals','Pending Approval','approvals'],['decision_drafts','Decision Draft','decisions'],['recent_decisions','最近のDecision','decisions'],['recent_activities','最近のActivity','activity'],['recent_artifacts','最近のArtifact','artifacts'],['open_questions','複数Sessionの未解決事項',null]];
      main.innerHTML = heading(data.project.name,'Backendの分類・順序を保ったProjectのSnapshot',button('再取得','read-refresh')+'<a class="button secondary" href="#/today">Todayへ</a><a class="button secondary" href="#/tasks">Task管理へ</a>') + readValue(data.project) + `<div class="dashboard-grid">${groups.map(([key,title,view])=>readCollection(title,data[key],view)).join('')}<section class="panel panel-pad"><h2>直近AI Work Session</h2>${data.last_ai_work_session?readValue(data.last_ai_work_session)+resumeLink(data.last_ai_work_session.id)+ownerReviewLink(data.last_ai_work_session.id):empty('Sessionがありません','AI Work Sessionはまだありません。')}<p><a href="#/resume">最新Resumeへ</a></p></section></div>`+readSnapshot(data);
    } else {
      const judgement=data.owner_judgement_needed;
      const previous=data.previous_work_session;
      main.innerHTML = heading('Resume','AIの申告と記録を読み取り専用で確認します。',button(sessionId?'このSessionを再取得':'最新を再取得','read-refresh')+(sessionId?'<a class="button secondary" href="#/resume">最新へ戻る</a>':'')) + `<section class="panel panel-pad"><h2>AI Work Session</h2>${previous?readValue(previous)+ownerReviewLink(previous.id)+(data.has_resume_information?'':'<p>Sessionはありますが、継続情報はありません。</p>'):empty('Sessionがありません','Projectの判断待ちはDashboardで確認してください。')}<a href="#/dashboard">Dashboardへ</a></section><div class="dashboard-grid">` +
        [['completed','Completed'],['blocked','Blocked'],['decision_needed','Decision needed']].map(([key,title])=>readCollection(title,data[key],null,'AIのHandoff申告です。Task完了や確定Decisionの証明ではありません。')).join('')+
        readCollection('AIが申告した変更',data.changed.handoff,null)+readCollection('Activityに関連付く変更記録',data.changed.entity_changes,'activity')+
        readCollection('Ownerへの確認事項',judgement.handoff,null)+readCollection('未判断のAI提案',judgement.proposed_actions,null,'PENDING提案のみ。全判断履歴ではありません。')+
        readCollection('Project全体の現在のPending Approval',judgement.pending_approvals,'approvals','選択Sessionへの帰属や因果を示しません。承認は既存Approval Reviewで確認してください。')+
        readCollection('Project全体の現在のDecision Draft',judgement.decision_drafts,'decisions','選択Sessionへの帰属や因果を示しません。')+
        readCollection('選択Sessionの未解決事項',data.open_questions,null)+readCollection('選択したContext',data.context_selections,'contexts','Context本文は取得していません。参照の利用可能性を保証する表示ではありません。')+
        `<section class="panel panel-pad"><h2>Next Action</h2><p>AI推奨の参照情報です。Ownerの確定判断・実行指示ではありません。</p>${data.next_action==null?'<p>推奨行動はありません。</p>':readValue(data.next_action)}</section><section class="panel panel-pad"><h2>Resume Point</h2><p>中断地点。reference_statusはこのResume Pointの参照状態です。</p>${data.resume_point==null?'<p>再開地点はありません。</p>':readValue(data.resume_point)}</section></div>`+readSnapshot(data);
    }
    main.innerHTML = `<div class="continuity-surface">${main.innerHTML}</div>`;
    main.focus({preventScroll:true});
  } catch (error) {
    if (!current()) return;
    if (error.manual_recovery_required || error.restart_required) { errorPanel(error); return; }
    const message = /Session IDが不正/.test(error.message) ? error.message : '取得に失敗しました。認証、ProjectとSessionの組合せ、または保存情報を確認してください。';
    main.innerHTML = heading(kind==='overview'?'概要':'Resume','取得失敗')+`<div class="error-panel" role="alert"><p>${esc(message)}</p>${error.httpStatus?`<p>HTTP ${esc(error.httpStatus)}</p>`:''}${error.requestId?`<p>Request ID: ${esc(error.requestId)}</p>`:''}${button('再試行','read-refresh')}<a href="#/resume">最新Resumeへ</a></div>`;
  }
}
async function dashboard(current) { return continuityRead('overview', current); }
async function resumePage(current) { return continuityRead('resume', current); }
const configurations = {
  projects:{title:"Project",description:"作業の単位を管理します。",endpoint:()=>"/projects?limit=200",unwrap:data=>data.items,name:item=>item.name,body:item=>item.description},
  goals:{title:"Goal",description:"達成目標と階層を確認します。",endpoint:()=>`/projects/${state.projectId}/goals`,name:item=>item.title,body:item=>item.description},
  tasks:{title:"Task",description:"進行状況を更新します。",endpoint:()=>`/projects/${state.projectId}/tasks?limit=200`,unwrap:data=>data.items,name:item=>item.title,body:item=>item.description},
  decisions:{title:"Decision",description:"Draftと確定済みの判断を区別して管理します。",endpoint:()=>`/projects/${state.projectId}/decisions`,name:item=>item.title,body:item=>item.decision},
  contexts:{title:"Context",description:"Projectに残す前提・調査・参照情報です。",endpoint:()=>`/projects/${state.projectId}/contexts`,name:item=>item.title,body:item=>item.content},
  notes:{title:"Inbox・Note",description:"未整理の情報を集め、整理します。",endpoint:()=>`/projects/${state.projectId}/notes`,name:item=>item.title || "無題のNote",body:item=>item.content},
  artifacts:{title:"Artifact",description:"成果物とVersionを管理します。",endpoint:()=>`/projects/${state.projectId}/artifacts`,name:item=>item.name,body:item=>item.description},
  activity:{title:"Activity",description:"Projectで行われた操作の記録です。",endpoint:()=>`/projects/${state.projectId}/activities`,name:item=>item.operation,body:item=>item.target_type}
};
function filterOptions(view) {
  const options = {
    projects:["ALL","ACTIVE","PAUSED","COMPLETED","ARCHIVED"],goals:["ALL","PLANNED","ACTIVE","BLOCKED","COMPLETED","ARCHIVED"],
    tasks:["ALL","TODO","IN_PROGRESS","BLOCKED","COMPLETED","CANCELLED"],decisions:["ALL","DRAFT","ACTIVE","SUPERSEDED","REJECTED"],
    contexts:["ALL","REQUIREMENT","CONSTRAINT","BACKGROUND","RESEARCH","REFERENCE","SUMMARY","OTHER"],
    notes:["ALL","INBOX","ORGANIZED","ARCHIVED"],artifacts:["ALL"],activity:["ALL","OWNER","AI_AGENT","SYSTEM"]
  };
  if ((options[view] || []).length < 2) return "";
  return `<select id="list-filter" aria-label="状態または種別で絞り込み">${options[view].map(item => `<option value="${item}" ${state.filter===item?"selected":""}>${item==="ALL"?"すべて":item}</option>`).join("")}</select>`;
}
function extraFilters(view, items) {
  if (view === "tasks") {
    const goals = [...new Map(items.filter(item=>item.goal_id).map(item=>[item.goal_id, state.goals?.find(goal=>goal.id===item.goal_id)?.title || item.goal_id])).entries()];
    return `<select id="goal-filter" aria-label="関連Goalで絞り込み"><option value="">すべてのGoal</option><option value="NONE" ${state.goalFilter==="NONE"?"selected":""}>Goalなし</option>${goals.map(([id,title])=>`<option value="${esc(id)}" ${state.goalFilter===id?"selected":""}>${esc(title)}</option>`).join("")}</select><select id="priority-filter" aria-label="優先度で絞り込み"><option value="">すべての優先度</option><option value="HIGH" ${state.priorityFilter==="HIGH"?"selected":""}>高（1–49）</option><option value="NORMAL" ${state.priorityFilter==="NORMAL"?"selected":""}>標準（50–149）</option><option value="LOW" ${state.priorityFilter==="LOW"?"selected":""}>低（150以上）</option></select>`;
  }
  if (view === "activity") {
    const operations=[...new Set(items.map(item=>item.operation))].sort();
    return `<select id="operation-filter" aria-label="操作で絞り込み"><option value="">すべての操作</option>${operations.map(value=>`<option value="${esc(value)}" ${state.operationFilter===value?"selected":""}>${esc(value)}</option>`).join("")}</select>`;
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
  return sections.map(([title,description,rows])=>`<section class="decision-section decision-${title.toLowerCase()}"><div class="decision-section-head"><div><h3>${title}</h3><p>${description}</p></div><strong>${rows.length}件</strong></div>${rows.length?rows.map(item=>`<button type="button" class="record ${item.id===state.selected?"selected":""}" data-action="select" data-id="${esc(item.id)}"><span class="record-title">${esc(config.name(item))} ${badge(item.status)}</span><span class="record-sub">${date(item.updated_at||item.created_at)}</span>${config.body(item)?`<span class="record-body">${esc(config.body(item))}</span>`:""}</button>`).join(""):empty(`${title}はありません`,description)}</section>`).join("");
}
async function collection(current = beginViewRead()) {
  const view = state.view;
  const config = configurations[view];
  if (!config) { navigate("dashboard"); return; }
  if (view !== "projects" && needProject()) return;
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
    (state.view==="goals" ? '<section class="panel" style="margin-bottom:18px"><div class="panel-head"><h2>Goal Tree</h2></div><div class="panel-pad" id="goal-tree"></div></section>' : "") +
    `<div class="toolbar"><input id="list-search" type="search" placeholder="この一覧を絞り込む" aria-label="一覧を絞り込む" value="${esc(term)}">${filterOptions(state.view)}${extraFilters(state.view,state.items)}</div>
    <div class="grid"><section class="panel"><div class="panel-head"><h2>一覧</h2><span>${items.length}件</span></div>
    ${state.view==="decisions"?decisionList(items):(items.length ? items.map(item => `<button type="button" class="record ${item.id===state.selected?"selected":""}" data-action="select" data-id="${esc(item.id)}"><span class="record-title">${esc(config.name(item))} ${badge(item.status || (state.view==="contexts" ? item.type : ""))}</span><span class="record-sub">${date(item.updated_at || item.created_at)}</span>${config.body(item) ? `<span class="record-body">${esc(config.body(item))}</span>` : ""}</button>`).join("") : empty("まだありません","新規作成から追加できます。"))}</section>
    <aside class="panel" id="detail">${empty("項目を選択","一覧から選ぶと詳細を表示します。")}</aside></div>`;
  const targetId = new URLSearchParams(location.hash.split('?')[1] || '').get('task_id');
  if (view === 'tasks' && targetId !== null) {
    if (!validSessionId(targetId)) throw new Error('Task IDが不正です。');
    const target = await viewRequest(current, `/tasks/${encodeURIComponent(targetId)}`);
    if (target.project_id !== state.projectId) throw new Error('同じProjectのTaskを選んでください。');
    if (!state.items.some(row => row.id === target.id)) state.items.push(target);
    state.selected = target.id;
  }
  if (state.selected && state.items.some(item => item.id === state.selected)) await detail(current);
  if (state.view==="goals") {
    const tree=await viewRequest(current, `/projects/${state.projectId}/goals/tree`);
    const node=item=>`<li><strong>${esc(item.title)}</strong> ${badge(item.status)}${item.children?.length?`<ul class="tree">${item.children.map(node).join("")}</ul>`:""}</li>`;
    document.getElementById("goal-tree").innerHTML=tree.length?`<ul class="tree">${tree.map(node).join("")}</ul>`:empty("Goalがありません","最初のGoalを作成してください。");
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
  add("状態",item.status); add("種別",item.type || item.artifact_type); add("更新",date(item.updated_at || item.created_at)); add("作成者",item.created_by); add("関連Goal",item.goal_id); add("関連Task",item.task_id); add("親Goal",item.parent_goal_id);
  let actions = "";
  if (state.view==="projects") actions = button("編集","edit")+button("Archive","archive","danger");
  if (state.view==="goals") actions = button("編集","edit")+button("移動","move")+button("Archive","archive","danger");
  if (state.view==="tasks") actions = button("編集","edit")+(item.status!=="COMPLETED"?button("完了にする","complete","primary"):"");
  if (state.view==="decisions" && item.status==="DRAFT") actions = button("Draftを編集","edit")+button("ACTIVEにする","activate","primary");
  if (state.view==="decisions" && item.status==="ACTIVE") actions = button("置換案を作成","supersede","primary");
  if (state.view==="contexts") actions = button("編集","edit");
  if (state.view==="notes") actions = button("編集","edit")+(item.status!=="ARCHIVED"?button("Archive","archive","danger"):"");
  if (state.view==="artifacts") actions = button("新Version","new-version","primary")+button("現行版をDownload","download");
  if (state.view === "tasks" && !item.archived_at && ["TODO","IN_PROGRESS","BLOCKED"].includes(item.status)) actions += `<a class="button secondary" href="#/today?task_id=${encodeURIComponent(item.id)}">Todayで選ぶ</a>`;
  const body = item.decision || item.content || item.description || item.reason || "";
  host.innerHTML = `<div class="detail"><h2>${esc(title)}</h2>${badge(item.status)}
    ${body ? `<p class="body-text">${esc(body)}</p>` : ""}
    ${item.reason ? `<p><span class="meta-label">理由</span><br>${esc(item.reason)}</p>` : ""}
    <div class="detail-actions">${actions}</div><dl class="facts">${fields.join("")}</dl>
    ${state.view==="artifacts" ? '<div id="versions" class="section-stack"></div>' : ""}
    ${state.view==="activity" ? `<h3>変更内容</h3><pre class="preview-text">${esc(item.after_json || item.before_json || "詳細はありません")}</pre>` : ""}
    ${state.view==="goals" ? '<div id="goal-relations" class="section-stack related-records"></div>' : ""}
    </div>`;
  if (state.view==="artifacts") {
    try {
      const versions = await viewRequest(current, `/artifacts/${item.id}/versions`);
      state.versions=versions;
      document.getElementById("versions").innerHTML = `<h3>Version履歴</h3>${versions.map(v => `<div class="version-row"><strong>v${v.version}</strong>　${esc(v.file_name)}<br><small>${date(v.created_at)} / ${v.size_bytes} bytes</small><br><button type="button" class="text-button" data-action="download-version" data-version="${v.version}">Download</button></div>`).join("")}`;
    } catch(error) { if (current()) document.getElementById("versions").textContent = error.message; }
  }
  if (state.view==="goals") {
    const [tasksResult,decisions]=await Promise.all([viewRequest(current, `/projects/${state.projectId}/tasks?limit=200`),viewRequest(current, `/projects/${state.projectId}/decisions`)]);
    const related=(title,rows,view)=>`<section><h3>${title}</h3>${rows.length?`<ul class="mini-list">${rows.map(row=>`<li><a href="#/${view}">${esc(row.title)}</a><small>${esc(row.status)}</small></li>`).join("")}</ul>`:empty("関連項目はありません",`${title}はまだ関連付けられていません。`)}</section>`;
    document.getElementById("goal-relations").innerHTML=related("Related Tasks",tasksResult.items.filter(row=>row.goal_id===item.id),"tasks")+related("Related Decisions",decisions.filter(row=>row.goal_id===item.id),"decisions");
  }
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
const statusOptions = list => list.map(value => ({value,label:value}));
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
      await handler(data);
      dialog.close();
      toast(submitLabel+"しました。");
      if (state.view==="dashboard") await dashboard();
      else if (state.view==="search" || state.view==="preview") await route();
      else await collection();
    } catch(error) {toast(error.message,true);}
    finally {submit.disabled=false;}
  };
  dialog.showModal();
  dialog.querySelector("input,select,textarea")?.focus();
}
const pick = (data,names) => Object.fromEntries(names.map(name => [name,data.get(name) || null]));
const clean = object => Object.fromEntries(Object.entries(object).filter(([,value]) => value!==null && value!==""));
async function editor(kind,existing=null) {
  await prepareRelations();
  const editing=Boolean(existing);
  const endpoint=kind==="projects"?"/projects":kind==="goals"?`/projects/${state.projectId}/goals`:kind==="tasks"?`/projects/${state.projectId}/tasks`:kind==="decisions"?`/projects/${state.projectId}/decisions`:kind==="contexts"?`/projects/${state.projectId}/contexts`:kind==="notes"?`/projects/${state.projectId}/notes`:`/projects/${state.projectId}/artifacts`;
  let fields="",submitLabel=editing?"変更を保存":"作成";
  if(kind==="projects") fields=field("name","Project名","text",existing?.name,true)+field("description","説明","textarea",existing?.description)+(editing?field("status","状態","select",existing.status,false,statusOptions(["ACTIVE","PAUSED","COMPLETED","ARCHIVED"])):"");
  if(kind==="goals") fields=field("title","Goal名","text",existing?.title,true)+field("description","説明","textarea",existing?.description)+(!editing?field("parent_goal_id","親Goal","select","",false,goalOptions()):field("status","状態","select",existing.status,false,statusOptions(["PLANNED","ACTIVE","BLOCKED","COMPLETED","ARCHIVED"])))+field("priority","優先度","number",existing?.priority??100);
  if(kind==="tasks") fields=field("title","Task名","text",existing?.title,true)+field("description","説明","textarea",existing?.description)+field("goal_id","関連Goal","select",existing?.goal_id||"",false,goalOptions())+field("priority","優先度","number",existing?.priority??100)+(editing?field("status","状態","select",existing.status,false,statusOptions(["TODO","IN_PROGRESS","BLOCKED","COMPLETED","CANCELLED"])):"");
  if(kind==="decisions") fields=field("title","Decision名","text",existing?.title,true)+field("decision","決定内容","textarea",existing?.decision,true)+field("reason","理由","textarea",existing?.reason)+field("goal_id","関連Goal","select",existing?.goal_id||"",false,goalOptions());
  if(kind==="contexts") fields=field("title","タイトル","text",existing?.title,true)+field("type","Context Type","select",existing?.type||"REFERENCE",false,statusOptions(["REQUIREMENT","CONSTRAINT","BACKGROUND","RESEARCH","CHARACTER","WORLD_SETTING","TECHNICAL","REFERENCE","SUMMARY","OTHER"]))+field("content","本文","textarea",existing?.content,true)+field("source","情報源","text",existing?.source)+field("goal_id","関連Goal","select",existing?.goal_id||"",false,goalOptions())+field("task_id","関連Task","select",existing?.task_id||"",false,[{value:"",label:"関連なし"},...state.tasks.map(item=>({value:item.id,label:item.title}))]);
  if(kind==="notes") fields=field("title","タイトル（任意）","text",existing?.title)+field("content","本文","textarea",existing?.content,true)+(editing?field("status","状態","select",existing.status,false,statusOptions(["INBOX","ORGANIZED","ARCHIVED"])):"");
  if(kind==="artifacts") {fields=field("file","ファイル","file","",true)+field("description","説明","textarea");submitLabel="Upload";}
  const title=existing ? `${viewName(kind)}を編集` : kind==="artifacts"?"ファイルを追加":`${viewName(kind)}を作成`;
  openDialog(title,project()?.name||"Workspace",fields,submitLabel,async data=>{
    if(kind==="artifacts"){
      const upload=new FormData();
      upload.append("file",data.get("file"));
      if(data.get("description"))upload.append("description",data.get("description"));
      await request(endpoint,{method:"POST",body:upload});
      return;
    }
    let payload=pick(data,kind==="projects"?["name","description","status"]:kind==="goals"?["title","description","parent_goal_id","status","priority"]:kind==="tasks"?["title","description","goal_id","status","priority"]:kind==="decisions"?["title","decision","reason","goal_id"]:kind==="contexts"?["title","type","content","source","goal_id","task_id"]:["title","content","status"]);
    if(["goals","tasks"].includes(kind))payload.priority=Number(data.get("priority"));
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
  openDialog("新しいVersionを追加",artifact.name,field("file","ファイル","file","",true),"追加",async data=>{
    const upload=new FormData();upload.append("file",data.get("file"));
    await request(`/artifacts/${artifact.id}/versions`,{method:"POST",body:upload});
  });
}
async function moveGoal(goal) {
  const options=[{value:"",label:"最上位へ移動"},...state.goals.filter(item=>item.id!==goal.id).map(item=>({value:item.id,label:item.title}))];
  openDialog("Goalを移動",goal.title,field("new_parent_goal_id","移動先の親Goal","select",goal.parent_goal_id||"",false,options),"移動",async data=>{
    await request(`/goals/${goal.id}/move`,{method:"POST",body:JSON.stringify({parent_goal_id:data.get("new_parent_goal_id")||null})});
  });
}
async function download(artifact,version=null) {
  const path=`/artifacts/${artifact.id}`+(version===null?"/download":`/versions/${version}/download`);
  const response=await fetch(API+path);
  if(!response.ok){
    let body={};try{body=await response.json();}catch{}
    const error=body.error||{};
    throw new Error((error.message||"Downloadに失敗しました。")+(error.request_id?`\nRequest ID: ${error.request_id}`:""));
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
  main.innerHTML=heading("検索","Project内の情報を横断して探します。")+
    `<form id="search-page-form" class="toolbar"><input id="search-page-input" type="search" value="${esc(query)}" placeholder="検索語を入力" aria-label="検索語"><button class="button primary">検索</button></form><div id="search-result" class="panel">${empty("検索語を入力","Decision、Context、Taskなどを探せます。")}</div>`;
  if(!query)return;
  const result=await viewRequest(current, `/search?q=${encodeURIComponent(query)}&project_id=${encodeURIComponent(state.projectId)}`);
  document.getElementById("search-result").innerHTML=result.items.length?result.items.map(item=>`<div class="record search-results"><span class="record-title">${esc(item.title)} ${badge(item.status)}</span><span class="record-sub">${esc(item.entity_type)} / ${date(item.updated_at)}</span><span class="record-body">${esc(item.content)}</span></div>`).join(""):empty("結果がありません","別の語で検索してください。");
}
async function previewPage(current = beginViewRead()) {
  if(needProject())return;
  main.innerHTML=heading("Context Preview","AIに渡す情報の選択結果とBudgetを確認します。")+
    `<form id="preview-form" class="panel panel-pad"><div class="field"><label for="preview-query">調べたいこと</label><input id="preview-query" name="query" required placeholder="例：現在のProject方針"></div><div class="split"><div class="field"><label for="preview-items">最大件数</label><input id="preview-items" name="max_context_items" type="number" min="1" max="200" value="10"></div><div class="field"><label for="preview-chars">最大文字数</label><input id="preview-chars" name="max_characters" type="number" min="1" max="200000" value="10000"></div></div><button class="button primary">Previewを作成</button></form><div id="preview-result" style="margin-top:18px"></div>`;
}
async function settings(current = beginViewRead()) {
  let online=false;
  try{const response=await fetch("/health",{cache:"no-store"});online=response.ok;}catch{}
  if (!current()) return;
  main.innerHTML=heading("設定・状態","この端末の接続状態を確認します。")+
    `<section class="panel panel-pad"><h2>接続</h2><p><span class="status-pill ${online?"":"offline"}"></span>Backend: ${online?"Online":"Offline"}</p><p>MCP: 状態はBackendから取得します（stdio）。</p><p>保存場所やBackupの設定は、現在のアプリ設定を使用します。</p></section>`;
}
async function approvalsPage(current = beginViewRead()) {
  const approvals = await viewRequest(current, "/approvals");
  const pending = approvals.filter(item => item.status === "PENDING");
  document.getElementById("approval-count").textContent = pending.length;
  const list = approvals.length ? approvals.map(item => `<button type="button" class="record ${item.id===state.approvalSelected?"selected":""}" data-action="approval-select" data-id="${esc(item.id)}"><span class="record-title">${esc(item.operation)} ${badge(item.status)}</span><span class="record-sub">${esc(item.requested_by)}　${date(item.created_at)}</span>${item.reason ? `<span class="record-body">${esc(item.reason)}</span>` : ""}</button>`).join("") : empty("No pending approvals","承認待ちのProtected Write Requestはありません。");
  main.innerHTML = heading("Approvals","AIから届いたProtected Write Requestを確認し、Ownerとして判断します。") + `<div class="grid"><section class="panel"><div class="panel-head"><h2>Approval一覧</h2><span>${pending.length}件 pending / ${approvals.length}件 total</span></div>${list}</section><aside class="panel" id="approval-detail">${empty("Approvalを選択","一覧から選ぶとReviewを表示します。")}</aside></div>`;
  if (state.approvalSelected && approvals.some(item => item.id === state.approvalSelected)) await approvalDetail(approvals.find(item => item.id === state.approvalSelected), current);
}
async function backupsPage(current = beginViewRead()) {
  const result = await viewRequest(current, "/backups");
  if (restoreLocked()) return;
  const rows = result.length ? result.map(item => `<button type="button" class="record" data-action="backup-select" data-id="${esc(item.backup_id)}"><span class="record-title">${esc(item.backup_id)} ${badge(item.status)}</span><span class="record-sub">${date(item.created_at)}　${esc(item.verification_result)}　${esc(item.backup_size)} bytes</span></button>`).join("") : empty("Backupがありません","Create Backup Nowから作成できます。");
  main.innerHTML = heading("Backup","現在のデータを検証済みPackageとして保存します。",button("Create Backup Now","backup-create","primary")) + `<div class="grid"><section class="panel"><div class="panel-head"><h2>Backup一覧</h2><span>${result.length}件</span></div>${rows}</section><aside class="panel" id="backup-detail">${empty("Backupを選択","一覧から選ぶと詳細を表示します。")}</aside></div>`;
}
async function backupDetail(item) {
  if (restoreLocked() || state.validationBusy) return;
  discardReview();
  state.backupSelected = item;
  const host = document.getElementById("backup-detail");
  if (!host) return;
  host.innerHTML = `<div class="detail"><h2>Backup Detail</h2>${badge(item.status)}${restoreFacts([["Backup ID",item.backup_id],["Created At",date(item.created_at)],["Status",item.status],["Verification",item.verification_result],["Package Size",`${item.backup_size} bytes`],["Format Version",item.format_version],["Application Version",item.application_version],["Schema Version",item.schema_version],["Database Verification",item.database?.verification],["Artifact Count",item.artifact_count],["Artifact Total Size",`${item.artifact_total_size} bytes`]])}<div class="detail-actions">${item.status==="COMPLETED"?button("Validate for Restore","restore-validate","primary"):"<p>未完了のBackupはRestoreできません。</p>"}</div></div>`;
}

async function validateForRestore() {
  if (state.validationBusy || restoreLocked() || !state.backupSelected) return;
  if (state.backupBusy) { toast("Backup完了後にValidationしてください。",true); return; }
  discardReview();
  state.validationBusy = true;
  lockRestoreShell(true);
  const id = state.backupSelected.backup_id;
  const host = document.getElementById("backup-detail");
  host.innerHTML = '<div class="loading" role="status">Validating for Restore…</div>';
  document.querySelectorAll('[data-action="backup-select"], [data-action="backup-create"]').forEach(node=>node.disabled=true);
  const started = performance.now();
  try {
    const review = await request(`/backups/${encodeURIComponent(id)}/validate`,{method:"POST"});
    if (restoreLocked() || state.view!=="backups" || state.backupSelected?.backup_id!==id) return;
    const valid = ["VALID","VALID_REQUIRES_MIGRATION"].includes(review.status) && /^[0-9a-f]{64}$/.test(review.review_token || "") && review.backup_id===id && review.review_expires_in>0;
    const warnings = `<div class="restore-warning"><strong>現在のProject DataとArtifactを置き換えます</strong><p>Restore開始前にEmergency Backupを作成します。処理中は通常操作を行えません。完了後はApplication Restartが必要です。</p></div>`;
    host.innerHTML = `<section class="detail restore-review" tabindex="-1" aria-labelledby="restore-review-title"><h2 id="restore-review-title">Restore Review</h2>${badge(review.status)}${restoreFacts([["Backup ID",review.backup_id],["Created At",date(review.created_at)],["Backup Status",review.backup_status],["Backup Size",`${review.backup_size ?? 0} bytes`],["Format Version",review.format_version],["Application Version",review.application_version],["Schema Version",review.schema_version],["Validation Status",review.status],["Migration Required",review.requires_migration?"Yes":"No"],["Database Valid",review.database_valid],["Artifacts Valid",review.artifacts_valid],["Artifact Count",review.artifact_count],["Artifact Total Size",`${review.artifact_total_size} bytes`],["Restore Space Estimate",`${review.restore_space_required} bytes`]])}<p>容量はWorking Areaの概算です。実行時にはEmergency Backupと安全余裕も含めて空き容量を確認します。</p>${review.requires_migration?'<p class="approval-warning">このBackupはRestore中に現在のDatabase SchemaへMigrationされます。</p>':""}${valid?warnings:`<div class="restore-warning" role="alert"><strong>INVALID — Restoreできません</strong><p>Backupの構造・互換性・整合性の検証に失敗しました。</p><ul>${(review.errors||[]).map(code=>`<li>${esc(/^[A-Z_]{1,80}$/.test(code)?code:"INVALID_PACKAGE")}</li>`).join("")}</ul></div>`}${review.request_id?`<p class="request-id">Request ID: ${esc(review.request_id)}</p>`:""}${valid?'<p id="review-expiry" role="status">Reviewは最大10分間・1回限り有効です。</p><label class="restore-confirm"><input type="checkbox" id="restore-confirm">現在のデータがこのBackupの状態へ置き換えられることを理解しました</label><div class="detail-actions"><button type="button" class="button danger" data-action="restore-execute" disabled>Restore this Backup</button>': '<div class="detail-actions">'}${button("Cancel / Backup Detail","restore-cancel")}</div></section>`;
    if (valid) {
      state.restoreReview = {...review, expires:started+review.review_expires_in*1000};
      reviewTimer = setTimeout(expireReview,Math.max(0,state.restoreReview.expires-performance.now()));
    }
    host.firstElementChild.focus();
  } catch(error) {
    if (!restoreLocked() && state.view==="backups") {
      host.innerHTML = `<div class="detail" tabindex="-1"><h2>Validation failed</h2>${restoreNotice(error)}${button("もう一度Validation","restore-validate")}</div>`;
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
function buttonMarkupForRevalidation() { return button("もう一度Validation","restore-validate","primary"); }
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
  return [["Title", decision.title], ["Decision", decision.decision], ["Reason", decision.reason], ["Status", decision.status], ["Related Goal", decision.goal_id], ["Supersedes", decision.supersedes_decision_id]].filter(([, value]) => value !== null && value !== undefined && value !== "").map(([label, value]) => `<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join("");
}
async function approvalDetail(approval, current = viewReadCurrent()) {
  const host = document.getElementById("approval-detail");
  if (!host || !approval) return;
  document.querySelectorAll(".record[data-action='approval-select']").forEach(node => node.classList.toggle("selected", node.dataset.id === approval.id));
  const decision = await viewRequest(current, `/decisions/${approval.decision_id}`);
  const previous = approval.operation === "SUPERSEDE" && decision.supersedes_decision_id
    ? await viewRequest(current, `/decisions/${decision.supersedes_decision_id}`) : null;
  const fields = [["Operation", approval.operation], ["Target Type", "DECISION"], ["Target ID", approval.decision_id], ["Requested By", approval.requested_by], ["Requested At", date(approval.created_at)], ["Reason", approval.reason], ["Status", approval.status]];
  const fieldRows = fields.filter(([, value]) => value !== null && value !== undefined && value !== "").map(([label, value]) => `<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join("");
  const beforeView = previous ? `<h3>旧Decision Before</h3><div class="approval-snapshot"><strong>${esc(previous.status)}</strong><dl class="facts">${snapshotFields(previous)}</dl></div><h3>旧Decision After</h3><div class="approval-snapshot"><strong>SUPERSEDED</strong><dl class="facts">${snapshotFields({...previous, status: "SUPERSEDED"})}</dl></div><h3>新Decision Before</h3>` : "<h3>Before</h3>";
  const afterStatus = "ACTIVE";
  const actions = approval.status === "PENDING" ? `<div class="detail-actions"><button type="button" class="button primary" data-action="approval-approve" data-id="${esc(approval.id)}" ${state.approvalBusy?"disabled":""}>Approve</button><button type="button" class="button danger" data-action="approval-reject" data-id="${esc(approval.id)}" ${state.approvalBusy?"disabled":""}>Reject</button></div>` : "";
  const note = approval.status === "CONFLICTED" ? `<p class="approval-warning">Request作成後に対象Decisionが変更されたため、実行されませんでした。</p>` : "";
  host.innerHTML = `<div class="detail"><h2>Approval Review</h2>${badge(approval.status)}${note}<dl class="facts">${fieldRows}</dl>${beforeView}<div class="approval-snapshot"><strong>${esc(decision.status)}</strong><dl class="facts">${snapshotFields(decision)}</dl></div><h3>新Decision After</h3><div class="approval-snapshot"><strong>${afterStatus}</strong><dl class="facts">${snapshotFields({...decision, status: afterStatus})}</dl></div>${actions}</div>`;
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
    state.backupBusy=true; element.disabled=true; element.textContent="Creating backup…";
    if (state.restoreReview) await backupDetail(state.backupSelected);
    try{await request("/backups",{method:"POST"});toast("Backupを作成しました。");await backupsPage();}
    catch(error){if (!error.obsoleteView) toast(error.message,true);}
    finally{state.backupBusy=false;}
    return;
  }
  if(action==="approval-approve" || action==="approval-reject"){
    if(state.approvalBusy)return;
    if(!window.confirm(action==="approval-approve"?"このProtected Write RequestをApproveしますか？":"このApprovalをRejectしますか？"))return;
    state.approvalBusy=true;
    try{await request(`/approval-requests/${element.dataset.id}/${action==="approval-approve"?"approve":"reject"}`,{method:"POST"});toast(action==="approval-approve"?"Approvalを実行しました。":"ApprovalをRejectしました。");await refreshApprovalBadge();await approvalsPage();}finally{state.approvalBusy=false;}
    return;
  }
  if(action==="read-refresh"){await renderRoute();return;}
  if(action==="new-project"){await editor("projects");return;}
  if(action==="new-task"){if(!needProject())await editor("tasks");return;}
  if(action==="new"){await editor(state.view);return;}
  if(action==="select"){state.selected=element.dataset.id;await detail();return;}
  const item=state.items.find(row=>row.id===state.selected);
  if(!item)return;
  if(action==="edit"){await editor(state.view,item);return;}
  if(action==="move"){await prepareRelations();await moveGoal(item);return;}
  if(action==="supersede"){state.supersedesId=item.id;await editor("decisions");return;}
  if(action==="new-version"){await versionEditor(item);return;}
  if(action==="download"){await download(item);return;}
  if(action==="download-version"){await download(item,Number(element.dataset.version));return;}
  const confirmText={
    activate:"このDecisionをACTIVEにします。確定後は内容を直接編集できません。続けますか？",
    complete:"このTaskを完了にしますか？",
    archive:"この項目をArchiveしますか？"
  };
  if(confirmText[action] && !window.confirm(confirmText[action]))return;
  const target=action==="activate"?`/decisions/${item.id}/activate`:action==="complete"?`/tasks/${item.id}/complete`:`/${state.view}/${item.id}/archive`;
  if(action==="archive" && state.view==="notes") await request(`/notes/${item.id}`,{method:"PATCH",body:JSON.stringify({status:"ARCHIVED"})});
  else await request(target,{method:"POST"});
  toast(action==="activate"?"ACTIVEにしました。":action==="complete"?"完了にしました。":"Archiveしました。");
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
    host.innerHTML='<div class="loading">Previewを作成中…</div>';
    try{
      const result=await request(`/projects/${state.projectId}/context-preview`,{
        method:"POST",body:JSON.stringify({
          query:data.get("query"),max_context_items:Number(data.get("max_context_items")),
          max_characters:Number(data.get("max_characters"))
        })
      });
      host.innerHTML=`<div class="stats"><div class="stat"><strong>${result.metadata.selected_count}</strong><span>選択した項目</span></div><div class="stat"><strong>${result.metadata.candidate_count}</strong><span>候補</span></div><div class="stat"><strong>${result.metadata.characters}</strong><span>使用文字数</span></div></div><div class="section-stack">${result.items.map(item=>`<section class="panel panel-pad"><h3>${esc(item.title)}</h3><p class="record-sub">${esc(item.entity_type)} / score ${esc(item.selection.score)} / ${esc(item.selection.reasons.join(", "))}</p><pre class="preview-text">${esc(item.content)}</pre></section>`).join("")||empty("項目がありません","検索語を変えてください。")}</div>`;
    }catch(error){host.innerHTML=`<div class="error-panel">${esc(error.message)}</div>`;}
  }
});
document.getElementById("project-select").addEventListener("change",event=>{
  if (restoreLocked() || state.validationBusy) return;
  if (!allowStepLeave()) { event.target.value = state.projectId; return; }
  clearStepDrafts();
  readGeneration++;
  if (location.hash.startsWith('#/ownerReview') || location.hash.startsWith('#/today?') || location.hash.startsWith('#/tasks?')) history.replaceState(null,'','#/'+(state.view === 'ownerReview' ? 'resume' : state.view));
  stepUI.hash = location.hash;
  if (location.hash.startsWith('#/resume?')) history.replaceState(null,'','#/resume');
  state.projectId=event.target.value;
  localStorage.setItem("ai-project-os.project",state.projectId);
  document.getElementById("breadcrumb-project").textContent=project()?.name||"Project未選択";
  state.filter="";state.selected="";
  route();
});
document.getElementById("new-project").addEventListener("click",()=>editor("projects").catch(error=>toast(error.message,true)));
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
  state.filter="";state.goalFilter="";state.priorityFilter="";state.operationFilter="";route();});

async function checkHealth(){
  const node=document.getElementById("connection-status");
  try{const response=await fetch("/health",{cache:"no-store"});if(!response.ok)throw Error();
    node.innerHTML='<span class="status-pill"></span>Backend Online';
  }catch{node.innerHTML='<span class="status-pill offline"></span>Backend Offline';}
}
async function start(){
  await checkHealth();
  try{await loadProjects();await refreshApprovalBadge();await route();}catch(error){errorPanel(error);}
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
  const instant=new Date(value);
  return Number.isNaN(instant.getTime()) ? '時刻を表示できません' : new Intl.DateTimeFormat('ja-JP',{timeZone:timezone,dateStyle:'medium',timeStyle:'long'}).format(instant);
}
function ownerReviewLink(id) {
  return validSessionId(id) ? `<a class="button secondary" href="#/ownerReview?session_id=${encodeURIComponent(id)}">このSessionのOwner Review</a>` : '';
}
function stepDirty() { return Boolean(stepUI.context?.orphanDrafts?.length) || stepUI.drafts.size>0 || Boolean(stepUI.confirmation) || [...stepUI.operations.values()].some(op=>op.pending); }
function allowStepLeave() { return !stepDirty() || window.confirm('未保存の操作があります。保存中の要求はServerで完了する場合があります。画面を離れますか？'); }
function clearStepDrafts() { stepUI.drafts.clear(); closeStepConfirmation(); }
function closeStepConfirmation() {
  stepUI.confirmation=null;
  if (stepDialog?.open) stepDialog.close();
}
const stepKey = ctx => ctx.kind==='today' ? `today:${ctx.project}:${ctx.day}:${ctx.timezone}` : `review:${ctx.project}:${ctx.session}`;
function stepCurrent(ctx) { return stepUI.context===ctx && ctx.current() && !restoreLocked(); }
const stepFrozen = ctx => stepUI.operations.has(ctx.key);
const reviewDraftKey = (ctx,index) => JSON.stringify([ctx.key,ctx.data.proposed_actions[index].action_id]);
function stepErrorText(error) {
  if (!error.apiResponse) return '通信または応答の確認に失敗しました。保存操作の場合は結果不明です。再送前に再取得して現在値を確認してください。';
  const messages={401:'認証が無効です。アプリを再起動してください。',403:'Originが許可されていません。通常の起動経路を確認してください。',421:'Hostが許可されていません。通常の起動経路を確認してください。',404:'対象が見つかりません。別の対象への自動切替は行いません。',422:'入力、対象の組合せ、または保存情報を確認してください。保存情報の自動補正は行いません。',409:'競合、日付、状態、または上限を確認してください。再取得後、現在値と入力を比較して再確認してください。',500:'処理に失敗しました。再取得して現在値を確認してください。'};
  return messages[error.httpStatus] || '要求を処理できませんでした。再取得して現在値を確認してください。';
}
function stepError(error) {
  const id=typeof error.requestId==='string' && /^[\x20-\x7e]{1,100}$/.test(error.requestId) ? error.requestId : '';
  return `<div class="error-panel" role="alert" tabindex="-1"><p>${esc(stepErrorText(error))}</p>${error.httpStatus?`<p>HTTP ${esc(error.httpStatus)}</p>`:''}${id?`<p>Request ID: ${esc(id)}</p>`:''}</div>`;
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
  main.innerHTML=heading('Today','計画を取得しています。')+'<p role="status">読み込み中…</p>';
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
  if(!sessionId) { main.innerHTML=heading('Owner Review','Sessionを選択してください。')+'<a href="#/resume">Resumeで対象Sessionを確認</a>'; return; }
  if(!validSessionId(sessionId)) { stepFailure(ctx,Object.assign(new Error(),{apiResponse:true,httpStatus:422})); return; }
  main.innerHTML=heading('Owner Review','提案を取得しています。')+'<p role="status">読み込み中…</p>';
  try { const data=await stepRead(stepReadPath(ctx)); if(stepCurrent(ctx)) { ctx.data=data; renderStep(ctx); } }
  catch(error) { stepFailure(ctx,error); }
}
function stepButton(label,action,index,disabled=false) {
  return `<button type="button" class="button secondary" data-action="step-${action}"${index==null?'':` data-index="${index}"`}${disabled?' disabled':''}>${esc(label)}</button>`;
}
function taskFacts(task,ctx) {
  return restoreFacts([['Task状態',task.status],['Priority',task.priority],['期限',stepTime(task.due_at,ctx.timezone)],['実完了日時',stepTime(task.completed_at,ctx.timezone)],['Task更新時刻',stepTime(task.updated_at,ctx.timezone)],['参照状態',task.reference_state || (task.archived_at?'ARCHIVED':'FOUND')]])+
    `${task.blocked?'<p class="approval-warning">BLOCKED：選択可能ですが、実行可能性を保証しません。</p>':''}${task.stale?'<p class="approval-warning">長期間未更新（168時間以上）</p>':''}`;
}
function renderToday(ctx) {
  const data=ctx.data;
  if(!data) return '<a href="#/tasks">Task管理へ</a>';
  const frozen=stepFrozen(ctx), oldDay=stepDay(ctx.timezone)!==ctx.day;
  ctx.rows=[];
  const taskRow=(task,saved,reason)=>{
    const index=ctx.rows.push({task,saved})-1, open=!task.archived_at&&['TODO','IN_PROGRESS','BLOCKED'].includes(task.status);
    const key=`${ctx.key}:${task.id}`, draft=stepUI.drafts.get(key), selected=draft?.state || saved?.state || 'SELECTED';
    const states=saved?(open?['SELECTED','DEFERRED','HELD','REMOVED']:['REMOVED']):['SELECTED'];
    const disabled=frozen||oldDay||(!saved&&(!open||data.saved.length>=20));
    const labels={SELECTED:'今日の対象',DEFERRED:'当日の延期扱い',HELD:'保留',REMOVED:'対象から外した記録'};
    return `<li class="panel panel-pad" data-row="${index}"><h3>${esc(task.title)}</h3>${reason?`<p>候補理由: ${esc(({OVERDUE:'期限到達',DUE_TODAY:'当日期限',IN_PROGRESS:'進行中',OPEN:'その他のOpen Task'})[reason]||reason)}</p>`:''}
      ${saved?`<p>Today状態: ${esc(saved.state)} / revision ${esc(saved.revision)}</p><p>計画行更新時刻: ${esc(stepTime(saved.updated_at,ctx.timezone))}</p>`:'<p>未登録</p>'}${taskFacts(task,ctx)}
      <label for="today-state-${index}">当日の取扱</label><select id="today-state-${index}" data-step-state="${index}"${disabled?' disabled':''}>${states.map(value=>`<option value="${value}"${selected===value?' selected':''}>${labels[value]}</option>`).join('')}</select>
      ${stepButton(saved?'取扱を保存':'今日の対象にする','today-save',index,disabled)}<a class="button secondary" href="#/tasks?task_id=${encodeURIComponent(task.id)}">Task管理で開く</a></li>`;
  };
  const savedIds=new Set(data.saved.map(row=>row.task_id));
  // Keep candidates in server order. Already-saved candidates have no duplicate form.
  ctx.rows=[];
  const saved=data.saved.map(row=>taskRow(row.task,row)).join('');
  const remaining=data.candidates.map(row=>savedIds.has(row.task.id)?`<li class="panel panel-pad"><h3>${esc(row.task.title)}</h3><p>登録済み。保存行で操作してください。</p><p>候補理由: ${esc(row.reason)}</p></li>`:taskRow(row.task,null,row.reason)).join('');
  const extra=ctx.extra&&!savedIds.has(ctx.extra.id)&&!data.candidates.some(row=>row.task.id===ctx.extra.id)?`<section><h2>Task管理から選んだ対象</h2><ul class="step-list">${taskRow(ctx.extra,null,'TASK_LIST')}</ul></section>`:'';
  return `<section class="panel panel-pad"><h2>計画</h2>${restoreFacts([['計画日',data.plan_date],['timezone',data.timezone],['Today取得時刻',stepTime(data.snapshot_at,ctx.timezone)],['保存枠',`${data.saved.length}/20（全4状態を含む）`]])}
    <p>延期・保留・解除は当日の取扱記録です。Taskの期限・状態は変えず、翌日へ自動登録しません。解除・完了後も枠は回復しません。</p>
    <label for="step-timezone">計画timezone（IANA名）</label><input id="step-timezone" value="${esc(ctx.timezone)}" autocomplete="off">${stepButton('別timezoneの計画を取得','timezone',null,frozen)}
    ${oldDay?'<p class="approval-warning" role="alert">日付が変わりました。当日を再取得するまで保存できません。</p>':''}</section>
    <section><h2>保存行</h2><p>今日の対象（SELECTED）: ${data.saved.filter(row=>row.state==='SELECTED').length}件</p>${data.saved.length&&!data.saved.some(row=>row.state==='SELECTED')?'<p>今日の対象はありません。当日の取扱記録を表示しています。</p>':''}<ul class="step-list">${saved||'<li>選択がありません。</li>'}</ul></section>
    <section><h2>候補（最大20件）</h2>${data.truncated?'<p>候補は表示上限に達しています。Task管理からほかのOpen Taskを選べます。</p>':''}<ul class="step-list">${remaining||'<li>候補がありません。</li>'}</ul></section>${extra}
    <section class="panel panel-pad"><h2>Project全体の判断待ち</h2>${ctx.overview?`<p>Overview取得時刻: ${esc(stepTime(ctx.overview.generated_at,ctx.timezone))}（Todayとは別取得）</p>${readCollection('Pending Approval',ctx.overview.pending_approvals,'approvals')}${readCollection('Decision Draft',ctx.overview.decision_drafts,'decisions')}`:ctx.overviewError?'<p>判断待ちの取得に失敗しました。空とは断定できません。</p><a href="#/dashboard">Dashboardで確認</a>':'<p role="status">判断待ちを別途取得中…</p>'}</section>`;
}
function renderOwnerReview(ctx) {
  if(!ctx.data) return '<a href="#/resume">Resumeへ</a>';
  const data=ctx.data, frozen=stepFrozen(ctx);
  return `<section class="panel panel-pad"><h2>対象AI Session</h2>${readValue(data.session)}<p>Review取得時刻: ${esc(stepTime(data.snapshot_at))}</p><p>Session更新時刻は判断の鮮度・有効期限ではありません。既知Sessionだけを表示しています。</p><a href="#/resume?session_id=${encodeURIComponent(ctx.session)}">同じSessionのResumeへ</a></section>
    <section><h2>Proposed Actions</h2><p>最大20件。PENDING／DEFERREDは判断可能、ACCEPTED／MODIFIED／REJECTEDは確定です。</p>
    <p>PENDING: ${data.proposed_actions.filter(a=>a.owner_decision==='PENDING').length}件 / DEFERRED: ${data.proposed_actions.filter(a=>a.owner_decision==='DEFERRED').length}件</p>
    ${data.proposed_actions.some(a=>a.owner_decision==='DEFERRED')?'<p>保留があります。再判断できます。</p>':''}${data.proposed_actions.length&&data.proposed_actions.every(a=>!['PENDING','DEFERRED'].includes(a.owner_decision))?'<p>全件判断済みです。</p>':''}
    ${data.proposed_actions.length?`<ul class="step-list">${data.proposed_actions.map((action,index)=>{
      const draft=stepUI.drafts.get(reviewDraftKey(ctx,index)), editable=['PENDING','DEFERRED'].includes(action.owner_decision);
      return `<li class="panel panel-pad" data-review="${index}"><h3>提案 ${index+1}</h3>${readValue(Object.fromEntries(Object.entries(action).filter(([key])=>!['decision_history','owner_modified_value'].includes(key))))}
        <h4>現在の修正文</h4><p class="continuity-value">${esc(action.owner_modified_value??'—')}</p><details><summary>判断履歴 ${action.decision_history.length}/20件</summary><ol>${action.decision_history.map(item=>`<li>${esc(item.status)} / ${esc(item.decided_at?stepTime(item.decided_at):'判断時刻の記録なし')}</li>`).join('')}</ol><p>過去の修正文全文を表示する履歴ではありません。</p></details>
        ${editable?`<label for="owner-decision-${index}">記録する判断</label><select id="owner-decision-${index}" data-step-decision="${index}"${frozen?' disabled':''}>${['ACCEPTED','MODIFIED','REJECTED','DEFERRED'].map(value=>`<option value="${value}"${(draft?.decision||'ACCEPTED')===value?' selected':''}>${({ACCEPTED:'採用',MODIFIED:'修正',REJECTED:'却下',DEFERRED:'保留'})[value]}を記録</option>`).join('')}</select>
        <div${draft?.decision==='MODIFIED'?'':' hidden'} data-modified-box="${index}"><label for="owner-modified-${index}">修正文</label><textarea id="owner-modified-${index}" data-step-modified="${index}" aria-describedby="owner-count-${index}"${frozen?' disabled':''}>${esc(draft?.modified||'')}</textarea><p id="owner-count-${index}">${[...(draft?.modified||'')].length}/1000文字。空白のみは保存できません。</p></div>${stepButton('内容を確認','review-confirm',index,frozen)}`:'<p>確定済み。異なる判断へ変更できません。</p>'}</li>`;
    }).join('')}</ul>`:'<p>提案がありません。</p>'}</section>
    <section class="panel panel-pad"><h2>Next Action（参照専用）</h2>${data.next_action==null?'<p>推奨行動はありません。</p>':readValue(data.next_action)}<p>判断保存・実行の対象ではありません。</p></section>`;
}
function renderStepKeepingFocus(ctx) {
  if(!stepCurrent(ctx))return;
  const active=document.activeElement,id=main.contains(active)?active.id:null;
  const caret=active?.selectionStart;
  const value=active?.value;
  renderStep(ctx);
  if(id) { const target=document.getElementById(id);if(target&&value!==undefined)target.value=value;target?.focus({preventScroll:true});if(typeof caret==='number'&&target?.setSelectionRange)target.setSelectionRange(caret,caret); }
}
function renderStep(ctx) {
  if(!stepCurrent(ctx)) return;
  const op=stepUI.operations.get(ctx.key);
  main.innerHTML=`<div class="step-surface" aria-busy="${op?.pending?'true':'false'}">${heading(ctx.kind==='today'?'Today':'Owner Review','Ownerの明示操作だけを保存します。',stepButton('再取得・現在値を確認','refresh'))}
    <div id="step-result" role="status" tabindex="-1">${esc(ctx.notice||'')}</div>${ctx.error?stepError(ctx.error):''}
    ${op?`<div class="approval-warning" role="status">${op.pending?'保存中です。':'保存結果の確認・競合解消が必要です。入力を自動再送しません。再取得して比較してください。'}</div>`:''}
    ${ctx.comparison?`<section class="panel panel-pad"><h2>送信予定値と再取得した現在値の比較</h2><h3>送信予定値</h3>${readValue(ctx.comparison)}<p>現在値は下の対象に表示しています。一致していても元の要求の成功を証明するものではありません。再保存は内容確認から行ってください。</p></section>`:''}
    ${ctx.orphanDrafts?.length?`<section><h2>取得対象からなくなった提案の未保存入力</h2>${ctx.orphanDrafts.map(draft=>readValue(draft)).join('')}<p>別の提案へ自動転用しません。</p></section>`:''}${ctx.kind==='today'?renderToday(ctx):renderOwnerReview(ctx)}</div>`;
}
async function refreshStep(ctx) {
  if(!stepCurrent(ctx)||stepUI.operations.get(ctx.key)?.pending) return;
  const unresolved=stepUI.operations.get(ctx.key);
  if(!unresolved&&!allowStepLeave()) return;
  const drafts=new Map(stepUI.drafts);
  const oldData=ctx.data;
  const current=beginViewRead(); ctx.current=current;
  closeStepConfirmation(); ctx.error=null;
  try {
    const data=await stepRead(stepReadPath(ctx)); if(!stepCurrent(ctx)) return;
    ctx.data=data; ctx.comparison=unresolved?.payload || (drafts.size?{message:'未保存入力を保持しています。現在値と比較してください。'}:null);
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
    // A Task query from the old plan must not auto-select a target in the new one.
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
    stepUI.drafts.set(reviewDraftKey(ctx,index),{decision,modified});
    if(decision==='MODIFIED'&&(!modified.trim()||[...modified].length>1000)) {
      const input=document.getElementById(`owner-modified-${index}`);input.setAttribute('aria-invalid','true');input.focus();return;
    }
    const payload={action_id:proposal.action_id,decision,expected_handoff_revision:ctx.data.handoff_revision};
    if(decision==='MODIFIED')payload.modified_value=modified;
    stepUI.confirmation={ctx,payload,index,trigger:element};
    document.getElementById('step-confirm-values').innerHTML=restoreFacts([['Project',ctx.project],['Session',ctx.session],['action_id',proposal.action_id],['元提案',structuredValue(proposal.proposal??proposal)],['現在判断',proposal.owner_decision],['記録後判断',decision],['修正文',decision==='MODIFIED'?modified:'—']]);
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
    stepUI.drafts.set(reviewDraftKey(ctx,index),{decision:target.value,modified:input.value});
    main.querySelector(`[data-modified-box="${index}"]`).hidden=target.value!=='MODIFIED';
  }
});
main.addEventListener('input',event=>{
  const ctx=stepUI.context,index=event.target.dataset.stepModified;
  if(!ctx||!stepCurrent(ctx)||stepFrozen(ctx)||index===undefined)return;
  const modified=event.target.value,decision=document.getElementById(`owner-decision-${index}`).value;
  stepUI.drafts.set(reviewDraftKey(ctx,index),{decision,modified});
  event.target.setAttribute('aria-invalid',String(!modified.trim()||[...modified].length>1000));
  document.getElementById(`owner-count-${index}`).textContent=`${[...modified].length}/1000文字。空白のみは保存できません。`;
});
window.addEventListener('beforeunload',event=>{if(stepDirty()){event.preventDefault();event.returnValue='';}});
document.addEventListener('visibilitychange',()=>{
  const ctx=stepUI.context;
  if(!document.hidden&&ctx?.kind==='today'&&stepCurrent(ctx)&&ctx.data&&stepDay(ctx.timezone)!==ctx.day)renderStep(ctx);
});

start();
