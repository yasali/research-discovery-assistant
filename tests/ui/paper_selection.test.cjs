// Offline interaction contracts; no actual model, browser or scientific acceptance.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

class Element {
  constructor(tag = "div") { this.tag = tag; this.children = []; this.events = new Map(); this.value = ""; this.textContent = ""; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, handler) { this.events.set(name, handler); }
  setAttribute() {}
  reportValidity() { return true; }
  set innerHTML(value) { throw Error("Unsafe HTML"); }
}
function all(node) { return [node, ...node.children.flatMap(all)]; }
async function setup() {
  const ids = new Map();
  const el = (id) => { if (!ids.has(id)) ids.set(id, new Element()); return ids.get(id); };
  el("mode").value = "fixed"; el("question").value = "Synthetic evaluation"; el("corpus").value = "corpus:1";
  const calls = [];
  const context = vm.createContext({
    document: { getElementById: el, createElement: (tag) => new Element(tag) },
    URL, window: { location: { href: "http://localhost/" } }, history: { replaceState() {} },
    clearTimeout() {}, setTimeout() {},
    fetch: async (url, options) => {
      calls.push({ url, options });
      const data = url === "/api/corpora" ? { corpora: [{ corpus_id: "corpus:1", topic: "Fixture", papers: 6, abstracts: 0, full_texts: 0, date: "2026-11-07" }] }
        : url === "/api/modes" ? { single: { enabled: false } } : url === "/api/search" ? { papers: [] }
          : url === "/api/tasks" ? { task_id: "task:1" }
            : { request: { mode: "fixed", question: "fixture" }, status: "cancelled", usage: {}, limits: {} };
      return { ok: true, json: async () => data };
    }
  });
  vm.runInContext(readFileSync(join(__dirname, "../../src/research_assistant/static/app.js"), "utf8"), context);
  await new Promise(setImmediate);
  const boxes = [];
  for (let i = 0; i < 6; i++) {
    const card = vm.runInContext(`showPaper({paper:{paper_id:"paper:${i}",title:"<img src=x> literal title",authors:[],full_text_status:"unavailable"},reason:"Fixture"},"corpus:1",true)`, context);
    boxes.push(all(card).find(node => node.tag === "input"));
    assert.equal(all(card).some(node => node.tag === "img"), false);
  }
  const choose = (i, checked = true) => { boxes[i].checked = checked; boxes[i].events.get("change")(); };
  return { el, calls, context, boxes, choose, request: () => JSON.parse(vm.runInContext("JSON.stringify(currentRequest())", context)) };
}

test("selection is ordered, capped at five and sent only after explicit comparison", async () => {
  const { el, calls, boxes, choose, request } = await setup();
  choose(4); choose(1); choose(3); choose(0); choose(2);
  assert.deepEqual(request().paper_ids, ["paper:4", "paper:1", "paper:3", "paper:0", "paper:2"]);
  assert.equal(boxes[5].disabled, true);
  choose(5); assert.equal(boxes[5].checked, false);
  assert.equal(calls.some(c => c.url === "/api/tasks"), false);
  const starting = el("compare-button").events.get("click")();
  assert.equal(boxes[0].disabled, true);
  await starting;
  const post = calls.find(c => c.url === "/api/tasks");
  assert.deepEqual(JSON.parse(post.options.body).paper_ids, request().paper_ids);
});

test("clear, corpus changes and new searches remove old selection", async () => {
  const { el, choose, request } = await setup();
  choose(0); el("clear-selection").events.get("click")();
  assert.equal("paper_ids" in request(), false);
  choose(1);
  await el("search-form").events.get("submit")({ preventDefault() {} });
  assert.equal("paper_ids" in request(), false);
  const next = await setup();
  next.choose(2); next.el("corpus").value = "corpus:other";
  next.el("corpus").events.get("change")();
  assert.equal("paper_ids" in next.request(), false);
  next.choose(2); // A stale result node cannot repopulate selection for another corpus.
  assert.equal("paper_ids" in next.request(), false);
});

test("Single clears explicit selection and saved report cards cannot select papers", async () => {
  const { el, choose, boxes, request, context } = await setup();
  choose(0); el("mode").value = "single"; el("mode").events.get("change")();
  assert.equal("paper_ids" in request(), false);
  assert.equal(boxes[0].disabled, true);
  const saved = vm.runInContext('showPaper({paper:{paper_id:"paper:old",title:"Saved",authors:[],full_text_status:"unavailable"},reason:"Saved"},"corpus:old")', context);
  assert.equal(all(saved).some(node => node.tag === "input"), false);
});
