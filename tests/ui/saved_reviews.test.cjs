// Isolated rendering contracts, not a browser, model-quality or human-review audit.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.events = new Map(); this.textContent = ""; this.attributes = {}; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = [...nodes]; }
  addEventListener(name, handler) { this.events.set(name, handler); }
  setAttribute(name, value) { this.attributes[name] = value; }
  set innerHTML(value) { throw new Error("Untrusted HTML sink used"); }
  set outerHTML(value) { throw new Error("Untrusted HTML sink used"); }
  insertAdjacentHTML() { throw new Error("Untrusted HTML sink used"); }
}
function all(node) { return [node, ...node.children.flatMap(all)]; }
function text(node) { return all(node).map((item) => item.textContent).join("\n"); }
const hostile = '<img src=x onerror="throw Error(123)">';
function review(judgement = "supported", purpose = "human_source_review") {
  return {
    score: { supported: judgement === "supported" ? 1 : 0, audited: 1, total_material_claims: 2,
      unaudited: 1, task_success: null, fabricated_core_failure: false, review_basis: purpose },
    audits: [{ judgement, claim_id: "claim:1", reviewer: hostile, reviewed_at: "2026-10-27T21:17:11Z",
      purpose, source_basis: hostile, is_core: true, fabricated_core: false, evidence_ids: ["passage:1"] }],
    task_review: null, scored_at: "2026-10-27T21:17:11Z", score_artifact_hash: "a".repeat(64),
    report_hash: "b".repeat(64)
  };
}
function setup(records, claims = 2) {
  const ids = new Map();
  const state = { fail: false, calls: [] };
  const context = vm.createContext({
    document: { createElement: (tag) => new Element(tag), getElementById: (id) => {
      if (!ids.has(id)) ids.set(id, new Element("div"));
      return ids.get(id);
    } },
    URL, window: { location: { href: "http://127.0.0.1:8002/" } }, clearTimeout, setTimeout,
    fetch: async (url) => {
      state.calls.push(url);
      const data = url === "/api/corpora" ? { corpora: [] } : state.fail
        ? { error: "invalid_review_artifact" }
        : { records, total_material_claims: claims,
          material_claims: [{ claim_id: "claim:1", location: "findings/0", item: { claim: hostile } }] };
      return { ok: !state.fail, json: async () => data };
    }
  });
  vm.runInContext(readFileSync(join(__dirname, "../../src/research_assistant/static/app.js"), "utf8"), context);
  const panel = vm.runInContext('savedReviews({ task_id: "task:fixture" })', context);
  const button = all(panel).find((node) => node.tag === "button");
  return { panel, button, state, load: () => button.events.get("click")() };
}

test("conflicting records retain individual counts, attribution and literal untrusted text", async () => {
  const { panel, button, state, load } = setup([review(), review("contradicted", "software_fixture")]);
  await load();
  const rendered = text(panel);
  assert.match(rendered, /2 separate review records/);
  assert.match(rendered, /1\/1 audited claims supported · 1\/2 claims audited · 1 unaudited/);
  assert.match(rendered, /0\/1 audited claims supported · 1\/2 claims audited · 1 unaudited/);
  assert.match(rendered, /Attributed human review/);
  assert.match(rendered, /Software fixture only/);
  assert.match(rendered, /Task success: Unmeasured/);
  assert.match(rendered, /may overlap or disagree/);
  assert.ok(rendered.includes(hostile));
  assert.equal(all(panel).some((node) => node.tag === "img" || node.tag === "script"), false);
  assert.equal(all(panel).filter((node) => node.attributes.role === "status").length, 1);
  assert.equal(button.disabled, false);
  assert.equal(state.calls.filter((url) => url.includes("/reviews")).length, 1);
});

test("empty claim/review sets never imply perfect support or task success", async () => {
  const { panel, load } = setup([], 0);
  await load();
  assert.match(text(panel), /No saved review records. 0 material claims/);
  assert.match(text(panel), /support and task success remain unmeasured/);
  assert.doesNotMatch(text(panel), /100%|Passed the supplied review/);
});

test("a failed refresh removes prior judgements and leaves an accessible retry", async () => {
  const { panel, button, state, load } = setup([review()]);
  await load();
  assert.ok(text(panel).includes(hostile));
  state.fail = true;
  await load();
  assert.match(text(panel), /invalid_review_artifact. No review judgement is shown/);
  assert.equal(text(panel).includes(hostile), false);
  assert.equal(button.disabled, false);
});
