"use strict";
// Presentation helpers only. Existing research/personal handlers own all requests and writes.
(() => {
  const field = id => document.getElementById(id);
  const examples = {
    "example-reproducibility": "How do these studies evaluate machine-learning reproducibility?",
    "example-methods": "How do these studies separate training data from testing data?",
    "example-limitations": "What limitations do these studies report about their evaluation?"
  };
  for (const [id, question] of Object.entries(examples)) {
    field(id).addEventListener("click", () => {
      field("question").value = question;
      // Explicitly selecting an example is an input edit, including personal draft overrides.
      field("question").dispatchEvent(new Event("input", {bubbles: true}));
      field("question").focus();
    });
  }
  const describeMode = () => {
    const descriptions = {
      fixed: "A fixed search plan compares up to five papers.",
      single: "One agent chooses approved searches and reads within a task allowance.",
      coordinate: "Workers share one task allowance; coverage may be partial. Shared sources count once."
    };
    field("workspace-mode-info").textContent = descriptions[field("mode").value];
  };
  const describeScope = () => {
    const from = field("year-from").value;
    const to = field("year-to").value;
    const years = from && to ? `${from}–${to}` : from ? `From ${from}` : to ? `Through ${to}` : "Any year";
    field("scope-summary").textContent = `${years} · ${field("full-text").checked ? "Stored full text" : "All sources"}`;
  };
  field("mode").addEventListener("change", describeMode);
  for (const id of ["year-from", "year-to", "full-text"]) {
    field(id).addEventListener("input", describeScope);
    field(id).addEventListener("change", describeScope);
  }
  describeMode();
  describeScope();
})();
