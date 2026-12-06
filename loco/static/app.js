"use strict";
const $ = (s) => document.querySelector(s);
const COLOR = {Person: "#f2a65a", Document: "#7c9cff", Decision: "#b78cff", Action: "#6fd99a", Claim: "#ff7a9c", Topic: "#e6c35c"};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const GROUPS = ["people", "documents", "decisions", "actions", "claims", "topics"];
const st = {tab: "context", recall: null, impact: null, compare: null, health: [], hl: new Set(), trace: null, query: ""};
let samples = [], presets = [];

async function api(path) {
  const r = await fetch(path);
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
function fail(e) {
  const b = $("#error");
  b.hidden = !e;
  b.textContent = e ? e.message || String(e) : "";
}

/* ---------- graph ---------- */
function shape(kind, r) {
  const p = (pts) => `<polygon class="shape" fill="${COLOR[kind]}" points="${pts.map((q) => q.join(",")).join(" ")}"/>`;
  const ngon = (n, rot = 0) => p([...Array(n)].map((_, i) => [r * Math.cos(rot + (2 * Math.PI * i) / n), r * Math.sin(rot + (2 * Math.PI * i) / n)]));
  return {
    Person: `<circle class="shape" fill="${COLOR.Person}" r="${r}"/>`,
    Document: `<rect class="shape" fill="${COLOR.Document}" x="${-r * .85}" y="${-r * .85}" width="${r * 1.7}" height="${r * 1.7}" rx="2"/>`,
    Decision: p([[0, -r * 1.2], [r * 1.2, 0], [0, r * 1.2], [-r * 1.2, 0]]),
    Action: ngon(6),
    Claim: ngon(3, -Math.PI / 2),
    Topic: ngon(8, Math.PI / 8),
  }[kind];
}

function layout(nodes, edges, W, H) {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const rings = {}, seen = {};
  nodes.forEach((n) => (rings[n.distance] = (rings[n.distance] || 0) + 1));
  nodes.forEach((n) => {  // deterministic start: concentric rings by distance
    const i = (seen[n.distance] = (seen[n.distance] || 0) + 1) - 1;
    const a = (2 * Math.PI * i) / rings[n.distance] + n.distance;
    n.x = W / 2 + (n.distance ? 110 + 90 * n.distance : 0) * Math.cos(a);
    n.y = H / 2 + (n.distance ? 90 + 70 * n.distance : 0) * Math.sin(a);
    n.vx = n.vy = 0;
  });
  for (let it = 0; it < 320; it++) {
    const cool = 1 - it / 320;
    for (const a of nodes) for (const b of nodes) {
      if (a === b) continue;
      const dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy || 1, d = Math.sqrt(d2), f = (160000 / d2) * cool;
      a.vx += (dx / d) * f; a.vy += (dy / d) * f;
    }
    for (const e of edges) {
      const a = byId.get(e.src), b = byId.get(e.dst);
      const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1, f = (d - 150) * 0.012;
      a.vx += (dx / d) * f; a.vy += (dy / d) * f; b.vx -= (dx / d) * f; b.vy -= (dy / d) * f;
    }
    for (const n of nodes) {
      n.vx += (W / 2 - n.x) * 0.0015; n.vy += (H / 2 - n.y) * 0.0015;
      if (n.distance === 0) { n.x = W / 2; n.y = H / 2; continue; }
      n.x = Math.min(W - 60, Math.max(60, n.x + n.vx * 0.5)); n.y = Math.min(H - 40, Math.max(36, n.y + n.vy * 0.5));
      n.vx *= 0.6; n.vy *= 0.6;
    }
  }
}

function drawGraph(g, focusId, title) {
  $("#graph-title").textContent = title;
  const W = 900, H = 620, nodes = g.nodes.map((n) => ({...n})), edges = g.edges, tr = st.trace;
  layout(nodes, edges, W, H);
  const pos = new Map(nodes.map((n) => [n.id, n]));
  const edgeSvg = edges.map((e) => {
    const a = pos.get(e.src), b = pos.get(e.dst);
    const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1, r = 20;
    const [x1, y1, x2, y2] = [a.x + (dx / d) * r, a.y + (dy / d) * r, b.x - (dx / d) * (r + 4), b.y - (dy / d) * (r + 4)];
    const hot = tr && tr.edges.has(`${e.src}>${e.dst}`);
    const near = e.src === focusId || e.dst === focusId || hot;
    return `<g data-s="${esc(e.src)}" data-d="${esc(e.dst)}"><title>${esc(e.rel)}${e.note ? ": " + esc(e.note) : ""}</title>
      <line class="edge ${esc(e.rel)} ${hot ? "hot" : ""}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" marker-end="url(#arrow)"/>
      <text class="elabel ${near ? "on" : ""}" x="${(x1 + x2) / 2}" y="${(y1 + y2) / 2 - 3}" text-anchor="middle">${esc(e.rel.toLowerCase().replace("_", " "))}</text></g>`;
  }).join("");
  const nodeSvg = nodes.map((n) => {
    const big = n.id === focusId;
    const cls = ["node", big ? "focus" : "", n.status === "superseded" ? "sup" : "", n.flags.length ? "flagged" : "",
      st.hl.has(n.id) || (tr && tr.nodes.has(n.id)) ? "hl" : ""].join(" ");
    const label = n.name.length > 26 ? n.name.slice(0, 25) + "…" : n.name;
    return `<g class="${cls}" data-id="${esc(n.id)}" transform="translate(${n.x},${n.y})" tabindex="0" role="button"
      aria-label="${esc(n.kind)}: ${esc(n.name)}${n.status ? ", " + esc(n.status) : ""}${n.flags.length ? ", has warnings" : ""}">
      <title>${esc(n.kind)}: ${esc(n.name)}</title>${shape(n.kind, big ? 17 : 13)}<circle class="ring" r="${big ? 24 : 19}"/>
      <text y="${big ? 38 : 31}" text-anchor="middle">${esc(label)}</text></g>`;
  }).join("");
  const svg = $("#graph");
  svg.classList.toggle("tracing", !!tr);
  svg.innerHTML = `<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#6c7f94"/></marker></defs>${edgeSvg}${nodeSvg}`;
  svg.querySelectorAll(".node").forEach((el) => {
    const show = (on) => svg.querySelectorAll("g[data-s]").forEach((g) => {
      const hit = g.dataset.s === el.dataset.id || g.dataset.d === el.dataset.id;
      const base = g.dataset.s === focusId || g.dataset.d === focusId || g.querySelector(".hot");
      g.querySelector(".elabel").classList.toggle("on", on ? hit : !!base);
      g.querySelector(".edge").classList.toggle("dim", on && !hit);
    });
    el.addEventListener("mouseenter", () => show(true)); el.addEventListener("mouseleave", () => show(false));
    el.addEventListener("focus", () => show(true)); el.addEventListener("blur", () => show(false));
  });
}

/* ---------- panels ---------- */
const chips = (i) => [i.status && `<span class="chip s-${esc(i.status)}">${esc(i.status)}</span>`,
  i.freshness && `<span class="chip ${i.freshness.label}" title="${esc(i.freshness.date)}">${i.freshness.label} ${i.freshness.age_days}d</span>`,
  ...(i.flags || []).map((f) => `<span class="chip flag">${esc(f.replace(/_/g, " "))}</span>`)].filter(Boolean).join("");
const badge = (k) => `<span class="badge" style="--c:${COLOR[k]}">${esc(k)}</span>`;
const focusBtn = (i) => `<button class="link" data-focus="${esc(i.id)}">${esc(i.name)}</button>`;
const traceBtn = (i) => `<button class="actionbtn" data-trace="${esc(i.id)}" aria-pressed="${!!(st.trace && st.trace.id === i.id)}">Trace path</button>`;
const warnCard = (w) => `<article class="warn-card sev-${w.severity}"><span class="sevtag">${w.severity}</span> <strong>${esc(w.title)}</strong>
  <p>${esc(w.detail)}</p>${w.evidence.map((e) => `<code>${esc(e)}</code>`).join("")}
  <button class="actionbtn" data-warn="${esc(w.id)}">Show in graph</button></article>`;
const pathBlock = (i) => `<details><summary>Relationship path</summary><code>${esc(i.path_text)}</code></details>`;

function contextView(r) {
  const f = r.focus;
  return `<div class="focus">${badge(f.kind)}<h2>${esc(f.name)}</h2> ${chips(f)}
    ${f.summary ? `<p>${esc(f.summary)}</p>` : ""}<p class="muted">${esc(r.matched)}</p></div>
    <p class="explain">${esc(r.explanation)}</p>
    ${r.alternatives.length ? `<p class="muted">Also matched: ${r.alternatives.map((a) => `<button class="link" data-focus="${esc(a.id)}">${esc(a.name)}</button>`).join(", ")}</p>` : ""}
    ${r.warnings.length ? `<div class="warnbox"><strong>${r.warnings.length} warning(s) touch this context</strong>${r.warnings.map((w) => `<div>${esc(w.title)}</div>`).join("")}</div>` : ""}
    ${GROUPS.filter((g) => r[g].length).map((g) => `<h3>${g} <small>${r[g].length} of ${r.counts[g]}</small></h3><ul>${r[g].map((i) => `
      <li class="item">${focusBtn(i)} ${chips(i)}<p class="why">${esc(i.why)}</p>${pathBlock(i)} ${traceBtn(i)}</li>`).join("")}</ul>`).join("")}`;
}

function impactView(r) {
  const f = r.focus;
  return `<div class="focus">${badge(f.kind)}<h2>${esc(f.name)}</h2> ${chips(f)}</div><p class="explain">${esc(r.summary)}</p>
    ${r.owners.length ? `<h3>Who owns the downstream work</h3><table><tr><th>Person</th><th>Items</th><th>Open</th></tr>${r.owners.map((o) =>
      `<tr><td><button class="link" data-focus="${esc(o.id)}">${esc(o.name)}</button></td><td>${o.items.length}</td><td>${o.open}</td></tr>`).join("")}</table>` : ""}
    ${r.downstream.length ? `<h3>Downstream, nearest first</h3><ul>${r.downstream.map((i) => `
      <li class="item indent" style="--d:${i.distance - 1}">${badge(i.kind)} ${focusBtn(i)} ${chips(i)}
      <p class="why">Owner: ${i.owner ? esc(i.owner.name) + " (" + esc(i.owner.role) + ")" : "none recorded"}. ${esc(i.why)}</p>${pathBlock(i)} ${traceBtn(i)}</li>`).join("")}</ul>` : ""}`;
}

function compareView(c) {
  return `<p class="explain">${esc(c.verdict)}</p>
    <div class="cols"><section><h3>Flat keyword search <small>${c.flat.count}</small></h3><p class="muted">${esc(c.flat.note)}</p>
      <ul>${c.flat.items.map((i) => `<li class="item">${badge(i.kind)} ${esc(i.name)}</li>`).join("") || "<li class='muted'>No matches</li>"}</ul></section>
    <section><h3>Only the graph finds <small>${c.graph.only.length}</small></h3>
      <ul>${c.graph.only.map((i) => `<li class="item">${badge(i.kind)} ${focusBtn(i)} ${chips(i)}<p class="why">${esc(i.why)}</p>${pathBlock(i)} ${traceBtn(i)}</li>`).join("")}</ul></section></div>`;
}

function healthView(ws) {
  return ws.length ? `<p class="explain">${ws.length} warning(s). Each one lists the relationship path that proves it.</p>${ws.map(warnCard).join("")}`
    : `<p class="explain">Memory is healthy: no warnings.</p>`;
}

const current = () => (st.tab === "impact" ? st.impact : st.tab === "compare" ? st.compare && {focus: st.compare.graph.focus, graph: st.compare.graph.graph} : st.recall);
const items = () => st.tab === "impact" ? st.impact.downstream : st.tab === "compare" ? st.compare.graph.only : GROUPS.flatMap((g) => st.recall[g]);

function renderGraph() {
  const r = current();
  if (!r) return;
  const t = {impact: "Downstream impact of", compare: "Graph context for"}[st.tab] || "Context around";
  drawGraph(r.graph, r.focus.id, `${t} ${r.focus.name}`);
}
function render() {
  document.querySelectorAll("[role=tab]").forEach((t) => t.setAttribute("aria-selected", t.dataset.tab === st.tab));
  const view = {context: () => st.recall && contextView(st.recall), impact: () => st.impact && impactView(st.impact),
    compare: () => st.compare && compareView(st.compare), health: () => healthView(st.health)}[st.tab]();
  $("#view").innerHTML = view || "";
  renderGraph();
}
function trace(id) {
  const it = id && items().find((i) => i.id === id);
  st.trace = it ? {id, nodes: new Set(it.path.flatMap((s) => [s.from, s.to])),
    edges: new Set(it.path.map((s) => (s.forward ? `${s.from}>${s.to}` : `${s.to}>${s.from}`)))} : null;
  const top = $("#view").scrollTop;
  render();
  $("#view").scrollTop = top;
}

/* ---------- actions ---------- */
async function load(q, opts = {}) {
  try {
    fail(null);
    const recall = await api("/api/recall?q=" + encodeURIComponent(q));
    st.recall = recall; st.compare = null; st.query = recall.focus.name;
    st.impact = await api("/api/impact?q=" + encodeURIComponent(recall.focus.id));
    st.hl = new Set(opts.hl || []); st.trace = null;
    $("#q").value = recall.focus.name;
    if (opts.tab) st.tab = opts.tab;
    if (st.tab === "compare") await loadCompare();
    render();
    if (opts.trace) trace(opts.trace);
  } catch (e) { fail(e); }
}
async function loadCompare(q = st.query) {
  st.compare = await api("/api/compare?q=" + encodeURIComponent(q));
}
async function setTab(tab) {
  try {
    fail(null);
    st.tab = tab; st.trace = null;
    if (tab === "compare" && !st.compare) await loadCompare();
    if (tab === "compare") st.hl = new Set(st.compare.graph.only.map((i) => i.id));
    render();
  } catch (e) { fail(e); }
}
async function runPreset(i) {
  const p = presets[i];
  if (!p) return;
  document.querySelectorAll("[data-preset]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.preset === String(i)));
  $("#blurb").textContent = p.blurb;
  if (p.mode === "health") {
    const w = st.health[0];
    st.tab = "health";
    return w ? load(w.subject, {hl: w.ids, tab: "health"}) : render();
  }
  if (p.mode === "compare") {
    try {
      fail(null);
      st.query = p.query; st.compare = await api("/api/compare?q=" + encodeURIComponent(p.query));
      st.recall = await api("/api/recall?q=" + encodeURIComponent(p.query));
      st.impact = await api("/api/impact?q=" + encodeURIComponent(st.recall.focus.id));
      st.tab = "compare"; $("#q").value = p.query;
      st.hl = new Set(st.compare.graph.only.map((x) => x.id));
      render(); trace(p.trace);
    } catch (e) { fail(e); }
    return;
  }
  await load(p.query, {tab: p.mode === "impact" ? "impact" : "context", trace: p.trace});
}
async function refreshMeta() {
  try {
    const [s, ws] = await Promise.all([api("/api/stats"), api("/api/health")]);
    st.health = ws;
    $("#health-count").textContent = ws.length || "";
    $("#stats").innerHTML = [`<div class="stat"><b>${s.nodes}</b><span>nodes</span></div>`, `<div class="stat"><b>${s.relationships}</b><span>relationships</span></div>`,
      ...Object.entries(s.labels).map(([k, v]) => `<div class="stat k" style="--c:${COLOR[k]}"><b>${v}</b><span>${k === "Person" ? "people" : k.toLowerCase() + "s"}</span></div>`),
      `<div class="stat"><b>${s.open_actions}</b><span>open actions</span></div>`,
      `<div class="stat warn"><b>${s.warnings}</b><span>warnings</span></div>`,
      `<div class="stat"><b>${esc(s.as_of)}</b><span>as of</span></div>`].join("");
    return true;
  } catch (e) { fail(e); return false; }
}

document.addEventListener("click", (e) => {
  const c = (s) => e.target.closest(s);
  const f = c("[data-focus]"), t = c("[data-tab]"), w = c("[data-warn]"), n = c("#graph .node"), s = c("[data-sample]"), p = c("[data-preset]"), tr = c("[data-trace]");
  if (f) load(f.dataset.focus, {tab: st.tab === "health" ? "context" : st.tab});
  else if (tr) trace(st.trace && st.trace.id === tr.dataset.trace ? null : tr.dataset.trace);
  else if (n) load(n.dataset.id, {tab: st.tab === "health" ? "context" : st.tab});
  else if (t) setTab(t.dataset.tab);
  else if (p) runPreset(+p.dataset.preset);
  else if (w) { const x = st.health.find((h) => h.id === w.dataset.warn); load(x.subject, {hl: x.ids, tab: "health"}); }
  else if (s) { const x = samples[+s.dataset.sample]; if (x.mode === "health") setTab("health"); else load(x.query, {tab: x.mode === "impact" ? "impact" : "context"}); }
});
document.addEventListener("keydown", (e) => {
  const n = e.target.closest && e.target.closest("#graph .node");
  if (n && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); load(n.dataset.id, {tab: st.tab === "health" ? "context" : st.tab}); }
  else if (/^[1-9]$/.test(e.key) && !e.target.closest("input, button, [role=tab]") && presets[+e.key - 1]) runPreset(+e.key - 1);
});
$("#search").addEventListener("submit", (e) => { e.preventDefault(); load($("#q").value, {tab: st.tab === "health" ? "context" : st.tab}); });
let timer;
$("#q").addEventListener("input", () => {
  clearTimeout(timer);
  const v = $("#q").value.trim();
  if (v.length < 2) return;
  timer = setTimeout(async () => {
    try { $("#suggest").innerHTML = (await api("/api/search?q=" + encodeURIComponent(v))).map((h) => `<option value="${esc(h.name)}">${esc(h.kind)}</option>`).join(""); } catch (_) {}
  }, 150);
});

(async function init() {
  $("#legend").innerHTML = Object.keys(COLOR).map((k) => `<span><svg width="16" height="16" viewBox="-10 -10 20 20" aria-hidden="true">${shape(k, 7)}</svg>${k}</span>`).join("");
  if (!(await refreshMeta())) return;
  [samples, presets] = await Promise.all([api("/api/samples"), api("/api/presets")]);
  $("#presets").innerHTML = presets.map((p, i) => `<button class="preset" data-preset="${i}" aria-pressed="false"><kbd>${i + 1}</kbd>${esc(p.label)}</button>`).join("");
  $("#samples").innerHTML += samples.map((s, i) => `<button class="chipbtn" data-sample="${i}">${esc(s.question)}</button>`).join("");
  runPreset(0);
})();
