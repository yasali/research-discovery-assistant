// Offline DOM controls only; availability fixtures never grant actual execution.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
class Element {
  constructor() { this.children = []; this.events = new Map(); this.value = ''; this.textContent = ''; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, handler) { this.events.set(name, handler); }
  setAttribute() {}
  reportValidity() { return true; }
  set innerHTML(value) { throw Error('Unsafe HTML'); }
}
const all = node => [node, ...node.children.flatMap(all)];
async function setup({ enabled = false, fail = false, saved = false, counts = [1, 2, 3] } = {}) {
  const ids = new Map();
  const el = id => { if (!ids.has(id)) ids.set(id, new Element()); return ids.get(id); };
  el('mode').value = 'fixed'; el('question').value = 'Compare evaluation';
  el('corpus').value = 'corpus:1'; el('worker-count').value = '3';
  for (const n of [1, 2, 3]) { const option = new Element(); option.value = String(n); el('worker-count').append(option); }
  const calls = [];
  const href = saved ? 'http://localhost/?run=task%3A1&run_mode=coordinate' : 'http://localhost/';
  const context = vm.createContext({
    document: { getElementById: el, createElement: () => new Element() },
    URL, window: { location: { href } }, history: { replaceState() {} },
    clearTimeout() {}, setTimeout() {},
    fetch: async (url, options) => {
      calls.push({ url, options });
      let data;
      if (url === '/api/modes') data = { default: 'fixed', single: { enabled: true } };
      else if (url === '/api/coordinate/availability') data = { enabled, worker_counts: counts };
      else if (url === '/api/corpora') data = { corpora: [{ corpus_id: 'corpus:1', topic: 'Fixture', papers: 1, abstracts: 1, full_texts: 1, date: '2026-11-09' }] };
      else if (url === '/api/coordinate/tasks') data = { task_id: 'task:1' };
      else if (url.endsWith('/trace')) data = { schema_version: 'coordinate-trace-v1' };
      else data = { request: { mode: 'coordinate', question: 'Compare evaluation' }, status: 'running',
        execution_active: false, checkpoint_available: true, worker_count: 3,
        workers: [{ worker_id: 'methods', status: 'completed' }, { worker_id: 'results', status: 'failed' }],
        provenance: { overlapping_passages: 1, overlapping_paper_versions: 1, repeated_tool_actions: 1 },
        usage: { model_calls: 2, tool_attempts: 1, input_tokens: 100, output_tokens: 20, unresolved: 0 }, limits: {} };
      const ok = !(fail && url === '/api/coordinate/availability');
      return { ok, json: async () => ok ? data : { error: 'read_failed' } };
    }
  });
  vm.runInContext(readFileSync(join(__dirname, '../../src/research_assistant/static/app.js'), 'utf8'), context);
  await new Promise(setImmediate);
  return { el, calls, context };
}
test('Fixed stays default; closed Coordinate is passive and explained', async () => {
  const { el, calls } = await setup();
  assert.equal(el('mode').value, 'fixed');
  assert.equal(el('coordinate-option').disabled, true);
  assert.match(el('mode-info').textContent, /Coordinate is unavailable/);
  assert.equal(calls.some(c => c.options?.method === 'POST'), false);
});
test('explicit Coordinate sends worker count to dedicated route without paper selections', async () => {
  const { el, calls } = await setup({ enabled: true });
  el('mode').value = 'coordinate'; el('mode').events.get('change')();
  assert.equal(el('worker-controls').hidden, false);
  await el('compare-button').events.get('click')();
  const posted = JSON.parse(calls.find(c => c.url === '/api/coordinate/tasks').options.body);
  assert.equal(posted.mode, 'coordinate'); assert.equal(posted.worker_count, 3);
  assert.equal('paper_ids' in posted, false);
  assert.match(el('run-mode').textContent, /Coordinate/);
  assert.equal(calls.some(c => c.url === '/api/tasks'), false);
});
test('failed Coordinate availability leaves Single availability independent', async () => {
  const { el } = await setup({ fail: true });
  assert.equal(el('coordinate-option').disabled, true);
  assert.equal(el('single-option').disabled, false);
  assert.equal(el('compare-button').disabled, false);
});
test('saved Coordinate URL uses passive dedicated status and shows honest coverage', async () => {
  const { el, calls } = await setup({ saved: true });
  assert(calls.some(c => c.url === '/api/coordinate/tasks/task%3A1'));
  assert.equal(calls.some(c => c.options?.method === 'POST'), false);
  const text = all(el('run-workers')).map(n => n.textContent).join(' ');
  assert.match(text, /methods: finished/); assert.match(text, /results: failed/);
  assert.match(text, /not independent confirmation/);
  assert.equal(el('resume-run').disabled, true);
});
test('trace, explicit recovery and cancellation keep the Coordinate route', async () => {
  const { el, calls } = await setup({ saved: true, enabled: true });
  await el('inspect-trace').events.get('click')();
  await el('resume-run').events.get('click')();
  await el('cancel-run').events.get('click')();
  for (const suffix of ['/trace', '/resume', '/cancel']) assert(calls.some(c => c.url === '/api/coordinate/tasks/task%3A1' + suffix));
  assert.equal(calls.some(c => c.url.startsWith('/api/tasks/')), false);
});

test('only proven worker counts are available for new public requests', async () => {
  const { el, calls } = await setup({ enabled: true, counts: [1, 2] });
  assert.equal(el('worker-count').value, '2');
  assert.equal(el('worker-count').children[2].disabled, true);
  assert.equal(el('worker-count').children[1].disabled, false);
  assert.match(el('mode-info').textContent, /1 or 2 evidence workers/);
  el('mode').value = 'coordinate'; el('mode').events.get('change')();
  await el('compare-button').events.get('click')();
  assert.equal(JSON.parse(calls.find(c => c.url === '/api/coordinate/tasks').options.body).worker_count, 2);
});
