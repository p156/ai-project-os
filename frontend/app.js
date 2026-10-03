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
const dialog = document.getElementById("editor");
const form = document.getElementById("editor-form");
let routeRunning = false;
let routePending = false;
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
    throw new Error(message + (error.request_id ? `\nRequest ID: ${error.request_id}` : ""));
  }
  if (response.status === 204) return null;
  return response.json();
}

function heading(title, description, actions = "") {
  return `<div class="page-head"><div><h1>${esc(title)}</h1><p>${esc(description)}</p></div><div class="page-actions">${actions}</div></div>`;
}
function errorPanel(error) {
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
  return ({dashboard:"概要",projects:"Project",goals:"Goal",tasks:"Task",decisions:"Decision",contexts:"Context",notes:"Inbox・Note",artifacts:"Artifact",activity:"Activity",preview:"Context Preview",search:"検索",approvals:"Approvals",backups:"Backup",settings:"設定・状態"})[view] || "概要";
}
function navigate(view) { location.hash = "#/" + view; }
async function route() {
  if (routeRunning) { routePending = true; return; }
  routeRunning = true;
  try {
    do {
      routePending = false;
      await renderRoute();
    } while (routePending);
  } finally { routeRunning = false; }
}
async function renderRoute() {
  state.view = location.hash.replace(/^#\//, "").split("?")[0] || "dashboard";
  state.selected = "";
  document.querySelectorAll("[data-view]").forEach(link => link.classList.toggle("active", link.dataset.view === state.view));
  document.getElementById("breadcrumb-view").textContent = viewName(state.view);
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("menu-toggle").setAttribute("aria-expanded", "false");
  main.innerHTML = '<div class="loading">読み込み中…</div>';
  try {
    if (state.view === "dashboard") await dashboard();
    else if (state.view === "settings") await settings();
    else if (state.view === "approvals") await approvalsPage();
    else if (state.view === "backups") await backupsPage();
    else if (state.view === "search") await searchPage();
    else if (state.view === "preview") await previewPage();
    else await collection();
  } catch (error) { errorPanel(error); }
  main.focus({preventScroll:true});
}
function needProject() {
  if (state.projectId) return false;
  main.innerHTML = heading(viewName(state.view), "Projectを選ぶと内容を表示できます。", button("Projectを作成", "new-project", "primary")) +
    empty("Projectがありません", "最初のProjectを作成してください。");
  return true;
}

async function dashboard() {
  if (needProject()) return;
  const id = state.projectId;
  const [goals, tasksResult, decisions, activity] = await Promise.all([
    request(`/projects/${id}/goals`), request(`/projects/${id}/tasks?limit=200`),
    request(`/projects/${id}/decisions`), request(`/projects/${id}/activities?limit=6`)
  ]);
  const tasks = tasksResult.items;
  const inProgress = tasks.filter(item => item.status === "IN_PROGRESS");
  const blocked = tasks.filter(item => item.status === "BLOCKED");
  const drafts = decisions.filter(item => item.status === "DRAFT");
  const recent = (rows, view, text) => rows.length
    ? `<ul class="mini-list">${rows.slice(0,6).map(item => `<li><a href="#/${view}">${esc(item.title || item.operation)}</a><small>${esc(item.status || item.target_type || "")}　${date(item.updated_at || item.created_at)}</small></li>`).join("")}</ul>`
    : empty("まだありません", text);
  main.innerHTML = heading(project()?.name || "概要", "このProjectで動いている作業と、確認待ちの判断をまとめます。", button("Taskを追加", "new-task", "primary")) +
    `<div class="stats"><div class="stat"><strong>${goals.length}</strong><span>Goal</span></div><div class="stat"><strong>${inProgress.length}</strong><span>進行中のTask</span></div><div class="stat"><strong>${blocked.length}</strong><span>Blocked Task</span></div><div class="stat"><strong>${drafts.length}</strong><span>確認待ちDecision</span></div></div>
    <div class="dashboard-grid"><section class="panel"><div class="panel-head"><h2>Recent Projects</h2><a href="#/projects">一覧を見る</a></div>${recent([...state.projects].sort((a,b)=>String(b.updated_at).localeCompare(String(a.updated_at))),"projects","Projectを作成してください。")}</section>
    <section class="panel"><div class="panel-head"><h2>進行中のTask</h2><a href="#/tasks">一覧を見る</a></div>${recent(inProgress,"tasks","進行中のTaskはありません。")}</section>
    <section class="panel"><div class="panel-head"><h2>Blocked Task</h2><a href="#/tasks">一覧を見る</a></div>${recent(blocked,"tasks","Blocked Taskはありません。")}</section>
    <section class="panel"><div class="panel-head"><h2>Decision Draft</h2><a href="#/decisions">一覧を見る</a></div>${recent(drafts,"decisions","確認待ちのDecisionはありません。")}</section></div>
    <section class="panel" style="margin-top:18px"><div class="panel-head"><h2>最近のActivity</h2><a href="#/activity">すべて見る</a></div>${recent(activity,"activity","履歴はまだありません。")}</section>`;
}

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
async function collection() {
  const view = state.view;
  const config = configurations[view];
  if (!config) { navigate("dashboard"); return; }
  if (view !== "projects" && needProject()) return;
  if (view === "tasks") state.goals=await request(`/projects/${state.projectId}/goals`);
  let items = config.unwrap ? config.unwrap(await request(config.endpoint())) : await request(config.endpoint());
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
  if (state.selected && items.some(item => item.id === state.selected)) await detail();
  if (state.view==="goals") {
    const tree=await request(`/projects/${state.projectId}/goals/tree`);
    const node=item=>`<li><strong>${esc(item.title)}</strong> ${badge(item.status)}${item.children?.length?`<ul class="tree">${item.children.map(node).join("")}</ul>`:""}</li>`;
    document.getElementById("goal-tree").innerHTML=tree.length?`<ul class="tree">${tree.map(node).join("")}</ul>`:empty("Goalがありません","最初のGoalを作成してください。");
  }
}
async function detail() {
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
      const versions = await request(`/artifacts/${item.id}/versions`);
      state.versions=versions;
      document.getElementById("versions").innerHTML = `<h3>Version履歴</h3>${versions.map(v => `<div class="version-row"><strong>v${v.version}</strong>　${esc(v.file_name)}<br><small>${date(v.created_at)} / ${v.size_bytes} bytes</small><br><button type="button" class="text-button" data-action="download-version" data-version="${v.version}">Download</button></div>`).join("")}`;
    } catch(error) { document.getElementById("versions").textContent = error.message; }
  }
  if (state.view==="goals") {
    const [tasksResult,decisions]=await Promise.all([request(`/projects/${state.projectId}/tasks?limit=200`),request(`/projects/${state.projectId}/decisions`)]);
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
  document.getElementById("dialog-title").textContent=title;
  document.getElementById("dialog-kicker").textContent=kicker;
  document.getElementById("dialog-fields").innerHTML=fields;
  document.getElementById("dialog-submit").textContent=submitLabel;
  form.onsubmit=async event => {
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
async function searchPage() {
  const query=state.search||"";
  main.innerHTML=heading("検索","Project内の情報を横断して探します。")+
    `<form id="search-page-form" class="toolbar"><input id="search-page-input" type="search" value="${esc(query)}" placeholder="検索語を入力" aria-label="検索語"><button class="button primary">検索</button></form><div id="search-result" class="panel">${empty("検索語を入力","Decision、Context、Taskなどを探せます。")}</div>`;
  if(!query)return;
  const result=await request(`/search?q=${encodeURIComponent(query)}&project_id=${encodeURIComponent(state.projectId)}`);
  document.getElementById("search-result").innerHTML=result.items.length?result.items.map(item=>`<div class="record search-results"><span class="record-title">${esc(item.title)} ${badge(item.status)}</span><span class="record-sub">${esc(item.entity_type)} / ${date(item.updated_at)}</span><span class="record-body">${esc(item.content)}</span></div>`).join(""):empty("結果がありません","別の語で検索してください。");
}
async function previewPage() {
  if(needProject())return;
  main.innerHTML=heading("Context Preview","AIに渡す情報の選択結果とBudgetを確認します。")+
    `<form id="preview-form" class="panel panel-pad"><div class="field"><label for="preview-query">調べたいこと</label><input id="preview-query" name="query" required placeholder="例：現在のProject方針"></div><div class="split"><div class="field"><label for="preview-items">最大件数</label><input id="preview-items" name="max_context_items" type="number" min="1" max="200" value="10"></div><div class="field"><label for="preview-chars">最大文字数</label><input id="preview-chars" name="max_characters" type="number" min="1" max="200000" value="10000"></div></div><button class="button primary">Previewを作成</button></form><div id="preview-result" style="margin-top:18px"></div>`;
}
async function settings() {
  let online=false;
  try{const response=await fetch("/health",{cache:"no-store"});online=response.ok;}catch{}
  main.innerHTML=heading("設定・状態","この端末の接続状態を確認します。")+
    `<section class="panel panel-pad"><h2>接続</h2><p><span class="status-pill ${online?"":"offline"}"></span>Backend: ${online?"Online":"Offline"}</p><p>MCP: 状態はBackendから取得します（stdio）。</p><p>保存場所やBackupの設定は、現在のアプリ設定を使用します。</p></section>`;
}
async function approvalsPage() {
  const approvals = await request("/approvals");
  const pending = approvals.filter(item => item.status === "PENDING");
  document.getElementById("approval-count").textContent = pending.length;
  const list = approvals.length ? approvals.map(item => `<button type="button" class="record ${item.id===state.approvalSelected?"selected":""}" data-action="approval-select" data-id="${esc(item.id)}"><span class="record-title">${esc(item.operation)} ${badge(item.status)}</span><span class="record-sub">${esc(item.requested_by)}　${date(item.created_at)}</span>${item.reason ? `<span class="record-body">${esc(item.reason)}</span>` : ""}</button>`).join("") : empty("No pending approvals","承認待ちのProtected Write Requestはありません。");
  main.innerHTML = heading("Approvals","AIから届いたProtected Write Requestを確認し、Ownerとして判断します。") + `<div class="grid"><section class="panel"><div class="panel-head"><h2>Approval一覧</h2><span>${pending.length}件 pending / ${approvals.length}件 total</span></div>${list}</section><aside class="panel" id="approval-detail">${empty("Approvalを選択","一覧から選ぶとReviewを表示します。")}</aside></div>`;
  if (state.approvalSelected && approvals.some(item => item.id === state.approvalSelected)) await approvalDetail(approvals.find(item => item.id === state.approvalSelected));
}
async function backupsPage() {
  const result = await request("/backups");
  const rows = result.length ? result.map(item => `<button type="button" class="record" data-action="backup-select" data-id="${esc(item.backup_id)}"><span class="record-title">${esc(item.backup_id)} ${badge(item.status)}</span><span class="record-sub">${date(item.created_at)}　${esc(item.verification_result)}　${esc(item.backup_size)} bytes</span></button>`).join("") : empty("Backupがありません","Create Backup Nowから作成できます。");
  main.innerHTML = heading("Backup","現在のデータを検証済みPackageとして保存します。",button("Create Backup Now","backup-create","primary")) + `<div class="grid"><section class="panel"><div class="panel-head"><h2>Backup一覧</h2><span>${result.length}件</span></div>${rows}</section><aside class="panel" id="backup-detail">${empty("Backupを選択","一覧から選ぶと詳細を表示します。")}</aside></div>`;
}
async function backupDetail(item) {
  const host = document.getElementById("backup-detail");
  if (!host) return;
  host.innerHTML = `<div class="detail"><h2>Backup Detail</h2>${badge(item.status)}<dl class="facts">${[["Backup ID",item.backup_id],["Created At",date(item.created_at)],["Status",item.status],["Verification",item.verification_result],["Package Size",`${item.backup_size} bytes`],["Format Version",item.format_version],["Application Version",item.application_version],["Schema Version",item.schema_version],["Database Verification",item.database?.verification],["Artifact Count",item.artifact_count],["Artifact Total Size",`${item.artifact_total_size} bytes`]].filter(([,value])=>value!==null&&value!==undefined).map(([label,value])=>`<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join("")}</dl><p>RestoreはPhase 8 Step 2では提供していません。</p></div>`;
}

function snapshotFields(decision) {
  return [["Title", decision.title], ["Decision", decision.decision], ["Reason", decision.reason], ["Status", decision.status], ["Related Goal", decision.goal_id], ["Supersedes", decision.supersedes_decision_id]].filter(([, value]) => value !== null && value !== undefined && value !== "").map(([label, value]) => `<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join("");
}
async function approvalDetail(approval) {
  const host = document.getElementById("approval-detail");
  if (!host || !approval) return;
  document.querySelectorAll(".record[data-action='approval-select']").forEach(node => node.classList.toggle("selected", node.dataset.id === approval.id));
  const decision = await request(`/decisions/${approval.decision_id}`);
  const previous = approval.operation === "SUPERSEDE" && decision.supersedes_decision_id
    ? await request(`/decisions/${decision.supersedes_decision_id}`) : null;
  const fields = [["Operation", approval.operation], ["Target Type", "DECISION"], ["Target ID", approval.decision_id], ["Requested By", approval.requested_by], ["Requested At", date(approval.created_at)], ["Reason", approval.reason], ["Status", approval.status]];
  const fieldRows = fields.filter(([, value]) => value !== null && value !== undefined && value !== "").map(([label, value]) => `<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join("");
  const beforeView = previous ? `<h3>旧Decision Before</h3><div class="approval-snapshot"><strong>${esc(previous.status)}</strong><dl class="facts">${snapshotFields(previous)}</dl></div><h3>旧Decision After</h3><div class="approval-snapshot"><strong>SUPERSEDED</strong><dl class="facts">${snapshotFields({...previous, status: "SUPERSEDED"})}</dl></div><h3>新Decision Before</h3>` : "<h3>Before</h3>";
  const afterStatus = "ACTIVE";
  const actions = approval.status === "PENDING" ? `<div class="detail-actions"><button type="button" class="button primary" data-action="approval-approve" data-id="${esc(approval.id)}" ${state.approvalBusy?"disabled":""}>Approve</button><button type="button" class="button danger" data-action="approval-reject" data-id="${esc(approval.id)}" ${state.approvalBusy?"disabled":""}>Reject</button></div>` : "";
  const note = approval.status === "CONFLICTED" ? `<p class="approval-warning">Request作成後に対象Decisionが変更されたため、実行されませんでした。</p>` : "";
  host.innerHTML = `<div class="detail"><h2>Approval Review</h2>${badge(approval.status)}${note}<dl class="facts">${fieldRows}</dl>${beforeView}<div class="approval-snapshot"><strong>${esc(decision.status)}</strong><dl class="facts">${snapshotFields(decision)}</dl></div><h3>新Decision After</h3><div class="approval-snapshot"><strong>${afterStatus}</strong><dl class="facts">${snapshotFields({...decision, status: afterStatus})}</dl></div>${actions}</div>`;
}

async function perform(action, element) {
  if(action==="retry"){await route();return;}
  if(action==="approval-select"){state.approvalSelected=element.dataset.id;await approvalDetail((await request("/approvals")).find(item=>item.id===state.approvalSelected));return;}
  if(action==="backup-select"){await backupDetail((await request(`/backups/${encodeURIComponent(element.dataset.id)}`)));return;}
  if(action==="backup-create"){
    if(state.backupBusy)return;
    state.backupBusy=true; element.disabled=true; element.textContent="Creating backup…";
    try{await request("/backups",{method:"POST"});toast("Backupを作成しました。");await backupsPage();}
    catch(error){toast(error.message,true);}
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
  try{await perform(target.dataset.action,target);}catch(error){toast(error.message,true);}
});
main.addEventListener("change",async event=>{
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
  state.search=document.getElementById("search-input").value.trim();
  navigate("search");
  if(state.view==="search")searchPage().catch(error=>errorPanel(error));
});
document.getElementById("dialog-close").addEventListener("click",()=>dialog.close());
document.getElementById("dialog-cancel").addEventListener("click",()=>dialog.close());
dialog.addEventListener("close",()=>{state.supersedesId="";});
window.addEventListener("hashchange",()=>{state.filter="";state.goalFilter="";state.priorityFilter="";state.operationFilter="";route();});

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
start();
