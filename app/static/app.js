const state = {
  projects: [],
  projectId: "",
  runId: "",
  keywordItems: [],
  serpSnapshot: null,
  serpReport: null,
  serpFilter: "",
  serpType: "",
};

const $ = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (response.status === 204) return null;
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = body?.error?.message || body?.detail || `Request failed (${response.status})`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return body;
}

function setBusy(button, busy, label) {
  if (!button) return;
  button.disabled = busy;
  const span = button.querySelector("span");
  if (span) span.textContent = busy ? "Working…" : label;
}

function showNotice(message, type = "info") {
  const notice = $("notice");
  notice.textContent = message;
  notice.className = `notice ${type === "error" ? "error" : ""}`;
  notice.classList.remove("hidden");
}

function hideNotice() {
  $("notice").classList.add("hidden");
}

let toastTimer;
function toast(message, type = "success") {
  const element = $("toast");
  $("toast-message").textContent = message;
  element.classList.toggle("error", type === "error");
  element.querySelector(".toast-mark").textContent = type === "error" ? "!" : "✓";
  element.classList.remove("hidden");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => element.classList.add("hidden"), 4200);
}

function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toLocaleString("en-US");
}

function percent(value) {
  return value === null || value === undefined ? "—" : `${Math.round(Number(value))}%`;
}

function makeElement(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function syncProjectSelects() {
  for (const id of ["project-select", "serp-project-select"]) {
    const select = $(id);
    select.replaceChildren();
    if (!state.projects.length) {
      select.appendChild(new Option("Create a project first", ""));
      select.disabled = true;
      continue;
    }
    select.disabled = false;
    for (const project of state.projects) {
      select.appendChild(new Option(`${project.name} · ${project.target_domain}`, project.id));
    }
    select.value = state.projectId;
  }
  const selected = state.projects.find((project) => project.id === state.projectId);
  $("sidebar-project").querySelector(".workspace-name").textContent = selected?.name || "Select a project";
  $("kpi-project").textContent = selected?.name || "—";
  $("kpi-domain").textContent = selected?.target_domain || "Create your first workspace";
}

async function loadProjects(preferredId = "") {
  state.projects = await api("/api/v1/projects");
  const next = preferredId || state.projectId;
  state.projectId = state.projects.some((project) => project.id === next)
    ? next
    : state.projects[0]?.id || "";
  syncProjectSelects();
  return state.projects;
}

async function loadRuntimeStatus() {
  const health = await api("/readyz");
  const isLive = !health.demo_mode;
  const provider = health.keyword_provider === health.serp_provider
    ? health.keyword_provider
    : `${health.keyword_provider}/${health.serp_provider}`;
  const badge = $("runtime-badge");
  badge.classList.toggle("demo", !isLive);
  badge.lastChild.textContent = isLive ? "LIVE" : "DEMO";
  $("runtime-label").textContent = `ATLAS 0.3.0 · ${provider.toUpperCase()} · ${isLive ? "LIVE DATA" : "DEMO DATA"}`;
  $("system-status-text").textContent = isLive ? "Live systems operational" : "Demo systems operational";
}

function renderKeywords() {
  const body = $("keyword-results");
  body.replaceChildren();
  const query = $("keyword-filter").value.trim().toLowerCase();
  const intent = $("intent-filter").value;
  const sort = $("keyword-sort").value;
  const items = state.keywordItems
    .filter((item) => !query || item.keyword.toLowerCase().includes(query))
    .filter((item) => !intent || item.intent === intent)
    .sort((a, b) => {
      const key = sort.replace("-", "");
      const direction = sort.startsWith("-") ? -1 : 1;
      if (key === "volume") return direction * ((a.search_volume || 0) - (b.search_volume || 0));
      if (key === "difficulty") return direction * ((a.difficulty || 0) - (b.difficulty || 0));
      if (key === "cpc") return direction * ((a.cpc || 0) - (b.cpc || 0));
      return direction * ((a.opportunity_score || 0) - (b.opportunity_score || 0));
    });

  $("keyword-count").textContent = `${items.length} result${items.length === 1 ? "" : "s"}`;
  if (!items.length) {
    const row = makeElement("tr");
    const cell = makeElement("td", "empty-state");
    cell.colSpan = 7;
    cell.append(makeElement("span", "empty-icon", "⌕"), makeElement("strong", "", state.keywordItems.length ? "No matching keywords" : "Your opportunity map is empty"), makeElement("small", "", state.keywordItems.length ? "Try a broader filter or change the intent." : "Run a keyword analysis above to turn search demand into a ranked brief."));
    row.appendChild(cell);
    body.appendChild(row);
    return;
  }

  for (const item of items) {
    const row = makeElement("tr");
    row.appendChild(makeElement("td", "keyword-cell", item.keyword));
    const intentCell = makeElement("td");
    intentCell.appendChild(makeElement("span", `intent-badge intent-${item.intent}`, item.intent));
    row.appendChild(intentCell);
    row.appendChild(makeElement("td", "", formatNumber(item.search_volume)));
    row.appendChild(makeElement("td", "", item.difficulty === null ? "—" : Math.round(item.difficulty).toString()));
    const scoreCell = makeElement("td", "score-cell");
    const scoreValue = makeElement("div", "score-value");
    scoreValue.append(makeElement("span", "", item.opportunity_score === null ? "—" : Math.round(item.opportunity_score).toString()), makeElement("small", "", item.opportunity_score === null ? "" : "/ 100"));
    const track = makeElement("div", "score-track");
    const fill = makeElement("span");
    fill.style.width = `${Math.max(0, Math.min(100, item.opportunity_score || 0))}%`;
    track.appendChild(fill);
    scoreCell.append(scoreValue, track);
    row.appendChild(scoreCell);
    const trend = makeElement("td", `trend-${item.trend === "rising" ? "up" : item.trend === "falling" ? "down" : "stable"}`, item.trend || "stable");
    row.appendChild(trend);
    row.appendChild(makeElement("td", "", item.parent_topic || "—"));
    body.appendChild(row);
  }
}

function renderKeywordMetrics() {
  const items = state.keywordItems;
  $("kpi-keywords").textContent = formatNumber(items.length);
  $("kpi-keywords-detail").textContent = items.length ? `${new Set(items.map((item) => item.intent)).size} intent groups · scored` : "Awaiting a research run";
  const scores = items.map((item) => item.opportunity_score).filter((value) => value !== null && value !== undefined);
  const average = scores.length ? scores.reduce((sum, value) => sum + value, 0) / scores.length : null;
  $("kpi-opportunity").textContent = average === null ? "—" : `${Math.round(average)}/100`;
  $("kpi-opportunity-detail").textContent = average === null ? "No scored keywords yet" : `${scores.filter((value) => value >= 70).length} high-opportunity queries`;
  const exportButton = $("keyword-export");
  exportButton.disabled = !state.runId || !state.projectId;
  exportButton.onclick = () => {
    if (state.runId && state.projectId) window.open(`/api/v1/projects/${state.projectId}/research-runs/${state.runId}/export.csv`, "_blank");
  };
}

const featureLabels = {
  ai_overview: "AI Overview", featured_snippet: "Featured snippet", people_also_ask: "People Also Ask", local_pack: "Local Pack", shopping: "Shopping", videos: "Videos", images: "Images", news: "News", knowledge_panel: "Knowledge panel", ads: "Ads", related_searches: "Related searches", weather: "Weather", top_stories: "Top stories", sitelinks: "Sitelinks", social_profiles: "Social profiles", organic: "Organic",
};

function renderSerpRows() {
  const body = $("serp-results");
  body.replaceChildren();
  const query = state.serpFilter.toLowerCase();
  const rows = (state.serpSnapshot?.results || [])
    .filter((item) => !state.serpType || item.result_type === state.serpType)
    .filter((item) => !query || `${item.domain || ""} ${item.title || ""}`.toLowerCase().includes(query))
    .sort((a, b) => (a.position ?? 999) - (b.position ?? 999));
  $("serp-count").textContent = `${rows.length} result${rows.length === 1 ? "" : "s"}`;
  if (!rows.length) {
    const row = makeElement("tr");
    const cell = makeElement("td", "empty-state compact");
    cell.colSpan = 6;
    cell.append(makeElement("span", "empty-icon", "◌"), makeElement("strong", "", "No matching SERP results"));
    row.appendChild(cell);
    body.appendChild(row);
    return;
  }
  for (const result of rows) {
    const row = makeElement("tr");
    row.appendChild(makeElement("td", "position-cell", result.position ?? "—"));
    const type = makeElement("td");
    type.appendChild(makeElement("span", `type-badge type-${result.result_type}`, featureLabels[result.result_type] || result.result_type.replaceAll("_", " ")));
    row.appendChild(type);
    const resultCell = makeElement("td", "result-cell");
    resultCell.append(makeElement("span", "result-title", result.title || "Untitled result"), makeElement("span", "result-snippet", result.snippet || "No description provided"));
    row.appendChild(resultCell);
    row.appendChild(makeElement("td", "", result.domain || "—"));
    const metadata = result.metadata || {};
    row.appendChild(makeElement("td", "", metadata.domain_authority ? `${metadata.domain_authority} DA` : metadata.rating ? `${metadata.rating} ★` : "—"));
    row.appendChild(makeElement("td", "", metadata.https === true ? "HTTPS · indexable" : metadata.publisher || metadata.platform || "—"));
    body.appendChild(row);
  }
}

function renderSerp(snapshot, report) {
  state.serpSnapshot = snapshot;
  state.serpReport = report;
  $("serp-title").textContent = snapshot.keyword;
  $("serp-subtitle").textContent = `${snapshot.country_code} · ${snapshot.language_code} · ${snapshot.device} · captured ${new Date(snapshot.captured_at).toLocaleString()}`;
  $("serp-export").disabled = false;
  $("serp-export").onclick = () => window.open(`/api/v1/projects/${state.projectId}/serp-snapshots/${snapshot.id}/export.csv`, "_blank");
  $("kpi-serp").textContent = `${Math.round((report.result_count / Math.max(1, snapshot.results.length)) * 100)}%`;
  $("kpi-serp-detail").textContent = `${formatNumber(report.result_count)} captured results · ${Object.keys(report.feature_counts).length} SERP signals`;

  const summary = $("serp-summary");
  summary.replaceChildren();
  const metrics = [["Results", report.result_count], ["Organic", report.feature_counts.organic || 0], ["Domains", report.domains.length], ["Features", Object.keys(report.feature_counts).length]];
  for (const [label, value] of metrics) {
    const card = makeElement("div", "serp-metric");
    card.append(makeElement("small", "", label), makeElement("strong", "", formatNumber(value)));
    summary.appendChild(card);
  }

  const featureStrip = $("serp-features");
  featureStrip.replaceChildren();
  for (const [feature, count] of Object.entries(report.feature_counts)) {
    const chip = makeElement("span", "feature-chip");
    chip.append(makeElement("strong", "", count), makeElement("span", "", featureLabels[feature] || feature.replaceAll("_", " ")));
    featureStrip.appendChild(chip);
  }

  const signal = $("signal-content");
  signal.replaceChildren(makeElement("div", "signal-summary-title", "Top ranking domains"));
  const counts = {};
  for (const result of snapshot.results) if (result.domain) counts[result.domain] = (counts[result.domain] || 0) + 1;
  const domains = Object.entries(counts).sort((a, b) => b[1] - a[1]).slice(0, 5);
  const domainList = makeElement("div", "domain-list");
  for (const [domain, count] of domains) {
    const row = makeElement("div", "domain-row");
    row.append(makeElement("span", "", domain), makeElement("strong", "", `${count} results`));
    const track = makeElement("div", "domain-track");
    const fill = makeElement("i");
    fill.style.width = `${Math.min(100, count * 18)}%`;
    track.appendChild(fill);
    row.appendChild(track);
    domainList.appendChild(row);
  }
  signal.appendChild(domainList);
  $("signal-provenance").textContent = snapshot.is_demo_data ? "Demo fixture" : "Live provider";
  $("signal-market").textContent = `${snapshot.country_code} / ${snapshot.device}`;
  $("signal-time").textContent = new Date(snapshot.captured_at).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
  state.serpFilter = "";
  state.serpType = "";
  $("serp-filter").value = "";
  $("serp-result-type").value = "";
  renderSerpRows();
}

function setMode(mode) {
  state.mode = mode;
  $("keyword-mode").classList.toggle("hidden", mode !== "keyword");
  $("serp-mode").classList.toggle("hidden", mode !== "serp");
  $("mode-keyword").classList.toggle("active", mode === "keyword");
  $("mode-serp").classList.toggle("active", mode === "serp");
}

$("project-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button[type=submit]");
  setBusy(button, true, "Create workspace");
  try {
    const project = await api("/api/v1/projects", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({name: $("project-name").value, target_domain: $("project-domain").value, country_code: $("project-country").value, language_code: $("project-language").value})});
    await loadProjects(project.id);
    toast("Workspace created.");
    event.currentTarget.reset();
    hideNotice();
  } catch (error) { showNotice(error.message, "error"); toast(error.message, "error"); }
  finally { setBusy(button, false, "Create workspace"); }
});

$("keyword-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  state.projectId = $("project-select").value;
  if (!state.projectId) { showNotice("Create a project before running research.", "error"); return; }
  const button = $("keyword-submit");
  setBusy(button, true, "Run keyword research");
  try {
    const seeds = $("seeds").value.split(/[\n,]+/).map((value) => value.trim()).filter(Boolean);
    const run = await api(`/api/v1/projects/${state.projectId}/research-runs`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({seeds, limit: Number($("keyword-limit").value), device: $("keyword-device").value, include_questions: true})});
    state.runId = run.id;
    const result = await api(`/api/v1/projects/${state.projectId}/research-runs/${state.runId}/keywords?limit=200`);
    state.keywordItems = result.items;
    renderKeywordMetrics();
    renderKeywords();
    $("keyword-results-section").scrollIntoView({behavior: "smooth", block: "start"});
    toast(`${result.total} keywords analyzed.`);
    hideNotice();
  } catch (error) { showNotice(error.message, "error"); toast(error.message, "error"); }
  finally { setBusy(button, false, "Run keyword research"); }
});

$("serp-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  state.projectId = $("serp-project-select").value;
  if (!state.projectId) { showNotice("Create a project before collecting SERP data.", "error"); return; }
  const button = $("serp-submit");
  setBusy(button, true, "Collect SERP snapshot");
  try {
    const snapshot = await api(`/api/v1/projects/${state.projectId}/serp-snapshots`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({keyword: $("serp-keyword").value, country_code: $("serp-country").value, language_code: $("serp-language").value, device: $("serp-device").value, max_results: Number($("serp-depth").value)})});
    const report = await api(`/api/v1/projects/${state.projectId}/serp-report?keyword=${encodeURIComponent(snapshot.keyword)}`);
    renderSerp(snapshot, report);
    $("serp-workspace").scrollIntoView({behavior: "smooth", block: "start"});
    toast("SERP snapshot captured.");
    hideNotice();
  } catch (error) { showNotice(error.message, "error"); toast(error.message, "error"); }
  finally { setBusy(button, false, "Collect SERP snapshot"); }
});

$("batch-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  state.projectId = $("serp-project-select").value;
  const keywords = $("batch-keywords").value.split(/[\n,]+/).map((value) => value.trim()).filter(Boolean);
  if (!state.projectId || !keywords.length) { showNotice("Choose a project and enter at least one keyword.", "error"); return; }
  const button = event.currentTarget.querySelector("button");
  setBusy(button, true, "Run batch lookup");
  try {
    const batch = await api(`/api/v1/projects/${state.projectId}/serp-batch`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({keywords, country_code: $("serp-country").value, language_code: $("serp-language").value, device: $("serp-device").value, max_results: Number($("serp-depth").value)})});
    if (batch.items.length) {
      const first = batch.items[0];
      const snapshot = await api(`/api/v1/projects/${state.projectId}/serp-snapshots/${first.snapshot_id}`);
      const report = await api(`/api/v1/projects/${state.projectId}/serp-report?keyword=${encodeURIComponent(first.keyword)}`);
      renderSerp(snapshot, report);
    }
    toast(`${batch.completed}/${batch.total} SERP queries complete.`);
    hideNotice();
  } catch (error) { showNotice(error.message, "error"); toast(error.message, "error"); }
  finally { setBusy(button, false, "Run batch lookup"); }
});

$("keyword-filter").addEventListener("input", renderKeywords);
$("intent-filter").addEventListener("change", renderKeywords);
$("keyword-sort").addEventListener("change", renderKeywords);
$("serp-filter").addEventListener("input", (event) => { state.serpFilter = event.target.value; renderSerpRows(); });
$("serp-result-type").addEventListener("change", (event) => { state.serpType = event.target.value; renderSerpRows(); });
$("project-select").addEventListener("change", (event) => { state.projectId = event.target.value; syncProjectSelects(); });
$("serp-project-select").addEventListener("change", (event) => { state.projectId = event.target.value; syncProjectSelects(); });
for (const button of document.querySelectorAll("[data-mode]")) button.addEventListener("click", () => setMode(button.dataset.mode));
for (const button of document.querySelectorAll("[data-scroll]")) button.addEventListener("click", () => { document.querySelectorAll(".nav-item").forEach((item) => item.classList.remove("active")); button.classList.add("active"); document.getElementById(button.dataset.scroll)?.scrollIntoView({behavior: "smooth", block: "start"}); });
$("start-analysis").addEventListener("click", () => { $("keyword-workspace").scrollIntoView({behavior: "smooth", block: "start"}); window.setTimeout(() => $("seeds").focus(), 500); });
$("docs-button").addEventListener("click", () => window.open("/docs", "_blank"));
$("refresh-button").addEventListener("click", async () => { try { await loadProjects(); toast("Workspace refreshed."); } catch (error) { toast(error.message, "error"); } });
$("sidebar-project").addEventListener("click", () => $("keyword-workspace").scrollIntoView({behavior: "smooth", block: "start"}));

Promise.all([loadProjects(), loadRuntimeStatus()]).catch((error) => { showNotice(error.message, "error"); toast(error.message, "error"); });
