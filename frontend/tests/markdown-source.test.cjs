const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {JSDOM} = require("jsdom");

test("Owner can register, reload and remove a Markdown source in the selected project", async t => {
  const root = path.resolve(__dirname, "..");
  const dom = new JSDOM(fs.readFileSync(path.join(root, "index.html"), "utf8"), {
    url: "http://127.0.0.1:8000/#/contexts", runScripts: "outside-only",
  });
  const w = dom.window;
  t.after(() => w.close());
  const projectId = "aa000000-0000-4000-8000-000000000001";
  const endpoint = `/api/v1/projects/${projectId}/markdown-source`;
  w.sessionStorage.setItem("ai-project-os.session", "test-session");
  w.localStorage.setItem("ai-project-os.project", projectId);
  w.confirm = () => true;
  let source = null;
  let failReload = true;
  const mutations = [];
  const response = (body, status = 200) => ({ok: status < 400, status, json: async () => body});
  w.fetch = async (url, opts = {}) => {
    if (url === "/api/v1/projects?limit=200") return response({items: [{id: projectId, name: "Demo"}]});
    if (url === `/api/v1/projects/${projectId}/contexts`) return response([]);
    if (url === endpoint && opts.method === "POST") {
      assert.equal(opts.headers.Authorization, "Bearer test-session");
      mutations.push("register");
      const {root_path} = JSON.parse(opts.body);
      source = {root_path, retrieved_at: "2026-11-17T01:00:00Z",
        last_attempt_at: "2026-11-17T00:59:59Z", status:"SUCCESS",
        documents: [{path: "<img>.md", modified_at:"2026-11-16T01:00:00Z"}]};
      return response(source, 201);
    }
    if (url === endpoint + "/reload" && opts.method === "POST") {
      mutations.push("reload");
      if (failReload) {
        failReload = false;
        source = {...source, last_attempt_at:"2026-11-17T02:00:00Z", status:"FAILED",
          retrieval_error:"INVALID_ENCODING", possibly_stale:true};
        return response({error:{code:"VALIDATION_ERROR"}},422);
      }
      source = {...source, status:"CHANGED", retrieval_error:null, possibly_stale:false,
        documents: [{path: "updated.md"}]};
      return response(source);
    }
    if (url === endpoint && opts.method === "DELETE") {
      mutations.push("remove");
      source = null;
      return response(null, 204);
    }
    if (url === endpoint) return response(source);
    return response([]);
  };
  vm.runInContext(fs.readFileSync(path.join(root, "app.js"), "utf8"), dom.getInternalVMContext());
  const find = selector => w.document.querySelector(selector);
  async function waitUntil(test) {
    for (let i = 0; i < 100; i++) {
      if (test()) return;
      await new Promise(resolve => setTimeout(resolve, 5));
    }
    assert.fail("Markdown panel did not update");
  }

  await waitUntil(() => find("#markdown-root"));
  find("#markdown-root").value = "C:\\example";
  find("#markdown-source form").dispatchEvent(new w.Event("submit", {cancelable: true}));
  await waitUntil(() => find("[data-markdown-reload]"));
  assert.match(find("#markdown-source").textContent, /<img>\.md/);
  assert.equal(find("#markdown-source img"), null);
  find("[data-markdown-reload]").click();
  await waitUntil(() => find("#markdown-source").textContent.includes("最後に取得できた資料"));
  assert.match(find("#markdown-source").textContent, /<img>\.md/);
  assert.match(find("#markdown-source").textContent, /古くなっている可能性/);
  find("[data-markdown-reload]").click();
  await waitUntil(() => find("#markdown-source").textContent.includes("updated.md"));
  find("[data-markdown-remove]").click();
  await waitUntil(() => find("#markdown-root"));
  assert.deepEqual(mutations, ["register", "reload", "reload", "remove"]);
});
