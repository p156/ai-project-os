const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInContext} = require('node:vm');
const {JSDOM} = require('jsdom');

test('home and workboard scope progress, approvals and card materials to their owners', async t => {
  const root = join(__dirname, '..');
  const dom = new JSDOM(readFileSync(join(root, 'index.html'), 'utf8'), {
    url: 'http://127.0.0.1:8000/', runScripts: 'outside-only',
  });
  t.after(() => dom.window.close());
  const context = dom.getInternalVMContext();
  const run = code => runInContext(code, context);
  const first = '11111111-1111-4111-8111-111111111111';
  const second = '22222222-2222-4222-8222-222222222222';
  const task = {
    id: '33333333-3333-4333-8333-333333333333', project_id: first,
    title: 'Make character', status: 'IN_PROGRESS', next_action: 'Pick a concept', revision: 2,
  };
  const cancelled = {...task, id:'44444444-4444-4444-8444-444444444444', title:'Discard draft', status:'CANCELLED'};
  const approvals = [{id: 'approval', project_id: first, status: 'PENDING', operation: 'ACTIVATE', reason: 'Check the draft'}];
  const material = [{id:'one', title:'World notes', content:'Harbour'}, {id:'two', title:'Market notes', content:'Unselected'}];
  const calls = [];
  let projects = [{id:first,name:'Game'}, {id:second,name:'Proposal'}];
  let conflict = false;
  dom.window.fetch = async (path, options = {}) => {
    calls.push({path, options});
    let payload = [];
    if (path.includes('/projects?')) payload = {items:projects};
    else if (path.endsWith('/deletion')) payload = {
      name:'Game', goals:0, tasks:2, contexts:3, artifacts:2, notes:0,
      decisions:0, approvals:1, work_sessions:0, markdown_source:true,
    };
    else if (path.endsWith('/projects/' + first) && options.method === 'DELETE') {
      projects = projects.filter(project => project.id !== first);
      payload = {files_removed:true};
    }
    else if (path.includes('/approvals')) payload = approvals;
    else if (path.includes('/tasks?')) payload = path.includes(first) ? {items:[task,cancelled],total:2} : {items:[],total:0};
    else if (path.endsWith('/tasks/' + task.id)) {
      if (options.method === 'PATCH') {
        if (conflict) return {ok:false,status:409,json:async () => ({error:{code:'CONFLICT'}})};
        const {status, block_reason} = JSON.parse(options.body);
        Object.assign(task, {status, revision:task.revision + 1});
        if (block_reason !== undefined) task.block_reason = block_reason;
      }
      payload = task;
    }
    else if (path.includes('/contexts?')) payload = material;
    else if (path.endsWith('/contexts') && options.method === 'POST') {
      payload = {...JSON.parse(options.body), id:'result'};
      material.push(payload);
    }
    return {ok:true,status:200,json:async () => payload};
  };
  run(readFileSync(join(root, 'app.js'), 'utf8').replace(/\nstart\(\);\s*$/, ''));
  await run('start()');
  const document = dom.window.document;
  const goals = () => [...document.querySelectorAll('.goal-home-card')];
  assert.match(goals()[0].textContent, /確認が必要/);
  assert.match(goals()[0].textContent, /Pick a concept/);
  assert.match(goals()[0].textContent, /0 \/ 1 件完了/);
  assert.doesNotMatch(goals()[1].textContent, /確認が必要|Pick a concept/);
  // replaceState makes the route deterministic without an asynchronous hashchange.
  dom.window.history.replaceState(null, '', '#/workboard');
  await run('route()');
  assert.match(document.querySelector('.work-now').textContent, /Make character/);
  assert.match(document.querySelector('[data-work-lane="BLOCKED"]').textContent, /Check the draft/);
  assert.match(document.querySelector('.work-cancelled').textContent, /取消済み（1件）.*Discard draft/);
  assert.doesNotMatch(document.querySelector('.work-lanes').textContent, /Discard draft/);
  dom.window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  dom.window.HTMLDialogElement.prototype.close = function () { this.open = false; };
  run('workPlan()');
  document.querySelector('#work-plan-import').value = 'Story\tFinish the outline\tChoose a setting';
  document.querySelector('#work-plan-review').click();
  assert.equal(document.querySelectorAll('[data-work-draft]').length, 1);
  assert.ok(!calls.some(({path}) => path.endsWith('/tasks/batch')));
  await document.querySelector('#editor-form').onsubmit(new dom.window.Event('submit', {cancelable:true}));
  const registration = calls.find(({path}) => path.endsWith('/tasks/batch'));
  assert.deepEqual(JSON.parse(registration.options.body), [
    {title:'Story', description:'Finish the outline', next_action:'Choose a setting'},
  ]);
  const detailStart = calls.length;
  dom.window.history.replaceState(null, '', '#/tasks?task_id=' + task.id + '&from=workboard');
  await run('route()');
  const detailReads = calls.slice(detailStart).map(({path}) => path);
  assert.ok(detailReads.some(path => path.endsWith('/artifacts?task_id=' + task.id)));
  assert.ok(!detailReads.some(path => path.includes('/goals') || path.includes('/tasks?')));
  assert.equal(document.querySelector('#main h1').textContent, task.title);
  assert.equal(document.querySelector('#list-search'), null);
  const instruction = document.querySelector('[data-work-instruction]');
  instruction.value = 'Give three ideas';
  document.querySelector('#work-exchange input[type=checkbox]').checked = true;
  instruction.dispatchEvent(new dom.window.Event('input', {bubbles: true}));
  assert.match(document.querySelector('[data-work-preview]').value, /Give three ideas[\s\S]*Harbour/);
  assert.doesNotMatch(document.querySelector('[data-work-preview]').value, /Unselected/);
  const result = document.querySelector('#work-exchange form');
  result.elements.answer.value = 'Draft answer';
  await result.onsubmit(new dom.window.Event('submit', {cancelable:true}));
  assert.equal(JSON.parse(calls.at(-1).options.body).task_id, task.id);
  assert.match(document.querySelector('[data-work-results]').textContent, /Draft answer/);
  await run('route()');
  assert.match(document.querySelector('[data-work-results]').textContent, /Draft answer/);
  assert.equal(document.querySelectorAll('#work-exchange input[type=checkbox]').length, 2);
  approvals[0].status = 'REJECTED';
  dom.window.history.replaceState(null, '', '#/home');
  await run('route()');
  assert.doesNotMatch(goals()[0].textContent, /確認が必要/);
  approvals[0].status = 'PENDING';
  await run('refreshHomeApprovals()');
  assert.match(goals()[0].textContent, /確認が必要/);
  assert.doesNotMatch(goals()[1].textContent, /確認が必要/);

  dom.window.history.replaceState(null, '', '#/workboard');
  await run('route()');
  const lane = status => document.querySelector(`[data-work-lane="${status}"]`);
  assert.equal(lane('BLOCKED').querySelector('a').draggable, false);
  const move = (target, plainTextOnly = false) => {
    const card = document.querySelector('[data-work-card]');
    const store = new Map();
    const transfer = {
      setData:(key, value) => store.set(key, value),
      getData:key => plainTextOnly && key !== 'text/plain' ? '' : store.get(key),
    };
    const fire = (type, element) => {
      const event = new dom.window.Event(type, {bubbles:true, cancelable:true});
      Object.defineProperty(event, 'dataTransfer', {value:transfer});
      element.dispatchEvent(event);
    };
    fire('dragstart', card);
    fire('dragover', lane(target));
    assert.ok(lane(target).classList.contains('work-drop-target'));
    fire('drop', lane(target));
    return new Promise(resolve => setImmediate(resolve));
  };
  const patches = () => calls.filter(call => call.options.method === 'PATCH');
  await move('COMPLETED', true);
  assert.deepEqual(JSON.parse(patches().at(-1).options.body), {status:'COMPLETED', expected_revision:2});
  assert.match(lane('COMPLETED').textContent, /Make character/);
  conflict = true;
  await move('TODO');
  assert.match(lane('COMPLETED').textContent, /Make character/);
  assert.match(document.querySelector('#toast').textContent, /移動の保存を確認できませんでした/);
  conflict = false;
  await move('TODO');
  assert.match(lane('TODO').textContent, /Make character/);
  const patchCount = patches().length;
  await move('BLOCKED');
  assert.equal(patches().length, patchCount);
  assert.equal(document.querySelector('#field-status').value, 'BLOCKED');
  assert.deepEqual([...document.querySelector('#field-status').options].map(option => option.textContent),
    ['次にやる','進行中','待ち・詰まり','完了','取消済み']);
  assert.equal(document.querySelector('#task-block-review').hidden, false);
  assert.match(lane('TODO').textContent, /Make character/);
  assert.equal(document.querySelector('label[for="field-block_reason"]').textContent, '待ち・詰まりの理由');
  assert.equal(document.querySelector('[data-action="task-block-use"]'), null);
  const reason = document.querySelector('#field-block_reason');
  reason.value = '参考画像が届くのを待っている';
  reason.dispatchEvent(new dom.window.Event('input', {bubbles:true}));
  document.querySelector('[data-action="task-block-edited"]').click();
  assert.equal(patches().length, patchCount);
  await document.querySelector('#editor-form').onsubmit(new dom.window.Event('submit', {cancelable:true}));
  assert.equal(JSON.parse(patches().at(-1).options.body).block_reason, reason.value);
  assert.match(lane('BLOCKED').textContent, /参考画像が届くのを待っている/);

  dom.window.history.replaceState(null, '', '#/projects');
  await run('route()');
  document.querySelector(`[data-action="select"][data-id="${first}"]`).click();
  await run('perform("delete-project", document.querySelector("[data-action=delete-project]"))');
  assert.match(document.querySelector('#dialog-fields').textContent, /登録した資料フォルダの原本/);
  const confirmation = document.querySelector('#field-confirm_name');
  const submitDelete = () => document.querySelector('#editor-form')
    .onsubmit(new dom.window.Event('submit', {cancelable:true}));
  const deletions = () => calls.filter(call => call.options.method === 'DELETE');
  confirmation.value = 'Wrong project';
  await submitDelete();
  assert.equal(deletions().length, 0);
  confirmation.value = 'Game';
  await submitDelete();
  assert.deepEqual(JSON.parse(deletions()[0].options.body), {name:'Game'});
  dom.window.history.replaceState(null, '', '#/home');
  await run('route()');
  assert.equal(goals().length, 1);
  assert.match(goals()[0].textContent, /Proposal/);
});
