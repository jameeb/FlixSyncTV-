// CreatorOne Control dashboard. Plain JavaScript, no outside libraries or CDNs.
const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-C1-Request": "1" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  if (r.status === 401) { showLogin(); throw new Error("signed out"); }
  return r.json();
}
const TABS = { Overview: overview, Git: git, Models: models, Vectors: vectors, Jobs: jobsView, Logs: logs, Audit: auditView };
let current = "Overview";
function showLogin() { $("#app").hidden = true; $("#login").hidden = false; }
function tabs() {
  $("#tabs").innerHTML = Object.keys(TABS).map((t) => `<button class="${t === current ? "on" : ""}" data-t="${t}">${t}</button>`).join("");
  document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => { current = b.dataset.t; render(); }));
}
async function render() { tabs(); $("#view").innerHTML = "Loading…"; try { await TABS[current](); } catch (e) { $("#view").textContent = e.message; } }
const table = (head, rows) => `<table><tr>${head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</table>`;
const okb = (v) => (v ? `<span class="ok">OK</span>` : `<span class="bad">DOWN</span>`);

async function overview() {
  const o = await api("/api/overview");
  const h = o.host, b = o.backups;
  $("#view").innerHTML = `<div class="grid">
    <div class="card"><h3>CPU</h3><div class="big">${esc(h.cpu_pct ?? "…")}%</div>${esc(h.cpus)} cores, load ${esc(h.load_1m)}</div>
    <div class="card"><h3>Memory</h3><div class="big">${esc(h.ram_used_gb)} / ${esc(h.ram_total_gb)} GB</div></div>
    <div class="card"><h3>Last backup</h3><div class="big">${esc(b.latest || "none yet")}</div>${b.mb ? esc(b.mb) + " MB, " + esc(b.seconds) + " s" : ""}</div>
    <div class="card"><h3>Dashboard audit chain</h3><div class="big">${o.audit_ok ? '<span class="ok">intact</span>' : '<span class="bad">BROKEN</span>'}</div></div>
  </div>
  <h3>Services</h3>${table(["Service", "Health", "Version", "Response"], o.services.map((s) => [esc(s.name), okb(s.ok), esc(s.version || ""), esc(s.ms) + " ms"]))}
  <h3>Storage</h3>${table(["Volume", "Free", "Size"], Object.entries(h.disks || {}).map(([k, v]) => [esc(k), esc(v.free_gb) + " GB", esc(v.total_gb) + " GB"]))}`;
}
async function git() {
  const g = await api("/api/git");
  $("#view").innerHTML = `<h3>Repositories</h3>${table(["Repo", "Private", "Size", "Branches", "Protected", "Latest commits"],
    g.repos.map((r) => [esc(r.repo), r.private ? "yes" : "public", esc(r.size_mb) + " MB", esc(r.branches), esc(r.protected_rules.join(", ")),
      r.recent.map((c) => `${esc(c.sha)} ${esc(c.msg)}`).join("<br>")]))}
    <h3>People</h3>${table(["Account", "Admin", "Active"], g.users.map((u) => [esc(u.login), u.admin ? "yes" : "", u.active ? "yes" : "no"]))}
    <h3>Teams</h3>${table(["Team", "Permission"], g.teams.map((t) => [esc(t.name), esc(t.permission)]))}`;
}
async function models() {
  const m = await api("/api/models");
  $("#view").innerHTML = `<p>Default model: <b>${esc(m.default || "not set")}</b>. Models run on the CPU through the local runtime; nothing is sent outside.</p>
    ${table(["Model", "Size", "Parameters", "Quantization", "", ""], m.models.map((x) => [esc(x.name), esc(x.size_mb) + " MB", esc(x.parameters), esc(x.quantization),
      `<button class="act" data-test="${esc(x.name)}">Test</button> <button class="act" data-def="${esc(x.name)}">Make default</button>`,
      `<button class="act" data-del="${esc(x.name)}">Remove</button>`]))}
    <h3>Loaded in memory</h3>${table(["Model", "RAM", "Unloads at"], m.loaded.map((x) => [esc(x.name), esc(x.ram_mb) + " MB", esc(x.until)]))}
    <h3>Download a model</h3><input id="mname" placeholder="e.g. qwen2.5:0.5b"> <button class="act" id="pull">Download</button>
    <pre id="mout"></pre>`;
  $("#pull").onclick = async () => { const r = await api("/api/models/pull", { name: $("#mname").value }); $("#mout").textContent = "Started job run " + r.run + ". See Jobs."; };
  document.querySelectorAll("[data-test]").forEach((b) => (b.onclick = async () => { $("#mout").textContent = "Running…"; $("#mout").textContent = JSON.stringify(await api("/api/models/test", { name: b.dataset.test }), null, 1); }));
  document.querySelectorAll("[data-def]").forEach((b) => (b.onclick = async () => { await api("/api/models/default", { name: b.dataset.def }); render(); }));
  document.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => { if (confirm("Remove " + b.dataset.del + "?")) { await api("/api/models/delete", { name: b.dataset.del }); render(); } }));
}
async function vectors() {
  const v = await api("/api/vectors");
  $("#view").innerHTML = `<h3>Vector collections</h3>${table(["Collection", "Points", "Status"], v.collections.map((c) => [esc(c.name), esc(c.points), esc(c.status)]))}`;
}
async function jobsView() {
  const j = await api("/api/jobs");
  $("#view").innerHTML = `${table(["Job", "When", "What it does", "Last run", ""], j.jobs.map((x) => [esc(x.name), esc(x.every), esc(x.about),
    x.last ? (x.last.ok ? '<span class="ok">ok</span>' : x.last.finished ? '<span class="bad">failed</span>' : "running") : "never",
    `<button class="act" data-run="${esc(x.name)}">Run now</button>`]))}
    <h3>Recent runs</h3>${table(["#", "Job", "By", "Result", "Detail"], j.runs.map((r) => [esc(r.id), esc(r.job), esc(r.actor),
      r.finished ? (r.ok ? '<span class="ok">ok</span>' : '<span class="bad">failed</span>') : "running", `<code>${esc(JSON.stringify(r.detail))}</code>`]))}`;
  document.querySelectorAll("[data-run]").forEach((b) => (b.onclick = async () => { await api("/api/jobs/run", { name: b.dataset.run }); render(); }));
}
async function logs() {
  $("#view").innerHTML = `<select id="src"><option>control</option><option>gitea</option><option>caddy</option></select> <button class="act" id="ld">Show</button><pre id="lg"></pre>`;
  $("#ld").onclick = async () => { const r = await api("/api/logs?source=" + $("#src").value + "&lines=300"); $("#lg").textContent = r.lines.join("\n"); };
}
async function auditView() {
  const a = await api("/api/audit");
  $("#view").innerHTML = `<p>Chain ${a.chain_ok ? '<span class="ok">verifies</span>' : '<span class="bad">does not verify</span>'}, ${esc(a.events)} events.</p>
    ${table(["#", "When", "Who", "Action", "Detail"], a.recent.reverse().map((e) => [esc(e.id), esc(new Date(e.time * 1000).toLocaleString()), esc(e.actor), esc(e.action), `<code>${esc(JSON.stringify(e.detail))}</code>`]))}`;
}
$("#go").onclick = async () => {
  const r = await fetch("/api/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ user: $("#u").value, password: $("#p").value }) });
  const j = await r.json();
  if (!r.ok) { $("#lerr").textContent = j.error; return; }
  start(j.user);
};
$("#out").onclick = async () => { await api("/api/logout", {}); showLogin(); };
function start(user) { $("#login").hidden = true; $("#app").hidden = false; $("#who").textContent = user; render(); setInterval(() => current === "Overview" && render(), 15000); }
fetch("/api/overview").then((r) => (r.ok ? r.json().then(() => start("")) : showLogin()));
