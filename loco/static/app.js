"use strict";
const $ = (s) => document.querySelector(s);
// Node kinds: distinct hue AND distinct shape. The violet UI accent is never a node color.
const COLOR = {Person: "#f2a65a", Document: "#6ea8ff", Decision: "#4fd1e6", Action: "#6ee7a0", Claim: "#ff7a9c", Topic: "#e6c35c"};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const GROUPS = ["people", "documents", "decisions", "actions", "claims", "topics"];
const QUESTION = {
  recall: ["What context matters?", "A connected context pack, with a path for every item."],
  impact: ["What breaks if this changes?", "Downstream decisions and actions, with owners."],
  health: ["Where is memory stale or contradicted?", "Warnings, each with an evidence path."],
  compare: ["What does flat search miss?", "Keyword search against the graph, same query."],
};
const st = {tab: "context", recall: null, impact: null, compare: null, health: [], hl: new Set(), trace: null, query: ""};
let samples = [], presets = [];
const narrow = window.matchMedia("(max-width: 700px)");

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
  if (e) busy(false);
}
const busy = (on) => $("#view").setAttribute("aria-busy", on);
const say = (t) => { $("#status").textContent = t; };

/* ---------- graph ---------- */
function shape(kind, r) {
  const p = (pts) => `<polygon class="shape" fill="${COLOR[kind]}" points="${pts.map((q) => q.map((v) => +v.toFixed(2)).join(",")).join(" ")}"/>`;
  const ngon = (n, rot = 0) => p([...Array(n)].map((_, i) => [r * Math.cos(rot + (2 * Math.PI * i) / n), r * Math.sin(rot + (2 * Math.PI * i) / n)]));
  return {
    Person: `<circle class="shape" fill="${COLOR.Person}" r="${r}"/>`,
    Document: `<rect class="shape" fill="${COLOR.Document}" x="${-r * .85}" y="${-r * .85}" width="${r * 1.7}" height="${r * 1.7}" rx="2"/>`,
    Decision: p([[0, -r * 1.25], [r * 1.25, 0], [0, r * 1.25], [-r * 1.25, 0]]),
    Action: ngon(6),
    Claim: ngon(3, -Math.PI / 2),
    Topic: ngon(8, Math.PI / 8),
  }[kind];
}

function layout(nodes, edges, W, H) {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const L = Math.sqrt(W * H) / 5.2, K = L * L * 8;  // link length and repulsion scale with the canvas
  const rings = {}, seen = {};
  nodes.forEach((n) => (rings[n.distance] = (rings[n.distance] || 0) + 1));
  nodes.forEach((n) => {  // deterministic start: concentric ellipses by distance
    const i = (seen[n.distance] = (seen[n.distance] || 0) + 1) - 1;
    const a = (2 * Math.PI * i) / rings[n.distance] + n.distance;
    const f = n.distance ? Math.min(1, 0.38 + 0.3 * n.distance) : 0;
    n.x = W / 2 + f * (W / 2 - 60) * Math.cos(a);
    n.y = H / 2 + f * (H / 2 - 44) * Math.sin(a);
    n.vx = n.vy = 0;
  });
  for (let it = 0; it < 360; it++) {
    const cool = 1 - it / 360;
    for (const a of nodes) for (const b of nodes) {
      if (a === b) continue;
      const dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy || 1, d = Math.sqrt(d2), f = (K / d2) * cool;
      a.vx += (dx / d) * f; a.vy += (dy / d) * f;
    }
    for (const e of edges) {
      const a = byId.get(e.src), b = byId.get(e.dst);
      const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1, f = (d - L) * 0.012;
      a.vx += (dx / d) * f; a.vy += (dy / d) * f; b.vx -= (dx / d) * f; b.vy -= (dy / d) * f;
    }
    for (const n of nodes) {
      n.vx += (W / 2 - n.x) * 0.0015; n.vy += (H / 2 - n.y) * 0.0015;
      if (n.distance === 0) { n.x = W / 2; n.y = H / 2; continue; }
      n.x = Math.min(W - 52, Math.max(52, n.x + n.vx * 0.5)); n.y = Math.min(H - 46, Math.max(30, n.y + n.vy * 0.5));
      n.vx *= 0.6; n.vy *= 0.6;
    }
  }
}

// Greedy label placement: important labels first. Try below the node, then above; a label that would collide is hidden until hover or focus.
function placeLabels(nodes, W, rank) {
  const boxes = [];
  const clash = (b) => boxes.some((o) => b.x1 < o.x2 && b.x2 > o.x1 && b.y1 < o.y2 && b.y2 > o.y1);
  const order = [...nodes].sort((a, b) => rank(a) - rank(b));
  for (const n of order) {
    const w = n.label.length * 7.4 + 6, big = rank(n) === 0, r = big ? 17 : 14;
    const lx = Math.min(W - w / 2 - 4, Math.max(w / 2 + 4, n.x));
    const cands = [{ty: r + (big ? 25 : 22), y1: n.y + r + 6}, {ty: -r - 12, y1: n.y - r - 26}].map((c) => ({...c, x1: lx - w / 2, x2: lx + w / 2, y2: c.y1 + 20}));
    const hitsNode = (b) => nodes.some((o) => o !== n && o.x > b.x1 - 14 && o.x < b.x2 + 14 && o.y > b.y1 - 14 && o.y < b.y2 + 14);
    const ok = cands.find((b) => !clash(b) && !hitsNode(b));
    const pick = ok || cands[0];
    n.show = !!ok || rank(n) <= 1;
    n.dx = lx - n.x; n.ty = pick.ty;
    if (n.show) boxes.push(pick);
  }
}

function drawGraph(g, focusId, title) {
  $("#graph-title").textContent = title;
  const [W, H] = narrow.matches ? [400, 540] : [760, 520];
  const nodes = g.nodes.map((n) => ({...n})), edges = g.edges, tr = st.trace;
  nodes.forEach((n) => (n.label = n.name.length > 24 ? n.name.slice(0, 23) + "…" : n.name));
  layout(nodes, edges, W, H);
  placeLabels(nodes, W, (n) => (n.id === focusId ? 0 : tr && tr.nodes.has(n.id) ? 1 : st.hl.has(n.id) ? 2 : n.flags.length ? 3 : 4));
  const pos = new Map(nodes.map((n) => [n.id, n]));
  const edgeSvg = edges.map((e) => {
    const a = pos.get(e.src), b = pos.get(e.dst);
    const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1, r = 18;
    const [x1, y1, x2, y2] = [a.x + (dx / d) * r, a.y + (dy / d) * r, b.x - (dx / d) * (r + 5), b.y - (dy / d) * (r + 5)];
    const hot = tr && tr.edges.has(`${e.src}>${e.dst}`), long = d > 95;
    return `<g data-s="${esc(e.src)}" data-d="${esc(e.dst)}" data-long="${long ? 1 : 0}"><title>${esc(e.rel)}${e.note ? ": " + esc(e.note) : ""}</title>
      <line class="edge ${esc(e.rel)} ${hot ? "hot" : ""}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" marker-end="url(#${hot ? "arrow-hot" : "arrow"})"/>
      <text class="elabel ${hot ? "hot" : ""} ${hot && long ? "on" : ""}" x="${(x1 + x2) / 2}" y="${(y1 + y2) / 2 - 5}" text-anchor="middle">${esc(e.rel.toLowerCase().replace("_", " "))}</text></g>`;
  }).join("");
  const nodeSvg = nodes.map((n) => {
    const big = n.id === focusId, r = big ? 17 : 14;
    const cls = ["node", big ? "focus" : "", n.status === "superseded" ? "sup" : "", n.flags.length ? "flagged" : "", n.show ? "" : "nolabel",
      st.hl.has(n.id) ? "hl" : "", tr && tr.nodes.has(n.id) ? "tr" : ""].join(" ");
    return `<g class="${cls}" data-id="${esc(n.id)}" transform="translate(${n.x.toFixed(1)},${n.y.toFixed(1)})" tabindex="0" role="button"
      aria-label="${esc(n.kind)}: ${esc(n.name)}${n.status ? ", " + esc(n.status) : ""}${n.flags.length ? ", has warnings" : ""}">
      <title>${esc(n.kind)}: ${esc(n.name)}</title>${shape(n.kind, r)}<circle class="ring" r="${r + 7}"/>
      ${n.flags.length ? `<circle class="flagmark" cx="${r + 3}" cy="${-r - 3}" r="5"/>` : ""}
      <text x="${n.dx.toFixed(1)}" y="${n.ty}" text-anchor="middle">${esc(n.label)}</text></g>`;
  }).join("");
  const svg = $("#graph");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.classList.toggle("tracing", !!tr);
  svg.innerHTML = `<defs>${[["arrow", "#7b7b86"], ["arrow-hot", "#a78bfa"]].map(([id, c]) => `<marker id="${id}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="${id === "arrow" ? 6 : 5}" markerHeight="${id === "arrow" ? 6 : 5}" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="${c}"/></marker>`).join("")}</defs>${edgeSvg}${nodeSvg}`;
  svg.querySelectorAll(".node").forEach((el) => {
    const show = (on) => svg.querySelectorAll("g[data-s]").forEach((g) => {
      const hit = g.dataset.s === el.dataset.id || g.dataset.d === el.dataset.id;
      g.querySelector(".elabel").classList.toggle("on", on ? hit : !!g.querySelector(".hot") && g.dataset.long === "1");
      g.querySelector(".edge").classList.toggle("dim", on && !hit);
    });
    el.addEventListener("mouseenter", () => show(true)); el.addEventListener("mouseleave", () => show(false));
    el.addEventListener("focus", () => show(true)); el.addEventListener("blur", () => show(false));
  });
  const bar = $("#tracebar");
  bar.hidden = !tr;
  svg.closest(".graph-card").classList.toggle("tracing-on", !!tr);
  bar.innerHTML = tr ? `<span class="tl">Traced path</span><code title="${esc(tr.text)}">${esc(tr.text)}</code><button type="button" data-trace-clear>Clear trace</button>` : "";
}

/* ---------- panels ---------- */
const chips = (i) => [i.status && `<span class="chip s-${esc(i.status)}">${esc(i.status.replace(/_/g, " "))}</span>`,
  i.freshness && `<span class="chip ${esc(i.freshness.label)}" title="${esc(i.freshness.date)}">${esc(i.freshness.label)} ${i.freshness.age_days}d</span>`,
  ...(i.flags || []).map((f) => `<span class="chip flag">${esc(f.replace(/_/g, " "))}</span>`)].filter(Boolean).join("");
const badge = (k) => `<span class="badge" style="--c:${COLOR[k]}"><svg width="14" height="14" viewBox="-9 -9 18 18" aria-hidden="true">${shape(k, 6.5)}</svg>${esc(k)}</span>`;
const focusBtn = (i) => `<button class="link" data-focus="${esc(i.id)}">${esc(i.name)}</button>`;
const traceBtn = (i) => `<button class="actionbtn" data-trace="${esc(i.id)}" aria-pressed="${!!(st.trace && st.trace.id === i.id)}">Trace path</button>`;
const pathBlock = (i) => `<details><summary>Relationship path</summary><code>${esc(i.path_text)}</code></details>`;
const acts = (i) => `<div class="acts">${traceBtn(i)}${pathBlock(i)}</div>`;
const empty = (title, text) => `<div class="empty block"><strong>${esc(title)}</strong><span>${esc(text)}</span></div>`;
const warnCard = (w) => `<article class="warn-card sev-${esc(w.severity)}"><span class="sevtag">${esc(w.severity)}</span><strong>${esc(w.title)}</strong>
  <p>${esc(w.detail)}</p>${w.evidence.map((e) => `<code>${esc(e)}</code>`).join("")}
  <button class="actionbtn" data-warn="${esc(w.id)}">Show in graph</button></article>`;

function contextView(r) {
  const f = r.focus, shown = GROUPS.filter((g) => r[g].length);
  return `<div class="focus">${badge(f.kind)}<h2>${esc(f.name)}</h2> ${chips(f)}
    ${f.summary ? `<p>${esc(f.summary)}</p>` : ""}<p class="muted">${esc(r.matched)}</p></div>
    <p class="explain">${esc(r.explanation)}</p>
    ${r.alternatives.length ? `<p class="muted">Also matched: ${r.alternatives.map((a) => `<button class="link" data-focus="${esc(a.id)}">${esc(a.name)}</button>`).join(", ")}</p>` : ""}
    ${r.warnings.length ? `<div class="warnbox"><strong>${r.warnings.length} warning${r.warnings.length > 1 ? "s" : ""} touch this context</strong>${r.warnings.map((w) => `<div>${esc(w.title)}</div>`).join("")}</div>` : ""}
    ${shown.length ? shown.map((g) => `<h3>${g} <small>${r[g].length} of ${r.counts[g]}</small></h3><ul>${r[g].map((i) => `
      <li class="item">${focusBtn(i)} ${chips(i)}<p class="why">${esc(i.why)}</p>${acts(i)}</li>`).join("")}</ul>`).join("")
      : empty("Nothing connected yet", "No relationship leads out of this item. Link it to a person, document or decision to give it context.")}`;
}

function impactView(r) {
  const f = r.focus;
  return `<div class="focus">${badge(f.kind)}<h2>${esc(f.name)}</h2> ${chips(f)}</div><p class="explain">${esc(r.summary)}</p>
    ${r.owners.length ? `<h3>Who owns the downstream work</h3><table><tr><th>Person</th><th>Items</th><th>Open</th></tr>${r.owners.map((o) =>
      `<tr><td><button class="link" data-focus="${esc(o.id)}">${esc(o.name)}</button></td><td>${o.items.length}</td><td>${o.open}</td></tr>`).join("")}</table>` : ""}
    ${r.downstream.length ? `<h3>Downstream, nearest first</h3><ul>${r.downstream.map((i) => `
      <li class="item indent" style="--d:${i.distance - 1}">${badge(i.kind)} ${focusBtn(i)} ${chips(i)}<span class="dist">${i.distance} hop${i.distance > 1 ? "s" : ""}</span>
      <p class="why">Owner: ${i.owner ? esc(i.owner.name) + " (" + esc(i.owner.role) + ")" : "none recorded"}. ${esc(i.why)}</p>${acts(i)}</li>`).join("")}</ul>`
      : empty("Nothing downstream", "No recorded decision or action depends on this item, so changing it breaks nothing the memory knows about.")}`;
}

const contradicts = (i) => i.path.some((s) => s.rel === "CONTRADICTS");
function compareView(c) {
  const only = [...c.graph.only].sort((a, b) => contradicts(b) - contradicts(a));
  return `<div class="score-row" role="group" aria-label="Keyword ${c.flat.count} versus graph ${only.length} more">
      <div class="scorebox"><b>${c.flat.count}</b><span>found by keyword search</span></div>
      <div class="scorebox g"><b>+${only.length}</b><span>found only through relationships</span></div></div>
    <p class="explain">${esc(c.verdict)}</p>
    <div class="cols"><section><h3>Flat keyword search <small>${c.flat.count}</small></h3><p class="muted">${esc(c.flat.note)}</p>
      ${c.flat.items.length ? `<ul>${c.flat.items.map((i) => `<li class="item">${badge(i.kind)}<br>${esc(i.name)}</li>`).join("")}</ul>` : empty("No keyword matches", "Nothing mentions these words, which is exactly when connections matter.")}</section>
    <section><h3>Only the graph finds <small>${only.length}</small></h3>
      ${only.length ? `<ul>${only.map((i) => `<li class="item${contradicts(i) ? " contra" : ""}">${contradicts(i) ? `<span class="note">Contradiction on this path</span>` : ""}${badge(i.kind)} ${focusBtn(i)} ${chips(i)}<p class="why">${esc(i.why)}</p>${acts(i)}</li>`).join("")}</ul>` : empty("Graph adds nothing here", "Every connected item already matches by keyword.")}</section></div>`;
}

function healthView(ws) {
  return ws.length ? `<p class="explain">${ws.length} warning${ws.length > 1 ? "s" : ""}. Each one lists the relationship path that proves it.</p>${ws.map(warnCard).join("")}`
    : empty("Memory is healthy", "No contradicted claims, superseded decisions with open work, stale actions or orphans.");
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
  const tabs = [...document.querySelectorAll("[role=tab]")];
  tabs.forEach((t) => { const on = t.dataset.tab === st.tab; t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1; });
  $("#view").setAttribute("aria-labelledby", "tab-" + st.tab);
  const view = {context: () => st.recall && contextView(st.recall), impact: () => st.impact && impactView(st.impact),
    compare: () => st.compare && compareView(st.compare), health: () => healthView(st.health)}[st.tab]();
  $("#view").innerHTML = view || "";
  busy(false);
  renderGraph();
}
function trace(id) {
  const it = id && items().find((i) => i.id === id);
  st.trace = it ? {id, text: it.path_text, nodes: new Set(it.path.flatMap((s) => [s.from, s.to])),
    edges: new Set(it.path.map((s) => (s.forward ? `${s.from}>${s.to}` : `${s.to}>${s.from}`)))} : null;
  const y = window.scrollY;
  render();
  window.scrollTo(0, y);
  if (it) say("Tracing path to " + it.name);
}

/* ---------- actions ---------- */
async function load(q, opts = {}) {
  try {
    fail(null); busy(true);
    const recall = await api("/api/recall?q=" + encodeURIComponent(q));
    st.recall = recall; st.compare = null; st.query = recall.focus.name;
    st.impact = await api("/api/impact?q=" + encodeURIComponent(recall.focus.id));
    st.hl = new Set(opts.hl || []); st.trace = null;
    $("#q").value = recall.focus.name;
    if (opts.tab) st.tab = opts.tab;
    if (st.tab === "compare") await loadCompare();
    render();
    say(`Showing ${st.tab} for ${recall.focus.name}`);
    if (opts.trace) trace(opts.trace);
    else if (!opts.preset && $("#panel").getBoundingClientRect().top < 0) $("#panel").scrollIntoView();
  } catch (e) { fail(e); }
}
async function loadCompare(q = st.query) {
  st.compare = await api("/api/compare?q=" + encodeURIComponent(q));
}
async function setTab(tab) {
  try {
    fail(null);
    st.tab = tab; st.trace = null;
    if (tab === "compare" && !st.compare) { busy(true); await loadCompare(); }
    if (tab === "compare") st.hl = new Set(st.compare.graph.only.map((i) => i.id));
    render();
  } catch (e) { fail(e); }
}
async function runPreset(i) {
  const p = presets[i];
  if (!p) return;
  window.scrollTo(0, 0);  // a preset starts from the top so the question cards and the proof are in view
  document.querySelectorAll("[data-preset]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.preset === String(i)));
  $("#blurb").textContent = p.blurb;
  if (p.mode === "health") {
    const w = st.health[0];
    st.tab = "health";
    return w ? load(w.subject, {hl: w.ids, tab: "health", preset: true}) : render();
  }
  if (p.mode === "compare") {
    try {
      fail(null); busy(true);
      st.query = p.query; st.compare = await api("/api/compare?q=" + encodeURIComponent(p.query));
      st.recall = await api("/api/recall?q=" + encodeURIComponent(p.query));
      st.impact = await api("/api/impact?q=" + encodeURIComponent(st.recall.focus.id));
      st.tab = "compare"; $("#q").value = p.query;
      st.hl = new Set(st.compare.graph.only.map((x) => x.id));
      render(); trace(p.trace);
    } catch (e) { fail(e); }
    return;
  }
  await load(p.query, {tab: p.mode === "impact" ? "impact" : "context", trace: p.trace, preset: true});
}
async function refreshMeta() {
  try {
    const [s, ws] = await Promise.all([api("/api/stats"), api("/api/health")]);
    st.health = ws;
    $("#health-count").textContent = ws.length || "";
    const pill = (v, l, cls = "", c = "") => `<div class="stat ${cls}">${c ? `<i style="--c:${c}"></i>` : ""}<b>${esc(v)}</b><span>${l}</span></div>`;
    $("#stats").innerHTML = [pill(s.nodes, "nodes"), pill(s.relationships, "relationships"),
      ...Object.entries(s.labels).map(([k, v]) => pill(v, k === "Person" ? "people" : k.toLowerCase() + "s", "", COLOR[k])),
      pill(s.open_actions, "open actions"), pill(s.warnings, "warnings", "warn"), pill(s.as_of, "as of", "asof")].join("");
    return true;
  } catch (e) { fail(e); return false; }
}
async function fillProof() {  // the flat-vs-graph numbers go on the preset card so the proof is visible before any click
  const i = presets.findIndex((p) => p.mode === "compare");
  if (i < 0) return;
  try {
    const c = await api("/api/compare?q=" + encodeURIComponent(presets[i].query));
    document.querySelector(`[data-preset="${i}"] .score`).innerHTML = `<b>${c.flat.count}</b><small>keyword</small><b class="g">+${c.graph.only.length}</b><small>graph only</small>`;
  } catch (_) {}
}

document.addEventListener("click", (e) => {
  const c = (s) => e.target.closest(s);
  const f = c("[data-focus]"), t = c("[data-tab]"), w = c("[data-warn]"), n = c("#graph .node"), s = c("[data-sample]"), p = c("[data-preset]"), tr = c("[data-trace]");
  if (c("[data-trace-clear]")) trace(null);
  else if (f) load(f.dataset.focus, {tab: st.tab === "health" ? "context" : st.tab});
  else if (tr) trace(st.trace && st.trace.id === tr.dataset.trace ? null : tr.dataset.trace);
  else if (n) load(n.dataset.id, {tab: st.tab === "health" ? "context" : st.tab});
  else if (t) setTab(t.dataset.tab);
  else if (p) runPreset(+p.dataset.preset);
  else if (w) { const x = st.health.find((h) => h.id === w.dataset.warn); load(x.subject, {hl: x.ids, tab: "health"}); }
  else if (s) { const x = samples[+s.dataset.sample]; if (x.mode === "health") setTab("health"); else load(x.query, {tab: x.mode === "impact" ? "impact" : "context"}); }
});
document.addEventListener("keydown", (e) => {
  const n = e.target.closest && e.target.closest("#graph .node"), tab = e.target.closest && e.target.closest("[role=tab]");
  if (n && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); load(n.dataset.id, {tab: st.tab === "health" ? "context" : st.tab}); }
  else if (tab && ["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) {
    const tabs = [...document.querySelectorAll("[role=tab]")], i = tabs.indexOf(tab);
    const next = tabs[e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : (i + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length];
    e.preventDefault(); next.focus(); setTab(next.dataset.tab);
  } else if (/^[1-4]$/.test(e.key) && !e.ctrlKey && !e.metaKey && !e.altKey && !e.target.closest("input, textarea, select") && presets[+e.key - 1]) runPreset(+e.key - 1);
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
narrow.addEventListener("change", renderGraph);

(async function init() {
  const live = document.createElement("div");
  live.id = "status"; live.className = "sr"; live.setAttribute("role", "status");
  document.body.appendChild(live);
  $("#legend").innerHTML = Object.keys(COLOR).map((k) => `<span><svg width="16" height="16" viewBox="-10 -10 20 20" aria-hidden="true">${shape(k, 7)}</svg>${k}</span>`).join("");
  if (!(await refreshMeta())) return;
  [samples, presets] = await Promise.all([api("/api/samples"), api("/api/presets")]);
  $("#presets").innerHTML = presets.map((p, i) => {
    const [q, sub] = QUESTION[p.mode] || [p.label, ""];
    return `<button class="preset${p.mode === "compare" ? " proof" : ""}" data-preset="${i}" aria-pressed="false" aria-label="${i + 1}. ${esc(q)} ${esc(p.label)}">
      <kbd aria-hidden="true">${i + 1}</kbd><span class="q">${esc(q)}</span><span class="sub">${esc(sub)}</span>${p.mode === "compare" ? `<span class="score" aria-hidden="true"></span>` : ""}</button>`;
  }).join("");
  $("#samples").innerHTML += samples.map((s, i) => `<button class="chipbtn" data-sample="${i}">${esc(s.question)}</button>`).join("");
  runPreset(0);
  fillProof();
})();
