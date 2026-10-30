// Offline DOM fixtures: no actual browser, provider or semantic acceptance.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

class Element {
  constructor() { this.children = []; this.events = new Map(); this.value = ""; this.textContent = ""; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, handler) { this.events.set(name, handler); }
  setAttribute() {}
  reportValidity() { return true; }
  set innerHTML(value) { throw Error("Unsafe HTML"); }
}
async function setup({ enabled = false, modesFail = false, saved = false } = {}) {
  const ids = new Map();
  const el = (id) => { if (!ids.has(id)) ids.set(id, new Element()); return ids.get(id); };
  el("mode").value = "fixed";
  el("question").value = "evaluation";
  el("corpus").value = "corpus:1";
  const calls = [];
  const context = vm.createContext({
    document: { getElementById: el, createElement: () => new Element() },
    URL, window: { location: { href: "http://localhost/" } }, history: { replaceState() {} },
    clearTimeout() {}, setTimeout() {},
    fetch: async (url, options) => {
      calls.push({ url, options });
      let data;
      if (url === "/api/modes") data = { default: "fixed", single: { enabled, reason: "single_mode_not_ready" } };
      else if (url === "/api/corpora") data = { corpora: [{ corpus_id: "corpus:1", topic: "Fixture", papers: 1, abstracts: 1, full_texts: 0, date: "2026-10-30" }] };
      else if (url === "/api/tasks") data = { task_id: "task:1" };
      else data = { request: { mode: "single", question: "fixture" }, status: saved ? "running" : "cancelled",
        execution_active: false, checkpoint_available: saved,
        usage: { model_calls: 0, tool_attempts: 0, input_tokens: 0, output_tokens: 0, unresolved: 0 }, limits: {} };
      const ok = !(modesFail && url === "/api/modes");
      return { ok, json: async () => ok ? data : { error: "read_failed" } };
    }
  });
  vm.runInContext(readFileSync(join(__dirname, "../../src/research_assistant/static/app.js"), "utf8"), context);
  await new Promise(setImmediate);
  return { el, calls, context };
}

test("fixed remains default; blocked single mode is explained without starting work", async () => {
  const { el, calls } = await setup();
  assert.equal(el("mode").value, "fixed");
  assert.equal(el("single-option").disabled, true);
  assert.match(el("mode-info").textContent, /unavailable/i);
  assert.equal(calls.some(c => c.options?.method === "POST"), false);
});

test("explicit available single selection is sent in the task request", async () => {
  const { el, calls } = await setup({ enabled: true });
  el("mode").value = "single";
  el("mode").events.get("change")();
  await el("compare-button").events.get("click")();
  const post = calls.find(c => c.url === "/api/tasks");
  assert.equal(JSON.parse(post.options.body).mode, "single");
  assert.match(el("run-mode").textContent, /Single agent/);
});

test("a failed readiness read leaves single closed and fixed usable", async () => {
  const { el } = await setup({ modesFail: true });
  assert.equal(el("single-option").disabled, true);
  assert.match(el("mode-info").textContent, /cannot verify/i);
  assert.equal(el("compare-button").disabled, false);
});

test("saved single status is passive and keeps explicit recovery controls", async () => {
  const { el, calls, context } = await setup({ saved: true });
  await vm.runInContext('refreshRun("task:1")', context);
  assert.match(el("run-mode").textContent, /Single agent/);
  assert.match(el("run-status").textContent, /interrupted/);
  assert.equal(el("resume-run").hidden, false);
  assert.equal(calls.some(c => c.options?.method === "POST"), false);
});
