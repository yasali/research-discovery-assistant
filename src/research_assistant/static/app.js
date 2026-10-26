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
async function jsonRequest(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "request_failed");
  return data;
}
function describeCollection() {
  const selected = collections.find((item) => item.corpus_id === byId("corpus").value);
  byId("collection-info").textContent = selected
    ? `${selected.papers} papers · ${selected.abstracts} abstracts · ${fullTextCount(selected.full_texts)} · ${selected.date}. Unreviewed development snapshot.`
    : "No local collection is ready yet.";
  byId("search-button").disabled = !selected;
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
  }
}
function showPaper(hit) {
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
  const button = element("button", "Inspect evidence", "secondary");
  button.type = "button";
  button.addEventListener("click", () => showEvidence(paper));
  card.append(button);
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
    byId("papers").replaceChildren(...data.papers.map(showPaper));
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
async function showEvidence(paper) {
  const generation = ++evidenceGeneration;
  const corpusId = byId("corpus").value;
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
  ++viewGeneration;
  ++evidenceGeneration;
  byId("papers").replaceChildren();
  byId("result-count").textContent = "";
  byId("evidence").hidden = true;
  byId("status").textContent = "Ask a question to search this collection.";
  describeCollection();
});
byId("close-evidence").addEventListener("click", () => {
  ++evidenceGeneration;
  byId("evidence").hidden = true;
});
byId("search-button").disabled = true;
loadCollections();
