"use strict";
const byId = (id) => document.getElementById(id);
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
const fullTextCount = (count) => `${count} ${count === 1 ? "full text" : "full texts"}`;
let collections = [];
let viewGeneration = 0;
let evidenceGeneration = 0;
let activeTaskId = null;
let runGeneration = 0;
let runBusy = false;
let pollTimer;
let singleEnabled = false;
let coordinateEnabled = false;
let coordinateWorkerCounts = [];
let activeRunMode = new URL(window.location.href).searchParams.get("run_mode") === "coordinate" ? "coordinate" : "fixed";
const taskPath = (id = activeTaskId, mode = activeRunMode) => `${mode === "coordinate" ? "/api/coordinate/tasks" : "/api/tasks"}/${encodeURIComponent(id)}`;
const modeAvailable = (mode) => mode === "coordinate" ? coordinateEnabled : mode === "single" ? singleEnabled : true;
const selectedPaperIds = new Set();
const paperSelectionControls = new Map();
function updatePaperSelection() {
  const fixed = byId("mode").value === "fixed";
  for (const [id, checkbox] of paperSelectionControls) {
    checkbox.checked = selectedPaperIds.has(id);
    checkbox.disabled = runBusy || !fixed || (!checkbox.checked && selectedPaperIds.size >= 5);
  }
  byId("selection-info").textContent = selectedPaperIds.size
    ? `${selectedPaperIds.size} of 5 papers selected for Fixed comparison.`
    : fixed ? "Select up to five search results, or compare the top keyword matches."
      : "Workers choose approved searches and reads within the task allowance.";
  byId("clear-selection").disabled = runBusy || selectedPaperIds.size === 0;
}
function clearPaperSelection(dropControls = false) {
  selectedPaperIds.clear();
  if (dropControls) paperSelectionControls.clear();
  updatePaperSelection();
}
const modeName = (mode) => mode === "coordinate" ? "Coordinate" : mode === "single" ? "Single agent" : "Fixed comparison";
async function loadModes() {
  try {
    const data = await jsonRequest("/api/modes");
    singleEnabled = data.single?.enabled === true;
    byId("single-option").disabled = !singleEnabled;
    byId("single-option").textContent = singleEnabled ? "Research assistant" : "Research assistant · unavailable";
    byId("mode-info").textContent = singleEnabled
      ? "Choose a fixed comparison or let a single agent choose approved searches and reads."
      : "Single agent is unavailable while its model execution checks remain unresolved. Saved runs can still be inspected. Fixed comparison remains available.";
  } catch (error) {
    singleEnabled = false;
    byId("single-option").disabled = true;
    byId("mode-info").textContent = "Cannot verify single-agent availability. Fixed comparison remains available; refresh the page to retry.";
  }
  try {
    const data = await jsonRequest("/api/coordinate/availability");
    coordinateWorkerCounts = Array.isArray(data.worker_counts)
      ? data.worker_counts.filter(n => [1, 2, 3].includes(n)) : [];
    coordinateEnabled = data.enabled === true && coordinateWorkerCounts.length > 0;
  } catch (error) { coordinateEnabled = false; coordinateWorkerCounts = []; }
  for (const option of Array.from(byId("worker-count").children)) {
    option.disabled = !coordinateWorkerCounts.includes(Number(option.value));
  }
  if (coordinateEnabled && !coordinateWorkerCounts.includes(Number(byId("worker-count").value))) {
    byId("worker-count").value = String(coordinateWorkerCounts.includes(2) ? 2 : coordinateWorkerCounts[0]);
  }
  byId("coordinate-option").disabled = !coordinateEnabled;
  byId("coordinate-option").textContent = coordinateEnabled ? "Research team" : "Research team · unavailable";
  byId("mode-info").textContent += coordinateEnabled
    ? ` Coordinate supports ${coordinateWorkerCounts.join(" or ")} evidence workers within one task allowance.`
    : " Coordinate is unavailable until its execution checks pass. Saved runs remain inspectable.";
  describeCollection();
}
async function jsonRequest(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "request_failed");
  return data;
}
function describeCollection() {
  updatePaperSelection();
  byId("worker-controls").hidden = byId("mode").value !== "coordinate";
  byId("worker-count").disabled = runBusy;
  const selected = collections.find((item) => item.corpus_id === byId("corpus").value);
  byId("collection-info").textContent = selected
    ? `${selected.papers} papers · ${selected.abstracts} abstracts · ${fullTextCount(selected.full_texts)} · ${selected.date}. Unreviewed development snapshot.`
    : "No local collection is ready yet.";
  byId("search-button").disabled = !selected;
  byId("compare-button").disabled = !selected || runBusy || !modeAvailable(byId("mode").value);
}
async function loadCollections() {
  try {
    collections = (await jsonRequest("/api/corpora")).corpora;
    collections.sort((a, b) => b.full_texts - a.full_texts || b.papers - a.papers || b.date.localeCompare(a.date));
    const select = byId("corpus");
    select.replaceChildren();
    for (const item of collections) {
      const option = element("option", `${item.topic} · ${item.papers} papers · ${fullTextCount(item.full_texts)}`);
      option.value = item.corpus_id;
      select.append(option);
    }
    if (!collections.length) {
      const option = element("option", "No frozen collections available");
      option.value = "";
      select.append(option);
    }
    describeCollection();
  } catch (error) {
    byId("status").textContent = `Cannot load collections: ${error.message}`;
    byId("search-button").disabled = true;
    byId("compare-button").disabled = true;
  }
}
function showPaper(hit, corpusId = byId("corpus").value, selectable = false) {
  const paper = hit.paper;
  const card = element("article", undefined, "card");
  card.append(element("div", `${paper.publication_date || "Date unknown"} · ${paper.article_type || "Type unknown"}`, "meta"));
  card.append(element("h3", paper.title));
  card.append(element("div", paper.authors.slice(0, 4).join(", ") || "Authors unavailable", "meta"));
  const badges = element("div", undefined, "badge-row");
  badges.append(element("span", "Metadata", "badge"));
  if (paper.abstract_available) badges.append(element("span", "Abstract available", "badge abstract"));
  const availability = { stored: "Full text stored", unavailable: "Full text unavailable", unusable: "Full text unusable" };
  badges.append(element("span", availability[paper.full_text_status], `badge ${paper.full_text_status === "stored" ? "full_text" : ""}`));
  card.append(badges, element("p", hit.reason, "reason"));
  const button = element("button", "Read sources", "secondary");
  button.type = "button";
  button.addEventListener("click", () => showEvidence(paper, corpusId));
  card.append(button);
  if (selectable) {
    const label = element("label", undefined, "check");
    const checkbox = element("input"); checkbox.type = "checkbox";
    checkbox.setAttribute("aria-label", `Select ${paper.title} for comparison`);
    label.append(checkbox, element("span", "Use in comparison"));
    paperSelectionControls.set(paper.paper_id, checkbox);
    checkbox.addEventListener("change", () => {
      if (!runBusy && byId("mode").value === "fixed" && corpusId === byId("corpus").value
        && paperSelectionControls.get(paper.paper_id) === checkbox) {
        if (checkbox.checked && selectedPaperIds.size < 5) selectedPaperIds.add(paper.paper_id);
        else selectedPaperIds.delete(paper.paper_id);
      }
      updatePaperSelection();
    });
    card.append(label);
    updatePaperSelection();
  }
  return card;
}
byId("search-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = byId("question").value.trim();
  const corpus_id = byId("corpus").value;
  if (!question || !corpus_id) {
    byId("status").textContent = "Enter a question and select a collection.";
    return;
  }
  const generation = ++viewGeneration;
  const start = byId("workspace-start"); if (start) start.hidden = true;
  clearPaperSelection(true);
  ++evidenceGeneration;
  byId("evidence").hidden = true;
  byId("papers").replaceChildren();
  byId("result-count").textContent = "";
  const filters = { full_text_only: byId("full-text").checked };
  if (byId("year-from").value) filters.year_from = Number(byId("year-from").value);
  if (byId("year-to").value) filters.year_to = Number(byId("year-to").value);
  byId("search-button").disabled = true;
  byId("status").textContent = "Searching the frozen collection…";
  try {
    const data = await jsonRequest("/api/search", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, corpus_id, filters })
    });
    if (generation !== viewGeneration) return;
    byId("papers").replaceChildren(...data.papers.map((hit) => showPaper(hit, corpus_id, true)));
    byId("result-count").textContent = `${data.papers.length} ${data.papers.length === 1 ? "result" : "results"}`;
    byId("status").textContent = data.papers.length
      ? "Ranked by keyword relevance. Inspect the available evidence before drawing conclusions."
      : "No matching papers in this collection and filter range.";
  } catch (error) {
    if (generation === viewGeneration) byId("status").textContent = `Search could not complete: ${error.message}`;
  } finally {
    if (generation === viewGeneration) describeCollection();
  }
});
async function showEvidence(paper, corpusId = byId("corpus").value) {
  const generation = ++evidenceGeneration;
  byId("evidence").hidden = false;
  byId("evidence-title").textContent = paper.title;
  byId("passages").replaceChildren();
  byId("evidence-status").textContent = "Verifying archived source bytes…";
  try {
    const url = `/api/papers/${encodeURIComponent(paper.paper_id)}/passages?corpus_id=${encodeURIComponent(corpusId)}`;
    const data = await jsonRequest(url);
    if (generation !== evidenceGeneration) return;
    const sourceIds = [...new Set(data.passages.map((item) => item.source_id))];
    const sources = await Promise.all(sourceIds.map((id) => jsonRequest(
      `/api/sources/${encodeURIComponent(id)}?corpus_id=${encodeURIComponent(corpusId)}`
    )));
    if (generation !== evidenceGeneration) return;
    for (const source of sources) {
      const attribution = element("article", undefined, "source");
      attribution.append(element("p", `${paper.authors.join(", ")} · ${paper.title}`, "meta"));
      const link = element("a", `${source.source_type.replace("_", " ")} source`, "source-link");
      if (/^https?:\/\//.test(source.origin_url)) link.href = source.origin_url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      attribution.append(link);
      attribution.append(element("p", `Licence: ${source.licence || "Not recorded"}. ${source.permission_evidence || "No reuse permission recorded."}`, "provenance"));
      if (source.source_type === "full_text") attribution.append(element("p", "Displayed as extracted BioC paragraphs; original bytes and paragraph offsets retained. Images and supplements are excluded.", "meta"));
      byId("passages").append(attribution);
    }
    for (const passage of data.passages) {
      const block = element("article", undefined, "passage");
      const location = passage.locator.kind === "paragraph"
        ? `${passage.locator.section} · paragraph ${passage.locator.paragraph_id}`
        : passage.locator.kind === "metadata"
          ? `Metadata field: ${passage.locator.field}`
          : `Page ${passage.locator.page} · span ${passage.locator.start}–${passage.locator.end}`;
      block.append(
        element("span", passage.source_type.replace("_", " "), `badge ${passage.source_type}`),
        element("p", location, "meta"), element("pre", passage.text),
        element("p", `Version ${passage.version_id} · Source ${passage.source_id} · Passage ${passage.passage_id} · SHA-256 ${passage.text_hash} · parser ${passage.parser_version}`, "provenance")
      );
      byId("passages").append(block);
    }
    byId("evidence-status").textContent = `Showing ${data.passages.length} archived passages. Source integrity checked; scientific support requires review.`;
  } catch (error) {
    if (generation !== evidenceGeneration) return;
    byId("evidence-status").textContent = `Source could not be verified: ${error.message}`;
  }
  if (generation === evidenceGeneration) byId("evidence").scrollIntoView({ behavior: "smooth", block: "start" });
}
byId("corpus").addEventListener("change", () => {
  clearPaperSelection(true);
  ++viewGeneration;
  ++evidenceGeneration;
  byId("papers").replaceChildren();
  byId("result-count").textContent = "";
  byId("evidence").hidden = true;
  byId("status").textContent = "Ask a question to search this collection.";
  const start = byId("workspace-start"); if (start) start.hidden = false;
  describeCollection();
});
byId("close-evidence").addEventListener("click", () => {
  ++evidenceGeneration;
  byId("evidence").hidden = true;
});
byId("search-button").disabled = true;
byId("compare-button").disabled = true;
loadCollections();
loadModes();
byId("mode").addEventListener("change", () => {
  if (byId("mode").value !== "fixed") clearPaperSelection();
  describeCollection();
});
byId("clear-selection").addEventListener("click", () => clearPaperSelection());

function currentRequest() {
  if (!byId("search-form").reportValidity()) return null;
  const filters = { full_text_only: byId("full-text").checked };
  if (byId("year-from").value) filters.year_from = Number(byId("year-from").value);
  if (byId("year-to").value) filters.year_to = Number(byId("year-to").value);
  const request = { question: byId("question").value.trim(), corpus_id: byId("corpus").value, filters, mode: byId("mode").value || "fixed" };
  if (request.mode === "fixed" && selectedPaperIds.size) request.paper_ids = [...selectedPaperIds];
  if (request.mode === "coordinate") request.worker_count = Number(byId("worker-count").value || "2");
  return request;
}
function locationText(locator) {
  if (locator.kind === "paragraph") return `${locator.section} · paragraph ${locator.paragraph_id}`;
  if (locator.kind === "metadata") return `Metadata field: ${locator.field}`;
  return `Page ${locator.page} · span ${locator.start}–${locator.end}`;
}
function savedReviews(report) {
  const panel = element("details", undefined, "run-details");
  panel.append(element("summary", "Saved reviews"));
  panel.append(element("p", "Review records are separate from the original report. Records may overlap or disagree; they are shown individually. Verifying a record does not authenticate its reviewer or establish scientific acceptance.", "hint"));
  const load = element("button", "Load saved reviews", "secondary");
  load.type = "button";
  const status = element("p", "", "hint");
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  const records = element("div");
  panel.append(load, status, records);
  load.addEventListener("click", async () => {
    load.disabled = true;
    records.replaceChildren();
    status.textContent = "Verifying saved review records…";
    try {
      const data = await jsonRequest(`/api/tasks/${encodeURIComponent(report.task_id)}/reviews`);
      status.textContent = data.records.length
        ? `${data.records.length} separate review ${data.records.length === 1 ? "record" : "records"} · ${data.total_material_claims} material claims in this report. Scientific acceptance has not been assessed.`
        : `No saved review records. ${data.total_material_claims} material claims; support and task success remain unmeasured.`;
      const claims = new Map(data.material_claims.map((item) => [item.claim_id, item]));
      for (const record of data.records) {
        const block = element("article", undefined, "source");
        const score = record.score;
        const basis = { human_source_review: "Attributed human review", software_fixture: "Software fixture only", unreviewed: "Unreviewed" };
        block.append(element("h4", basis[score.review_basis]));
        block.append(element("p", `${score.supported}/${score.audited} audited claims supported · ${score.audited}/${score.total_material_claims} claims audited · ${score.unaudited} unaudited.`, "review-note"));
        const task = score.task_success === null ? "Unmeasured" : score.task_success ? "Passed the supplied review" : "Failed the supplied review";
        block.append(element("p", `Task success: ${task}. Fabricated core failure recorded: ${score.fabricated_core_failure ? "yes" : "no"}.`, "hint"));
        for (const audit of record.audits) {
          const item = element("details", undefined, "run-details");
          const claim = claims.get(audit.claim_id);
          item.append(element("summary", `${audit.judgement.replaceAll("_", " ")} · ${claim ? claim.location : audit.claim_id}`));
          if (claim) item.append(element("p", claim.item.claim));
          item.append(element("p", `Reviewer: ${audit.reviewer} · reviewed ${audit.reviewed_at} · ${audit.purpose.replaceAll("_", " ")}`, "meta"));
          item.append(element("p", audit.source_basis));
          item.append(element("p", `Core claim: ${audit.is_core ? "yes" : "no"} · fabricated core: ${audit.fabricated_core ? "yes" : "no"} · ${audit.claim_id} · evidence ${audit.evidence_ids.join(", ")}`, "provenance"));
          block.append(item);
        }
        if (record.task_review) {
          const review = record.task_review;
          block.append(element("p", `Task reviewer: ${review.reviewer} · reviewed ${review.reviewed_at} · ${review.purpose.replaceAll("_", " ")}`, "meta"));
          block.append(element("p", review.basis));
        }
        block.append(element("p", `Scored ${record.scored_at} · review SHA-256 ${record.score_artifact_hash} · report SHA-256 ${record.report_hash}`, "provenance"));
        records.append(block);
      }
    } catch (error) {
      status.textContent = `Saved reviews could not be verified: ${error.message}. No review judgement is shown.`;
    } finally { load.disabled = false; }
  });
  return panel;
}
function renderReport(report, mode = activeRunMode, originMap = new Map()) {
  const container = byId("run-report");
  container.replaceChildren();
  const verification = report.citations.length ? "Cited passage and source integrity checked." : "No cited claims were produced.";
  container.append(element("p", `${verification} The original report records scientific support as unreviewed; inspect its claims and sources. Different populations, splits, metrics and denominators may make results incomparable.`, "review-note"));
  if (mode !== "coordinate") container.append(savedReviews(report));
  const labels = new Map(report.citations.map((item, index) => [item.passage_id, index + 1]));
  function claim(item) {
    const block = element("div", undefined, "claim");
    if (!item) {
      block.append(element("span", "Not supplied", "missing"));
      return block;
    }
    block.append(element("p", item.claim), element("span", item.level.replace("_", " "), `badge ${item.level}`));
    for (const key of item.evidence_ids) {
      const number = labels.get(key);
      const button = element("button", `E${number}`, "citation-ref");
      button.type = "button";
      button.setAttribute("aria-label", `Inspect evidence ${number}`);
      button.addEventListener("click", () => {
        const target = byId(`run-citation-${number}`);
        if (target) { target.open = true; target.scrollIntoView({ behavior: "smooth", block: "center" }); }
      });
      block.append(button);
    }
    for (const text of item.qualifiers) block.append(element("p", text, "qualifier"));
    if (item.uncertainty) block.append(element("p", `Uncertainty: ${item.uncertainty}`, "qualifier"));
    const workers = originMap.get(JSON.stringify(item));
    if (workers?.length) block.append(element("p", `Workers: ${workers.join(", ")}`, "hint"));
    return block;
  }
  if (report.comparison_rows.length) {
    container.append(element("h3", "Comparison dimensions"));
    const scroll = element("div", undefined, "table-scroll");
    scroll.tabIndex = 0;
    scroll.setAttribute("aria-label", "Comparison dimensions; scroll horizontally for all columns");
    const table = element("table");
    const header = element("tr");
    for (const text of ["Paper / version", "Method", "Dataset / population", "Evaluation split", "Metric", "Reported result", "Uncertainty", "Limitations", "Units", "Denominator"]) {
      const cell = element("th", text); cell.scope = "col"; header.append(cell);
    }
    const head = element("thead"); head.append(header); table.append(head);
    const body = element("tbody");
    for (const row of report.comparison_rows) {
      const tr = element("tr");
      const paper = report.papers.find((selected) => selected.paper.paper_id === row.paper_id)?.paper;
      const title = element("th", `${paper?.title || row.paper_id} · ${row.version_id}`); title.scope = "row"; tr.append(title);
      for (const key of ["method", "dataset_population", "evaluation_split", "metric", "reported_result", "uncertainty"]) {
        const cell = element("td"); cell.append(claim(row[key])); tr.append(cell);
      }
      const limitations = element("td");
      for (const item of row.limitations) limitations.append(claim(item));
      if (!row.limitations.length) limitations.append(element("span", "Not supplied", "missing"));
      tr.append(limitations, element("td", row.units || "Not supplied"), element("td", row.denominator || "Not supplied"));
      body.append(tr);
    }
    table.append(body); scroll.append(table); container.append(scroll);
  } else container.append(element("p", "No comparison rows were established from the supplied evidence.", "missing"));
  for (const [title, items] of [["Findings", report.findings], ["Disagreements", report.disagreements]]) {
    if (!items.length) continue;
    container.append(element("h3", title));
    for (const item of items) container.append(claim(item));
  }
  container.append(element("h3", "Gaps and limitations"));
  const gaps = element("ul", undefined, "gaps");
  for (const text of report.gaps) gaps.append(element("li", text));
  if (!report.gaps.length) gaps.append(element("li", "No additional gaps recorded."));
  container.append(gaps);
  const selected = element("details", undefined, "run-details");
  selected.append(element("summary", `${report.papers.length} retrieved papers · inspect source access`));
  selected.append(element("p", "At most five candidates supply comparison context. Source access does not mean every paper or passage was supplied to the model.", "hint"));
  for (const paper of report.papers) selected.append(showPaper(paper, report.corpus_id));
  container.append(selected, element("h3", `Exact cited evidence · ${report.citations.length} passages`));
  for (const [index, citation] of report.citations.entries()) {
    const block = element("details", undefined, "cited-passage");
    block.id = `run-citation-${index + 1}`;
    block.append(element("summary", `E${index + 1} · ${citation.source_type.replace("_", " ")} · ${locationText(citation.locator)}`));
    block.append(element("pre", citation.excerpt), element("p", `Paper ${citation.paper_id} · version ${citation.version_id} · SHA-256 ${citation.text_hash}`, "provenance"));
    const button = element("button", "Inspect source provenance", "secondary"); button.type = "button";
    const sourceInfo = element("p", "", "provenance");
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        const source = await jsonRequest(`/api/sources/${encodeURIComponent(citation.source_id)}?corpus_id=${encodeURIComponent(report.corpus_id)}`);
        sourceInfo.textContent = `Source ${source.source_id} · licence ${source.licence || "Not recorded"} · ${source.permission_evidence || "No reuse permission recorded"} · parser ${source.parser_version} · acquired ${source.acquired_at}`;
        if (source.origin_url && /^https?:\/\//.test(source.origin_url)) {
          const link = element("a", "Open original source"); link.href = source.origin_url;
          link.target = "_blank"; link.rel = "noopener noreferrer";
          sourceInfo.append(element("br"), link);
        }
      } catch (error) { sourceInfo.textContent = `Source could not be verified: ${error.message}`; }
      finally { button.disabled = false; }
    });
    block.append(button, sourceInfo); container.append(block);
  }
  const provenance = element("details", undefined, "run-details");
  provenance.append(element("summary", "Run provenance"), element("p", `Corpus date ${report.corpus_date} · task ${report.task_id} · trace ${report.trace_id} · manifest SHA-256 ${report.run_manifest_hash} · semantic review ${report.semantic_review}`, "provenance"));
  const inspect = element("button", "Inspect run manifest", "secondary"); inspect.type = "button";
  const details = element("pre", "", "provenance");
  inspect.addEventListener("click", async () => {
    inspect.disabled = true;
    try {
      details.textContent = JSON.stringify(await jsonRequest(`${taskPath(report.task_id, mode)}/trace`), null, 2);
    } catch (error) { details.textContent = `Cannot verify manifest: ${error.message}`; }
    finally { inspect.disabled = false; }
  });
  provenance.append(inspect, details);
  container.append(provenance);
}
async function refreshRun(taskId = activeTaskId, generation = runGeneration) {
  if (!taskId) return;
  clearTimeout(pollTimer);
  try {
    const data = await jsonRequest(taskPath(taskId));
    if (generation !== runGeneration) return;
    const runMode = data.run_mode || data.request.mode;
    activeRunMode = runMode;
    byId("comparison").hidden = false;
    byId("inspect-trace").hidden = false;
    byId("run-question").textContent = data.request.question;
    byId("run-mode").textContent = modeName(runMode);
    byId("run-badge").textContent = data.status.replaceAll("_", " ");
    const terminal = ["completed", "partial", "failed", "cancelled"].includes(data.status);
    runBusy = data.execution_active;
    byId("cancel-run").hidden = terminal;
    byId("resume-run").hidden = terminal || data.execution_active || !data.checkpoint_available;
    byId("resume-run").disabled = !modeAvailable(runMode);
    byId("resume-run").title = !modeAvailable(runMode) ? "This execution mode is currently unavailable." : "";
    byId("cancel-run").disabled = false;
    byId("run-usage").textContent = `${data.usage.tool_attempts}/${data.limits.max_tool_attempts} tool attempts · ${data.usage.model_calls}/${data.limits.max_model_calls} model calls · ${data.usage.input_tokens}/${data.limits.max_input_tokens} input tokens · ${data.usage.output_tokens}/${data.limits.max_output_tokens} output tokens · ${data.usage.unresolved} unresolved reservations`;
    const statusMessages = { queued: "Waiting to start…", running: "Retrieving evidence from the frozen collection…", waiting_for_tool: "Searching archived papers and passages…", synthesizing: "Your local model is comparing the supplied evidence…", completed: "Comparison ready. Inspect the evidence before drawing conclusions.", partial: "Partial result: the available evidence or capacity did not support a complete comparison.", failed: "This run failed. Verified diagnostics are shown when available.", cancelled: "Cancelled. Late model findings will not be published. Usage remains recorded." };
    byId("run-status").textContent = !terminal && !data.execution_active
      ? "Execution was interrupted. The original task and usage are retained; refreshing does not restart it."
      : (statusMessages[data.status] || data.status);
    if (data.error) byId("run-status").textContent += ` (${data.error})`;
    byId("export-run").hidden = !data.report;
    byId("export-bundle").hidden = !data.report;
    if (data.report) {
      byId("export-run").href = `${taskPath(taskId)}/export`;
      byId("export-bundle").href = `${taskPath(taskId)}/export?format=bundle`;
      const origins = new Map((data.claim_workers || []).map(item => [JSON.stringify(item.claim), item.workers]));
      renderReport(data.report, runMode, origins);
    } else byId("run-report").replaceChildren();
    const coverage = byId("run-workers");
    coverage.replaceChildren(); coverage.hidden = runMode !== "coordinate";
    if (runMode === "coordinate") {
      coverage.append(element("h3", `Worker coverage · ${data.worker_count}`));
      for (const worker of data.workers || []) coverage.append(element("p", `${worker.worker_id}: ${worker.status === "completed" ? "finished" : worker.status.replaceAll("_", " ")}`, "hint"));
      if (data.provenance) coverage.append(element("p", `${data.provenance.overlapping_passages} overlapping passage uses · ${data.provenance.overlapping_paper_versions} overlapping paper versions · ${data.provenance.repeated_tool_actions} repeated tool actions. Shared sources are not independent confirmation.`, "hint"));
    }
    if (data.retention && data.retention.status !== "retained") {
      byId("inspect-trace").hidden = true;
      byId("run-trace").hidden = true; byId("run-trace").textContent = "";
      byId("run-status").textContent = "Report artifacts are deleted or deletion is pending. The historical request and original accounting remain.";
    }
    if (typeof refreshPersonalRun === "function") refreshPersonalRun(taskId, generation, data);
    describeCollection();
    if (data.execution_active) pollTimer = setTimeout(() => refreshRun(taskId, generation), 1000);
  } catch (error) {
    if (generation !== runGeneration) return;
    byId("run-status").textContent = `Cannot read this run: ${error.message}. Use Refresh status to retry the read.`;
    byId("run-report").replaceChildren();
    byId("run-trace").hidden = true;
    byId("export-run").hidden = true;
    byId("export-bundle").hidden = true;
  }
}
byId("compare-button").addEventListener("click", async () => {
  const request = currentRequest();
  if (!request) return;
  if (!modeAvailable(request.mode)) {
    byId("comparison").hidden = false;
    byId("run-status").textContent = `${modeName(request.mode)} is currently unavailable. Choose Fixed comparison to start a new run.`;
    return;
  }
  const start = byId("workspace-start"); if (start) start.hidden = true;
  clearTimeout(pollTimer);
  const generation = ++runGeneration;
  activeTaskId = null; activeRunMode = request.mode;
  runBusy = true; describeCollection();
  byId("comparison").hidden = false;
  byId("run-question").textContent = request.question;
  byId("run-badge").textContent = "starting";
  byId("run-mode").textContent = modeName(request.mode);
  byId("run-status").textContent = `Creating a recorded ${modeName(request.mode).toLowerCase()}…`;
  byId("run-report").replaceChildren(); byId("run-usage").textContent = "";
  byId("run-trace").hidden = true; byId("run-trace").textContent = "";
  byId("inspect-trace").hidden = true;
  byId("export-run").hidden = true; byId("cancel-run").hidden = true;
  byId("export-bundle").hidden = true;
  byId("resume-run").hidden = true;
  try {
    const data = await jsonRequest(request.mode === "coordinate" ? "/api/coordinate/tasks" : "/api/tasks", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(request) });
    if (generation !== runGeneration) return;
    activeTaskId = data.task_id;
    const url = new URL(window.location.href); url.searchParams.set("run", activeTaskId);
    if (request.mode === "coordinate") url.searchParams.set("run_mode", "coordinate"); else url.searchParams.delete("run_mode");
    history.replaceState(null, "", url);
    await refreshRun(activeTaskId, generation);
  } catch (error) {
    if (generation !== runGeneration) return;
    runBusy = false; describeCollection();
    byId("run-status").textContent = `Comparison could not start: ${error.message}`;
  }
});
byId("cancel-run").addEventListener("click", async () => {
  if (!activeTaskId) return;
  byId("cancel-run").disabled = true;
  try {
    await jsonRequest(`${taskPath()}/cancel`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    await refreshRun();
  } catch (error) { byId("run-status").textContent = `Cancellation could not complete: ${error.message}`; byId("cancel-run").disabled = false; }
});
byId("refresh-run").addEventListener("click", () => refreshRun());
byId("inspect-trace").addEventListener("click", async () => {
  if (!activeTaskId) return;
  const key = activeTaskId;
  byId("inspect-trace").disabled = true;
  try {
    const trace = await jsonRequest(`${taskPath(key)}/trace`);
    if (key !== activeTaskId) return;
    byId("run-trace").textContent = JSON.stringify(trace, null, 2);
    byId("run-trace").hidden = false;
  } catch (error) {
    if (key === activeTaskId) {
      byId("run-trace").textContent = `Trace could not be verified: ${error.message}`;
      byId("run-trace").hidden = false;
    }
  } finally { byId("inspect-trace").disabled = false; }
});
byId("resume-run").addEventListener("click", async () => {
  if (!activeTaskId) return;
  byId("resume-run").disabled = true;
  try {
    await jsonRequest(`${taskPath()}/resume`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    await refreshRun();
  } catch (error) {
    byId("run-status").textContent = `Recovery could not start: ${error.message}. The original usage and deadline are retained.`;
    byId("resume-run").disabled = false;
  }
});
const savedRun = new URL(window.location.href).searchParams.get("run");
if (savedRun && savedRun.length <= 256) {
  const start = byId("workspace-start"); if (start) start.hidden = true;
  activeTaskId = savedRun; refreshRun();
}
