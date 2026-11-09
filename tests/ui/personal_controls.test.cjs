// Offline DOM fixtures verify explicit controls; they grant no source/model qualification.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
class Element {
  constructor() { this.children = []; this.events = new Map(); this.value = ''; this.textContent = ''; this.dataset = {}; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, handler) { this.events.set(name, handler); }
  setAttribute(name, value) { this[name] = value; }
  reportValidity() { return true; }
  scrollIntoView() {}
  set innerHTML(value) { throw Error('Unsafe HTML'); }
}
const all = node => [node, ...node.children.flatMap(all)];
const text = node => all(node).map(n => n.textContent).join(' ');
const refs = [
  { preference_id: 'pref:topic', version: 1, preference: { kind: 'topic', value: 'Saved exact question' } },
  { preference_id: 'pref:dates', version: 1, preference: { kind: 'publication_dates', year_from: 2010, year_to: 2025 } },
  { preference_id: 'pref:text', version: 1, preference: { kind: 'full_text_only', value: true } },
  { preference_id: 'pref:style', version: 1, preference: { kind: 'presentation', value: 'concise' } }
];
async function setup({ deleted = false } = {}) {
  const ids = new Map(); const calls = [];
  const el = id => { if (!ids.has(id)) ids.set(id, new Element()); return ids.get(id); };
  el('mode').value = 'fixed'; el('corpus').value = 'corpus:1'; el('worker-count').value = '2';
  el('preference-kind').value = 'topic'; el('draft-presentation').value = 'standard'; el('view-presentation').value = 'standard';
  let records = structuredClone(refs);
  const claim = { claim_id: 'claim:1', report_hash: 'b'.repeat(64), location: 'findings/0', item: { claim: 'Original conditioned finding', evidence_ids: ['passage:1'], level: 'full_text', qualifiers: ['only the supplied split'], uncertainty: 'not supplied' } };
  const context = vm.createContext({
    document: { getElementById: el, createElement: () => new Element() },
    URL, window: { location: { href: 'http://localhost/' } }, history: { replaceState() {} },
    clearTimeout() {}, setTimeout() {},
    fetch: async (url, options) => {
      calls.push({ url, options });
      const body = options?.body ? JSON.parse(options.body) : null;
      let data = {};
      if (url === '/api/corpora') data = { corpora: [{ corpus_id: 'corpus:1', topic: 'Fixture', papers: 1, abstracts: 1, full_texts: 1, date: '2026-11-09' }] };
      else if (url === '/api/modes') data = { default: 'fixed', single: { enabled: false } };
      else if (url === '/api/coordinate/availability') data = { enabled: false };
      else if (url === '/api/personal/preferences' && !body) data = { preferences: records, storage_present: true };
      else if (url === '/api/personal/preferences' && body) data = { preference_id: 'pref:new', version: 1, preference: body.preference };
      else if (url === '/api/personal/preferences/purge') { records = []; data = { deleted: 4 }; }
      else if (url === '/api/personal/preview') data = { request: { question: body.explicit.question || 'Saved exact question', corpus_id: body.corpus_id, mode: body.mode, filters: { year_from: body.explicit.filters?.year_from ?? null, year_to: 2025, full_text_only: body.explicit.filters?.full_text_only ?? true } }, presentation: 'concise', applied: [{ field: 'question', value: 'Saved exact question', preference_id: 'pref:topic', version: 1 }], explicit: [], preview_hash: 'a'.repeat(64) };
      else if (url === '/api/personal/tasks') data = { task_id: 'task:1', status: 'queued' };
      else if (url.endsWith('/context')) data = { context: { presentation: 'concise', selected: [], applied: [] }, retained_data: 'The historical request and reservations remain.' };
      else if (url.endsWith('/retention')) data = { retention: { status: deleted ? 'deleted' : 'retained', root_hash: 'c'.repeat(64), protections: [] }, retained_data: 'The historical request and reservations remain.' };
      else if (url.endsWith('/claims')) data = { claims: [claim] };
      else if (url === '/api/personal/feedback' && !body) data = { feedback: [] };
      else if (url === '/api/personal/feedback' && body) data = { feedback_id: 'feedback:1', request: body, review_status: 'unreviewed', verification_status: 'unverified' };
      else if (url.endsWith('/exports') && body) data = { export_id: 'export:1' };
      else if (url.startsWith('/api/tasks/') || url.startsWith('/api/coordinate/tasks/')) data = {
        request: { mode: deleted ? 'single' : 'fixed', question: 'Original question' }, run_mode: deleted ? 'coordinate' : 'fixed', status: 'partial', execution_active: false, checkpoint_available: false, report: null,
        retention: deleted ? { status: 'deleted' } : null, usage: { tool_attempts: 1, model_calls: 0, input_tokens: 0, output_tokens: 0, unresolved: 0 }, limits: { max_tool_attempts: 12, max_model_calls: 10, max_input_tokens: 20000, max_output_tokens: 4000 }
      };
      return { ok: true, json: async () => data };
    }
  });
  for (const file of ['app.js', 'personal.js']) vm.runInContext(readFileSync(join(__dirname, '../../src/research_assistant/static', file), 'utf8'), context);
  await new Promise(setImmediate);
  return { el, calls, context, claim };
}
function select(el, id) {
  const checkbox = all(el('preference-list')).find(n => n.type === 'checkbox' && n.value === id);
  assert(checkbox); checkbox.checked = true; checkbox.events.get('change')();
}
test('opening controls only reads; selecting defaults does not save or run', async () => {
  const { el, calls } = await setup();
  select(el, 'pref:topic');
  assert.equal(calls.some(c => c.options?.method === 'POST'), false);
  assert.equal(el('mode').value, 'fixed');
});
test('explicit null and false are retained in sparse preview and a reviewed preview is required to run', async () => {
  const { el, calls } = await setup();
  for (const id of ['pref:topic', 'pref:dates', 'pref:text']) select(el, id);
  el('override-year-from').checked = true; el('year-from').value = '';
  el('override-full-text').checked = true; el('full-text').checked = false;
  await el('personal-preview').events.get('click')();
  const draft = JSON.parse(calls.find(c => c.url === '/api/personal/preview').options.body);
  assert.equal(Object.hasOwn(draft.explicit, 'question'), false);
  assert.equal(draft.explicit.filters.year_from, null);
  assert.equal(draft.explicit.filters.full_text_only, false);
  assert.match(text(el('personal-preview-values')), /Saved exact question/);
  assert.match(text(el('personal-preview-values')), /pref:topic/);
  el('question').value = 'Changed after preview'; el('question').events.get('input')();
  await el('personal-run').events.get('click')();
  assert.equal(calls.some(c => c.url === '/api/personal/tasks'), false);
});
test('save sends exact displayed value only after explicit click', async () => {
  const { el, calls } = await setup();
  el('pref-topic').value = 'Exact saved topic';
  assert.equal(calls.some(c => c.url === '/api/personal/preferences' && c.options), false);
  await el('preference-save').events.get('click')();
  const value = JSON.parse(calls.find(c => c.url === '/api/personal/preferences' && c.options).options.body);
  assert.deepEqual(value, { preference: { kind: 'topic', value: 'Exact saved topic' } });
  assert.equal(Object.hasOwn(value, 'owner_id'), false);
});
test('purge invalidates selected defaults and any prior preview', async () => {
  const { el, calls } = await setup();
  select(el, 'pref:topic'); await el('personal-preview').events.get('click')();
  await el('preference-purge').events.get('click')();
  await el('personal-run').events.get('click')();
  assert.equal(calls.some(c => c.url === '/api/personal/tasks'), false);
  assert.match(el('personal-status').textContent, /preview|Preview/);
});
test('concise presentation keeps all claim qualifiers, uncertainty, citations, units and denominators', async () => {
  const { el, context, calls, claim } = await setup();
  const report = { task_id: 'task:1', corpus_id: 'corpus:1', trace_id: 'trace:1', status: 'partial', completeness: 'partial', papers: [], findings: [claim.item], disagreements: [], gaps: ['Missing full context'], citations: [{ passage_id: 'passage:1', paper_id: 'paper:1', version_id: 'v1', source_id: 'source:1', source_type: 'full_text', locator: { kind: 'paragraph', section: 'Methods', paragraph_id: 'p1' }, excerpt: 'Exact source', text_hash: 'a'.repeat(64) }], comparison_rows: [{ paper_id: 'paper:1', version_id: 'v1', reported_result: claim.item, limitations: [], units: 'percent', denominator: '20 held-out cases' }], corpus_date: '2026-11-09', run_manifest_hash: 'a'.repeat(64), semantic_review: 'unreviewed' };
  context.reportFixture = report;
  vm.runInContext('renderReport(reportFixture);', context);
  const before = text(el('run-report'));
  el('view-presentation').value = 'concise'; el('view-presentation').events.get('change')();
  assert.equal(text(el('run-report')), before);
  for (const phrase of ['only the supplied split', 'not supplied', 'Exact source', 'percent', '20 held-out cases']) assert.match(before, new RegExp(phrase));
  assert.match(el('run-report').className, /concise/);
  assert.equal(calls.some(c => c.options?.method === 'POST'), false);
});
test('feedback is explicit, source-bound and reuses one key for identical retries', async () => {
  const { el, calls, context } = await setup();
  vm.runInContext('activeTaskId = "task:1";', context);
  await el('personal-load-claims').events.get('click')();
  el('personal-feedback-note').value = 'Check the supplied conditional finding';
  await el('personal-feedback-send').events.get('click')();
  await el('personal-feedback-send').events.get('click')();
  const posts = calls.filter(c => c.url === '/api/personal/feedback' && c.options).map(c => JSON.parse(c.options.body));
  assert.equal(posts.length, 2); assert.deepEqual(posts[0], posts[1]);
  assert.deepEqual(posts[0].source_passage_ids, ['passage:1']);
  assert.equal(posts[0].claim_id, 'claim:1'); assert.equal(Object.hasOwn(posts[0], 'owner_id'), false);
  assert.match(el('personal-feedback-status').textContent, /unreviewed|unverified/);
});
test('deleted Coordinate metadata never changes saved action routing to Single', async () => {
  const { el, calls, context } = await setup({ deleted: true });
  vm.runInContext('activeTaskId = "task:1"; activeRunMode = "coordinate";', context);
  await el('refresh-run').events.get('click')();
  await el('refresh-run').events.get('click')();
  assert.equal(calls.some(c => c.url === '/api/tasks/task%3A1'), false);
  assert.match(el('run-mode').textContent, /Coordinate/);
  assert.equal(el('inspect-trace').hidden, true);
});

test('explicit run uses the exact preview envelope and saved versions without saving defaults', async () => {
  const { el, calls } = await setup();
  select(el, 'pref:topic');
  await el('personal-preview').events.get('click')();
  await el('personal-run').events.get('click')();
  const previews = calls.filter(c => c.url === '/api/personal/preview').map(c => JSON.parse(c.options.body));
  const run = JSON.parse(calls.find(c => c.url === '/api/personal/tasks').options.body);
  assert.deepEqual(run.draft, previews[0]);
  assert.equal(run.preview_hash, 'a'.repeat(64));
  assert.deepEqual(run.draft.selected, [{ preference_id: 'pref:topic', version: 1 }]);
  assert.equal(calls.some(c => c.url === '/api/personal/preferences' && c.options), false);
});

test('review records an explicit outcome and original source basis without owner or scientific grants', async () => {
  const { el, calls, context } = await setup();
  context.feedbackFixture = { feedback: { feedback_id: 'feedback:1', claim_location: 'findings/0', request: { task_id: 'task:1', report_hash: 'b'.repeat(64), note: 'Original note', source_passage_ids: ['passage:1'] }, sources: [] }, reviews: [], drafts: [] };
  vm.runInContext('activeTaskId = "task:1"; renderPersonalFeedback(feedbackFixture);', context);
  const card = el('personal-feedback-history').children[0];
  const note = all(card).find(n => n['aria-label'] === 'Explicit review note');
  note.value = 'Explicit development review';
  const outcome = all(card).find(n => n.children.some(c => c.value === 'accepted_for_development'));
  outcome.value = 'accepted_for_development';
  await all(card).find(n => n.textContent === 'Record explicit local review').events.get('click')();
  const post = calls.find(c => c.url === '/api/personal/feedback/feedback%3A1/reviews');
  assert.deepEqual(JSON.parse(post.options.body), { expected_version: 0, outcome: 'accepted_for_development', source_passage_ids: ['passage:1'], note: 'Explicit development review' });
  assert.equal(calls.some(c => c.url.endsWith('/regression-drafts') && c.options), false);
});

test('development draft and export require their own clicks with exact observed versions', async () => {
  const { el, calls, context } = await setup();
  const feedback = { feedback_id: 'feedback:1', claim_location: 'findings/0', request: { task_id: 'task:1', report_hash: 'b'.repeat(64), note: 'Original note', source_passage_ids: ['passage:1'] }, sources: [] };
  const review = { version: 1, reviewer_id: 'local-user', created_at: '2026-11-09', request: { outcome: 'accepted_for_development', note: 'Development only' } };
  context.feedbackFixture = { feedback, reviews: [review], drafts: [{ draft_id: 'regression:1', version: 1, review_version: 1, request: { expected_behavior: 'Previous development behavior' } }] };
  vm.runInContext('activeTaskId = "task:1"; renderPersonalFeedback(feedbackFixture);', context);
  let card = el('personal-feedback-history').children[0];
  all(card).find(n => n['aria-label'] === 'Proposed development regression behavior').value = 'New exact development behavior';
  await all(card).find(n => n.textContent === 'Create unapproved development draft v2').events.get('click')();
  const post = calls.find(c => c.url === '/api/personal/feedback/feedback%3A1/regression-drafts');
  assert.deepEqual(JSON.parse(post.options.body), { expected_review_version: 1, expected_version: 1, expected_behavior: 'New exact development behavior' });
  assert.equal(calls.some(c => c.url.endsWith('/exports') && c.options), false);
  vm.runInContext('renderPersonalFeedback(feedbackFixture);', context);
  card = el('personal-feedback-history').children.find(n => n.className === 'feedback-record');
  await all(card).find(n => n.textContent === 'Create export of draft v1').events.get('click')();
  const exported = calls.find(c => c.url === '/api/personal/regression-drafts/regression%3A1/exports');
  assert.deepEqual(JSON.parse(exported.options.body), { version: 1 });
  assert.match(text(card), /unapproved|unverified|development/i);
});

test('invalid date editor input cannot be silently saved as a cleared year', async () => {
  const { el, calls } = await setup();
  el('preference-kind').value = 'publication_dates';
  el('pref-year-from').value = ''; el('pref-year-from').reportValidity = () => false;
  await el('preference-save').events.get('click')();
  assert.equal(calls.some(c => c.url === '/api/personal/preferences' && c.options), false);
});

test('invalid explicit date input cannot become a null override in preview', async () => {
  const { el, calls } = await setup();
  select(el, 'pref:topic');
  el('override-year-from').checked = true;
  el('year-from').value = ''; el('year-from').reportValidity = () => false;
  await el('personal-preview').events.get('click')();
  assert.equal(calls.some(c => c.url === '/api/personal/preview'), false);
});
