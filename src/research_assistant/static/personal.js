"use strict";
// Separate, explicit personal controls. No localStorage, inferred memory or model dispatch here.
let personalPreferences = [];
const selectedPreferences = new Set();
let preferenceEdit = null;
let personalPreview = null;
let personalPreviewDraft = null;
let personalClaimRecords = [];
const personalSourceChoices = new Map();
let feedbackPending = null;
let feedbackSequence = 0;
let retentionTask = null;
let presentationOverrideTask = null;
let personalViewedTaskId = null;
const personalPost = (url, body) => jsonRequest(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
function personalMessage(error) {
  const messages = {
    personal_stale: "A saved value or review changed. Refresh it and preview again.",
    personal_preview_changed: "The request changed. Inspect a fresh preview before running.",
    personal_invalid_request: "Check the values, including empty fields and surrounding whitespace.",
    personal_question_required: "Enter a question or select a saved topic for the preview.",
    personal_kind_exists: "A value of this type is already saved. Edit that value explicitly.",
    personal_review_required: "The latest review must accept this exact draft for development.",
    personal_idempotency_conflict: "This feedback key already belongs to different content.",
    report_retention_protected: "These artifacts are active or protected and cannot be deleted.",
    report_artifacts_deleted: "These report artifacts are deleted or deletion is pending.",
    workspace_busy: "Another research task is running. Wait for it to finish or cancel it.",
    single_mode_not_ready: "Single agent execution is currently unavailable.",
    coordinate_mode_not_ready: "Coordinate execution is currently unavailable.",
  };
  return messages[error.message] || "The saved data or action could not be verified. Refresh and inspect the values before retrying.";
}
function invalidatePersonalPreview() {
  personalPreview = null; personalPreviewDraft = null;
  byId("personal-run").disabled = true;
  byId("personal-preview-values").hidden = true;
}
function preferenceText(value) {
  if (value.kind === "publication_dates") return `From: ${value.year_from ?? "Any (cleared)"}; to: ${value.year_to ?? "Any (cleared)"}`;
  if (value.kind === "full_text_only") return `Stored full text only: ${value.value ? "true" : "false"}`;
  return value.value;
}
const preferenceNames = { topic: "Topic", publication_dates: "Publication dates", full_text_only: "Full-text filter", presentation: "Presentation" };
function showPreferenceEditor() {
  const kind = byId("preference-kind").value || "topic";
  for (const [id, visible] of [["pref-topic-fields", "topic"], ["pref-date-fields", "publication_dates"], ["pref-text-fields", "full_text_only"], ["pref-style-fields", "presentation"]]) byId(id).hidden = kind !== visible;
  byId("preference-kind").disabled = preferenceEdit !== null;
  byId("preference-save").textContent = preferenceEdit ? `Save displayed edit · version ${preferenceEdit.version}` : "Save displayed value";
  byId("preference-cancel-edit").hidden = !preferenceEdit;
}
function editPreference(record) {
  preferenceEdit = record; byId("preference-kind").value = record.preference.kind;
  const value = record.preference;
  if (value.kind === "topic") byId("pref-topic").value = value.value;
  else if (value.kind === "publication_dates") { byId("pref-year-from").value = value.year_from ?? ""; byId("pref-year-to").value = value.year_to ?? ""; }
  else if (value.kind === "full_text_only") byId("pref-full-text").checked = value.value;
  else byId("pref-presentation").value = value.value;
  showPreferenceEditor();
}
async function loadPersonalPreferences() {
  try {
    const data = await jsonRequest("/api/personal/preferences");
    personalPreferences = data.preferences || [];
    const available = new Set(personalPreferences.map(p => p.preference_id));
    for (const id of selectedPreferences) if (!available.has(id)) selectedPreferences.delete(id);
    invalidatePersonalPreview();
    byId("preference-list").replaceChildren();
    if (!personalPreferences.length) byId("preference-list").append(element("p", "No saved preferences. Nothing is inferred from your searches or reports.", "hint"));
    for (const record of personalPreferences) {
      const card = element("article", undefined, "preference-record");
      const check = element("input"); check.type = "checkbox"; check.value = record.preference_id; check.checked = selectedPreferences.has(record.preference_id);
      const label = element("label", undefined, "check"); label.append(check, element("span", `Apply ${preferenceNames[record.preference.kind]} · v${record.version}`));
      check.addEventListener("change", () => { if (check.checked) selectedPreferences.add(record.preference_id); else selectedPreferences.delete(record.preference_id); invalidatePersonalPreview(); });
      const edit = element("button", "Edit exact value", "secondary"); edit.type = "button"; edit.addEventListener("click", () => editPreference(record));
      const remove = element("button", "Delete saved value", "secondary"); remove.type = "button";
      remove.addEventListener("click", async () => {
        remove.disabled = true;
        try { await personalPost(`/api/personal/preferences/${encodeURIComponent(record.preference_id)}/delete`, { expected_version: record.version }); selectedPreferences.delete(record.preference_id); await loadPersonalPreferences(); byId("personal-status").textContent = "Saved default deleted. Historical requests, reports and feedback remain separate."; }
        catch (error) { byId("personal-status").textContent = personalMessage(error); }
        finally { remove.disabled = false; }
      });
      const actions = element("div", undefined, "personal-actions"); actions.append(edit, remove);
      card.append(label, element("pre", preferenceText(record.preference), "preset-value"), element("p", record.preference_id, "provenance"), actions);
      byId("preference-list").append(card);
    }
  } catch (error) { byId("personal-status").textContent = personalMessage(error); }
}
function exactEditorValue() {
  const kind = byId("preference-kind").value || "topic";
  if (kind === "publication_dates") return { kind, year_from: byId("pref-year-from").value === "" ? null : Number(byId("pref-year-from").value), year_to: byId("pref-year-to").value === "" ? null : Number(byId("pref-year-to").value) };
  if (kind === "full_text_only") return { kind, value: Boolean(byId("pref-full-text").checked) };
  return { kind, value: kind === "topic" ? byId("pref-topic").value : byId("pref-presentation").value || "standard" };
}
byId("preference-kind").addEventListener("change", showPreferenceEditor);
byId("preference-cancel-edit").addEventListener("click", () => { preferenceEdit = null; showPreferenceEditor(); });
byId("preference-refresh").addEventListener("click", loadPersonalPreferences);
byId("preference-save").addEventListener("click", async () => {
  byId("preference-save").disabled = true;
  try {
    const kind = byId("preference-kind").value || "topic";
    const fields = kind === "publication_dates" ? ["pref-year-from", "pref-year-to"] : kind === "topic" ? ["pref-topic"] : [];
    if (fields.some(id => !byId(id).reportValidity())) return;
    const preference = exactEditorValue();
    const edit = preferenceEdit;
    await personalPost(edit ? `/api/personal/preferences/${encodeURIComponent(edit.preference_id)}/edit` : "/api/personal/preferences", edit ? { preference, expected_version: edit.version } : { preference });
    preferenceEdit = null; showPreferenceEditor(); await loadPersonalPreferences();
    byId("personal-status").textContent = "The displayed exact value was saved. Select it and inspect a new preview before use.";
  } catch (error) { byId("personal-status").textContent = personalMessage(error); }
  finally { byId("preference-save").disabled = false; }
});
byId("preference-purge").addEventListener("click", async () => {
  byId("preference-purge").disabled = true;
  try { await personalPost("/api/personal/preferences/purge", {}); selectedPreferences.clear(); preferenceEdit = null; showPreferenceEditor(); await loadPersonalPreferences(); byId("personal-status").textContent = "Saved defaults purged. Historical requests, reports, feedback and prior exports remain separate."; }
  catch (error) { byId("personal-status").textContent = personalMessage(error); }
  finally { byId("preference-purge").disabled = false; }
});
function currentPersonalDraft() {
  const mode = byId("mode").value || "fixed";
  const explicit = {}; const filters = {};
  if (byId("override-question").checked) explicit.question = byId("question").value;
  if (byId("override-year-from").checked) filters.year_from = byId("year-from").value === "" ? null : Number(byId("year-from").value);
  if (byId("override-year-to").checked) filters.year_to = byId("year-to").value === "" ? null : Number(byId("year-to").value);
  if (byId("override-full-text").checked) filters.full_text_only = Boolean(byId("full-text").checked);
  if (Object.keys(filters).length) explicit.filters = filters;
  if (byId("override-presentation").checked) explicit.presentation = byId("draft-presentation").value || "standard";
  const draft = { mode, corpus_id: byId("corpus").value, selected: personalPreferences.filter(p => selectedPreferences.has(p.preference_id)).map(p => ({ preference_id: p.preference_id, version: p.version })), explicit };
  if (mode === "fixed" && selectedPaperIds.size) draft.paper_ids = [...selectedPaperIds];
  if (mode === "coordinate") draft.worker_count = Number(byId("worker-count").value || "2");
  return draft;
}
for (const [id, override] of [["question", "override-question"], ["year-from", "override-year-from"], ["year-to", "override-year-to"], ["full-text", "override-full-text"], ["draft-presentation", "override-presentation"]]) {
  byId(id).addEventListener("input", () => { byId(override).checked = true; invalidatePersonalPreview(); });
  byId(override).addEventListener("change", invalidatePersonalPreview);
}
for (const id of ["mode", "corpus", "worker-count"]) byId(id).addEventListener("input", invalidatePersonalPreview);
function renderPersonalPreview(preview) {
  const panel = byId("personal-preview-values"); panel.replaceChildren(); panel.hidden = false;
  const r = preview.request;
  for (const [name, value] of [["Exact question", r.question], ["Collection", r.corpus_id], ["Mode", modeName(r.mode)], ["From year", r.filters.year_from ?? "Any (cleared)"], ["To year", r.filters.year_to ?? "Any (cleared)"], ["Stored full text only", String(r.filters.full_text_only)], ["Presentation only", preview.presentation]]) panel.append(element("p", `${name}: ${value}`));
  if (r.paper_ids?.length) panel.append(element("p", `Explicit papers: ${r.paper_ids.join(", ")}`));
  if (r.worker_count) panel.append(element("p", `Workers: ${r.worker_count}, sharing one task allowance`));
  for (const item of preview.applied || []) panel.append(element("p", `${item.field}: ${JSON.stringify(item.value)} ← saved ${item.preference_id} v${item.version}`, "provenance"));
  for (const item of preview.explicit || []) panel.append(element("p", `${item.field}: ${JSON.stringify(item.value)} ← your explicit override`, "provenance"));
}
byId("personal-preview").addEventListener("click", async () => {
  invalidatePersonalPreview();
  const fields = [["override-question", "question"], ["override-year-from", "year-from"], ["override-year-to", "year-to"]];
  if (!byId("corpus").reportValidity() || fields.some(([override, id]) => byId(override).checked && !byId(id).reportValidity())) return;
  byId("personal-preview").disabled = true;
  const draft = currentPersonalDraft(); const key = JSON.stringify(draft);
  try {
    const preview = await personalPost("/api/personal/preview", draft);
    if (key !== JSON.stringify(currentPersonalDraft())) { byId("personal-status").textContent = "The draft changed during preview. Inspect a fresh preview."; return; }
    personalPreview = preview; personalPreviewDraft = draft; renderPersonalPreview(preview);
    byId("personal-run").disabled = runBusy || !modeAvailable(draft.mode);
    byId("personal-status").textContent = modeAvailable(draft.mode) ? "Inspect the exact values and their origins, then run this preview explicitly." : "Preview only: this research mode is currently unavailable.";
  } catch (error) { byId("personal-status").textContent = personalMessage(error); }
  finally { byId("personal-preview").disabled = false; }
});
byId("personal-run").addEventListener("click", async () => {
  const draft = currentPersonalDraft();
  if (!personalPreview || JSON.stringify(draft) !== JSON.stringify(personalPreviewDraft)) { invalidatePersonalPreview(); byId("personal-status").textContent = "Inspect a fresh preview before running."; return; }
  if (runBusy || !modeAvailable(draft.mode)) { byId("personal-status").textContent = "Wait for the current task and choose an available research mode."; return; }
  const preview = personalPreview; invalidatePersonalPreview();
  clearTimeout(pollTimer); const generation = ++runGeneration;
  activeTaskId = null; activeRunMode = draft.mode; runBusy = true; describeCollection();
  byId("comparison").hidden = false; byId("run-report").replaceChildren(); byId("run-trace").hidden = true;
  byId("run-status").textContent = "Creating the exact previewed research task…";
  try {
    const data = await personalPost("/api/personal/tasks", { draft, preview_hash: preview.preview_hash });
    if (generation !== runGeneration) return;
    activeTaskId = data.task_id;
    const url = new URL(window.location.href); url.searchParams.set("run", activeTaskId);
    if (draft.mode === "coordinate") url.searchParams.set("run_mode", "coordinate"); else url.searchParams.delete("run_mode");
    history.replaceState(null, "", url); await refreshRun(activeTaskId, generation);
  } catch (error) { if (generation === runGeneration) { runBusy = false; describeCollection(); byId("personal-status").textContent = personalMessage(error); byId("run-status").textContent = "The previewed task could not start."; } }
});
function setPersonalPresentation(value) {
  byId("run-report").className = value === "concise" ? "presentation-concise" : "";
  byId("view-presentation").value = value;
}
byId("view-presentation").addEventListener("change", () => { presentationOverrideTask = activeTaskId; setPersonalPresentation(byId("view-presentation").value || "standard"); });
async function refreshPersonalRun(taskId, generation, status) {
  byId("run-personal").hidden = false;
  if (personalViewedTaskId !== taskId) { personalViewedTaskId = taskId; retentionTask = null; byId("personal-delete-artifacts").hidden = true; byId("personal-feedback-claim").replaceChildren(); personalClaimRecords = []; personalSourceChoices.clear(); feedbackPending = null; byId("personal-feedback-history").replaceChildren(); byId("personal-feedback-sources").replaceChildren(); byId("personal-feedback-note").value = ""; byId("personal-feedback-send").disabled = true; }
  try {
    const [context, retained] = await Promise.all([jsonRequest(`/api/personal/tasks/${encodeURIComponent(taskId)}/context`), jsonRequest(`/api/personal/tasks/${encodeURIComponent(taskId)}/retention`)]);
    if (taskId !== activeTaskId || generation !== runGeneration) return;
    retentionTask = { taskId, value: retained.retention };
    if (presentationOverrideTask !== taskId) setPersonalPresentation(context.context?.presentation || "standard");
    byId("personal-context").textContent = context.context ? `Historical applied context: ${context.context.selected.length} explicitly selected saved values. Presentation: ${context.context.presentation}. The original request is retained separately.` : "This historical request is retained separately from current saved defaults. Deleting a preference does not rewrite it.";
    byId("personal-retention-notice").textContent = retained.retained_data || "Historical requests and original accounting remain separate from report-artifact deletion.";
    const value = retained.retention;
    const terminal = ["completed", "partial", "failed", "cancelled"].includes(status.status);
    byId("personal-delete-artifacts").hidden = !value || value.status === "deleted" || value.protections.length > 0 || !terminal || status.execution_active;
    byId("personal-delete-artifacts").textContent = value?.status === "deletion_pending" ? "Retry interrupted artifact deletion" : "Delete this report's eligible artifacts";
    byId("personal-retention-status").textContent = !value ? "Protected by default: no user-report deletion eligibility was recorded." : value.protections.length ? "Protected by linked evidence or development records." : value.status.replaceAll("_", " ");
  } catch (error) { if (taskId === activeTaskId && generation === runGeneration) { byId("personal-delete-artifacts").hidden = true; byId("personal-context").textContent = personalMessage(error); } }
}
byId("personal-delete-artifacts").addEventListener("click", async () => {
  const saved = retentionTask;
  if (!saved?.value || saved.taskId !== activeTaskId) return;
  byId("personal-delete-artifacts").disabled = true;
  try { await personalPost(`/api/personal/tasks/${encodeURIComponent(saved.taskId)}/artifacts/delete`, { expected_root_hash: saved.value.root_hash }); if (saved.taskId === activeTaskId) { byId("personal-retention-status").textContent = "Report artifacts deleted. Historical request and original accounting remain."; await refreshRun(); } }
  catch (error) { if (saved.taskId === activeTaskId) byId("personal-retention-status").textContent = personalMessage(error); }
  finally { byId("personal-delete-artifacts").disabled = false; }
});
function selectedPersonalClaim() { return personalClaimRecords.find(c => c.claim_id === byId("personal-feedback-claim").value); }
function showPersonalSources() {
  personalSourceChoices.clear(); byId("personal-feedback-sources").replaceChildren();
  const claim = selectedPersonalClaim(); byId("personal-feedback-send").disabled = !claim;
  if (!claim) return;
  byId("personal-feedback-sources").append(element("p", claim.item.claim), element("p", "Choose original references for your note. They are references, not a finding that the claim is supported.", "hint"));
  for (const qualifier of claim.item.qualifiers || []) byId("personal-feedback-sources").append(element("p", qualifier, "qualifier"));
  if (claim.item.uncertainty) byId("personal-feedback-sources").append(element("p", `Uncertainty: ${claim.item.uncertainty}`, "qualifier"));
  if (claim.units) byId("personal-feedback-sources").append(element("p", `Units: ${claim.units}`, "hint"));
  if (claim.denominator) byId("personal-feedback-sources").append(element("p", `Denominator: ${claim.denominator}`, "hint"));
  for (const id of claim.item.evidence_ids.slice(0, 100)) {
    const check = element("input"); check.type = "checkbox"; check.checked = true;
    const label = element("label", undefined, "check"); label.append(check, element("span", id));
    personalSourceChoices.set(id, check); byId("personal-feedback-sources").append(label);
  }
}
byId("personal-feedback-claim").addEventListener("change", showPersonalSources);
byId("personal-load-claims").addEventListener("click", async () => {
  if (!activeTaskId) return;
  const id = activeTaskId; byId("personal-load-claims").disabled = true;
  try {
    const data = await jsonRequest(`/api/personal/tasks/${encodeURIComponent(id)}/claims`);
    if (id !== activeTaskId) return;
    personalClaimRecords = data.claims || []; const select = byId("personal-feedback-claim"); select.replaceChildren();
    for (const claim of personalClaimRecords) { const option = element("option", `${claim.location} · ${claim.item.claim}`); option.value = claim.claim_id; select.append(option); }
    select.value = personalClaimRecords[0]?.claim_id || ""; showPersonalSources();
    byId("personal-feedback-status").textContent = personalClaimRecords.length ? "Original claim occurrences loaded. No feedback has been saved." : "No material claims are available for feedback.";
  } catch (error) { byId("personal-feedback-status").textContent = personalMessage(error); }
  finally { byId("personal-load-claims").disabled = false; }
});
byId("personal-feedback-send").addEventListener("click", async () => {
  const claim = selectedPersonalClaim(); if (!claim || !activeTaskId) return;
  const payload = { task_id: activeTaskId, report_hash: claim.report_hash, claim_id: claim.claim_id, source_passage_ids: [...personalSourceChoices].filter(([, check]) => check.checked).map(([id]) => id), note: byId("personal-feedback-note").value };
  if (!payload.note.trim() || !payload.source_passage_ids.length) { byId("personal-feedback-status").textContent = "Enter your note and select at least one original source reference."; return; }
  const fingerprint = JSON.stringify(payload);
  if (feedbackPending?.fingerprint !== fingerprint) feedbackPending = { fingerprint, key: `feedback-key:${Date.now()}:${++feedbackSequence}:${Math.random().toString(36).slice(2)}` };
  byId("personal-feedback-send").disabled = true;
  try { const record = await personalPost("/api/personal/feedback", { ...payload, idempotency_key: feedbackPending.key }); if (payload.task_id === activeTaskId) byId("personal-feedback-status").textContent = `Saved ${record.feedback_id}: unreviewed and scientifically unverified. The original report is unchanged.`; }
  catch (error) { byId("personal-feedback-status").textContent = personalMessage(error); }
  finally { byId("personal-feedback-send").disabled = false; }
});
async function loadPersonalFeedback() {
  if (!activeTaskId) return;
  const taskId = activeTaskId; byId("personal-feedback-refresh").disabled = true;
  try {
    const values = (await jsonRequest("/api/personal/feedback")).feedback || [];
    const records = await Promise.all(values.filter(v => v.request.task_id === taskId).map(v => jsonRequest(`/api/personal/feedback/${encodeURIComponent(v.feedback_id)}`)));
    if (taskId !== activeTaskId) return;
    byId("personal-feedback-history").replaceChildren();
    if (!records.length) byId("personal-feedback-history").append(element("p", "No saved personal feedback for this run.", "hint"));
    for (const record of records) renderPersonalFeedback(record);
  } catch (error) { byId("personal-feedback-status").textContent = personalMessage(error); }
  finally { byId("personal-feedback-refresh").disabled = false; }
}
function renderPersonalFeedback(record) {
  const feedback = record.feedback; const reviews = record.reviews || []; const drafts = record.drafts || [];
  const latest = reviews[reviews.length - 1]; const previous = drafts[drafts.length - 1];
  const card = element("article", undefined, "feedback-record");
  card.append(element("h3", `Unverified feedback · ${feedback.claim_location}`), element("p", feedback.request.note), element("p", `${feedback.feedback_id} · report ${feedback.request.report_hash}`, "provenance"));
  for (const source of feedback.sources) card.append(element("p", `${source.passage_id} · ${source.paper_id}/${source.version_id} · ${source.source_type} · SHA-256 ${source.text_hash}`, "provenance"));
  for (const review of reviews) card.append(element("p", `Review v${review.version}: ${review.request.outcome.replaceAll("_", " ")} · attributed local operator ${review.reviewer_id} · ${review.created_at}. ${review.request.note}`, "hint"));
  card.append(element("p", "Scientific status remains unverified. Local attribution does not authenticate expertise.", "review-note"));
  const outcome = element("select");
  for (const [value, text] of [["needs_more_evidence", "Needs more evidence"], ["rejected", "Reject for development"], ["accepted_for_development", "Accept for development only"]]) { const option = element("option", text); option.value = value; outcome.append(option); }
  outcome.value = "needs_more_evidence";
  const reviewNote = element("textarea"); reviewNote.rows = 2; reviewNote.maxLength = 4000; reviewNote.setAttribute("aria-label", "Explicit review note");
  const reviewButton = element("button", "Record explicit local review", "secondary"); reviewButton.type = "button";
  const status = element("p", "", "hint"); status.setAttribute("role", "status");
  reviewButton.addEventListener("click", async () => {
    reviewButton.disabled = true;
    try { await personalPost(`/api/personal/feedback/${encodeURIComponent(feedback.feedback_id)}/reviews`, { expected_version: latest?.version || 0, outcome: outcome.value, source_passage_ids: feedback.request.source_passage_ids, note: reviewNote.value }); await loadPersonalFeedback(); }
    catch (error) { status.textContent = personalMessage(error); }
    finally { reviewButton.disabled = false; }
  });
  card.append(element("p", "Review using the original source references above:", "hint"), outcome, reviewNote, reviewButton);
  for (const draft of drafts) card.append(element("p", `Development-only draft v${draft.version} · unapproved: ${draft.request.expected_behavior}`, "hint"));
  const expected = element("textarea"); expected.rows = 2; expected.maxLength = 4000; expected.value = previous?.request.expected_behavior || ""; expected.setAttribute("aria-label", "Proposed development regression behavior");
  const draftButton = element("button", `Create unapproved development draft v${(previous?.version || 0) + 1}`, "secondary"); draftButton.type = "button"; draftButton.disabled = latest?.request.outcome !== "accepted_for_development";
  draftButton.addEventListener("click", async () => {
    if (!latest || latest.request.outcome !== "accepted_for_development") return;
    draftButton.disabled = true;
    try { await personalPost(`/api/personal/feedback/${encodeURIComponent(feedback.feedback_id)}/regression-drafts`, { expected_review_version: latest.version, expected_version: previous?.version || 0, expected_behavior: expected.value }); await loadPersonalFeedback(); }
    catch (error) { status.textContent = personalMessage(error); }
    finally { draftButton.disabled = latest?.request.outcome !== "accepted_for_development"; }
  });
  card.append(element("p", "Separate proposed development behavior; the report and benchmark remain unchanged:", "hint"), expected, draftButton);
  if (previous && latest?.request.outcome === "accepted_for_development" && previous.review_version === latest.version) {
    const exportButton = element("button", `Create export of draft v${previous.version}`, "secondary"); exportButton.type = "button";
    exportButton.addEventListener("click", async () => {
      exportButton.disabled = true;
      try { const exported = await personalPost(`/api/personal/regression-drafts/${encodeURIComponent(previous.draft_id)}/exports`, { version: previous.version }); const link = element("a", "Download unapproved development draft", "source-link"); link.href = `/api/personal/exports/${encodeURIComponent(exported.export_id)}`; card.append(link); }
      catch (error) { status.textContent = personalMessage(error); }
      finally { exportButton.disabled = false; }
    }); card.append(exportButton);
  }
  card.append(status); byId("personal-feedback-history").append(card);
}
byId("personal-feedback-refresh").addEventListener("click", loadPersonalFeedback);
showPreferenceEditor(); loadPersonalPreferences();
if (activeTaskId) refreshRun();
