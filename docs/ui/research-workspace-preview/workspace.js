"use strict";
// Standalone design preview: no API, model, storage, or real research operations.
const byId = id => document.getElementById(id);
const modeNames = {fixed: "Fixed comparison", single: "Single agent", coordinate: "Coordinate"};
const descriptions = {
  fixed: "A fixed search plan compares up to five papers.",
  single: "One agent chooses approved searches and reads within a task allowance.",
  coordinate: "Workers share one task allowance. Shared sources count once."
};

function clearError() {
  byId("form-error").hidden = true;
  for (const id of ["question", "year-from", "year-to"]) byId(id).removeAttribute("aria-invalid");
}

function showError(message, field) {
  byId("form-error").textContent = message;
  byId("form-error").hidden = false;
  field.setAttribute("aria-invalid", "true");
  field.focus();
}

function scopeSummary() {
  const from = byId("year-from").value;
  const to = byId("year-to").value;
  const years = from && to ? `${from}–${to}` : from ? `From ${from}` : to ? `Through ${to}` : "Any year";
  return `${years} · ${byId("full-text").checked ? "Stored full text" : "All sources"}`;
}

function updateMode() {
  const mode = byId("mode").value;
  byId("worker-controls").hidden = mode !== "coordinate";
  byId("mode-description").textContent = descriptions[mode];
}

function prepareAction(action) {
  clearError();
  const question = byId("question");
  if (!question.value.trim()) {
    showError("Enter a question or choose one of the suggestions.", question);
    return;
  }
  for (const id of ["year-from", "year-to"]) {
    const field = byId(id);
    if (!field.validity.valid) {
      byId("filters").open = true;
      showError("Use a whole year between 1000 and 9999.", field);
      return;
    }
  }
  const from = byId("year-from").value;
  const to = byId("year-to").value;
  if (from && to && Number(from) > Number(to)) {
    byId("filters").open = true;
    showError("The ending year must be the same as or after the starting year.", byId("year-to"));
    return;
  }
  const mode = byId("mode").value;
  byId("preview-title").textContent = action === "search" ? "Your prepared search" : "Your prepared comparison";
  byId("preview-question").textContent = question.value.trim();
  const rows = [
    ["Action", action === "search" ? "Find papers · keyword search" : "Compare evidence · cited report"],
    ["Collection", byId("collection").value],
    ["Scope", scopeSummary()]
  ];
  if (action !== "search") {
    rows.push(["Mode", modeNames[mode]]);
    if (mode === "coordinate") rows.push(["Workers", byId("workers").value === "1" ? "1 · overview" : "2 · methods and results"]);
  }
  const values = byId("preview-values");
  values.replaceChildren();
  for (const [name, value] of rows) {
    const row = document.createElement("div");
    row.className = "preview-value";
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = name;
    detail.textContent = value;
    row.append(term, detail);
    values.append(row);
  }
  byId("empty-state").hidden = true;
  byId("action-preview").hidden = false;
  byId("preview-title").focus();
}

byId("question-form").addEventListener("submit", event => {
  event.preventDefault();
  prepareAction("search");
});
byId("compare").addEventListener("click", () => prepareAction("comparison"));
byId("mode").addEventListener("change", updateMode);
for (const id of ["year-from", "year-to", "full-text"]) {
  byId(id).addEventListener("input", () => {
    clearError();
    byId("filter-summary").textContent = scopeSummary();
  });
}
byId("question").addEventListener("input", clearError);
for (const suggestion of document.querySelectorAll(".suggestion")) {
  suggestion.addEventListener("click", () => {
    byId("question").value = suggestion.dataset.question;
    clearError();
    byId("question").focus();
  });
}
byId("back-to-suggestions").addEventListener("click", () => {
  byId("action-preview").hidden = true;
  byId("empty-state").hidden = false;
  byId("question").focus();
});
updateMode();
