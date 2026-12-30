// CreatorOne Control dashboard. Plain JavaScript, no outside libraries or CDNs.
const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-C1-Request": "1" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  if (r.status === 401) { showLogin(); throw new Error("signed out"); }
  return r.json();
}
const TABS = { Overview: overview, Git: git, Models: models, Vectors: vectors, "RISC-V": riscv, "Remote Access": remote, Workstations: workstations, MicroVMs: microvms, "Windows host": winhostView, Jobs: jobsView, Logs: logs, Audit: auditView };
let ROLE = "owner";
let current = "Overview";
function showLogin() { $("#app").hidden = true; $("#login").hidden = false; }
function tabs() {
  $("#tabs").innerHTML = Object.keys(TABS).map((t) => `<button class="${t === current ? "on" : ""}" data-t="${t}">${t}</button>`).join("");
  document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => { current = b.dataset.t; render(); }));
}
async function render() {
  if (ROLE !== "owner") { $("#tabs").innerHTML = ""; $("#view").innerHTML = "Loading…"; try { await myWorkstations(); } catch (e) { $("#view").textContent = e.message; } return; }
  tabs(); $("#view").innerHTML = "Loading…"; try { await TABS[current](); } catch (e) { $("#view").textContent = e.message; }
}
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
  const mv = g.move ? `<h3>Moved from GitHub</h3><p>${g.move.finished ? "Switch-over done: CreatorOne Git is the main copy." : "Catching up with GitHub every 15 minutes until the switch-over (GitHub is only read)."} Last run ${esc(g.move.at)}: ${g.move.all_match ? '<span class="ok">every moved branch is the same as GitHub</span>' : '<span class="bad">some branches differ</span>'}.</p>
    ${table(["Repo", "Branches", "Tags", "Same as GitHub", "Changed only here"], g.move.repos.map((r) => [esc(r.repo), esc(r.branches), esc(r.tags), esc(r.same) + " of " + esc(r.of), esc(r.kept_here.join(", "))]))}
    ${g.move.bridge ? `<p>Bridge for Claude, last run: ${esc(g.move.bridge.in)} Claude branches came in from GitHub, ${esc(g.move.bridge.out)} branches and tags went back to GitHub.${g.move.bridge.waiting_for ? ' <span class="bad">Waiting for: ' + esc(g.move.bridge.waiting_for) + "</span>" : ""}${g.move.bridge.kept.length ? " Left as they are (moved on both sides): " + esc(g.move.bridge.kept.join(", ")) : ""}</p>` : ""}
    ${g.move.deploy_key ? `<p>This server's GitHub deploy key (add it once to the GitHub repo's deploy keys, with write access, so changes go back to GitHub after the switch-over):</p><pre>${esc(g.move.deploy_key)}</pre>` : ""}` : "";
  $("#view").innerHTML = `${mv}<h3>Repositories</h3>${table(["Repo", "Private", "Size", "Branches", "Protected", "Latest commits"],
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
async function riscv() {
  const r = await api("/api/riscv");
  const st = (j) => j.state !== "done" ? esc(j.state) : j.ok ? '<span class="ok">passed</span>' : '<span class="bad">failed</span>';
  const sum = (j) => {
    const x = j.result || {};
    if (x.simulators) return Object.entries(x.simulators).map(([k, v]) => `${esc(k)} ${esc(v.passed)}/${esc(v.tests)}`).join(", ") + (x.mutants ? `; planted bugs caught ${x.mutants.filter((m) => m.caught).length}/${x.mutants.length}` : "");
    if (x.logic_cells) return `${esc(x.logic_cells)} logic cells, about ${esc(x.fmax_mhz_estimate)} MHz (${esc(x.target)})`;
    if (x.tests) return x.tests.map((t) => `${esc(t.test)} ${t.pass ? "pass" : "FAIL"}`).join(", ");
    return esc(j.error || "");
  };
  $("#view").innerHTML = `<p>${esc(r.note)}</p>
    <p>Lab ${r.lab_ok ? '<span class="ok">running</span>' : '<span class="bad">not running</span>'}.</p>
    <h3>Run</h3><select id="rk">${Object.entries(r.kinds).map(([k, v]) => `<option value="${esc(k)}" title="${esc(v)}">${esc(k)}</option>`).join("")}</select>
    <input id="rref" placeholder="branch" value="main" size="14"> <button class="act" id="rgo">Run</button> <span id="rmsg"></span>
    <h3>Runs</h3>${table(["#", "What", "Branch", "By", "Result", "Summary", "Time", ""], r.jobs.map((j) => [esc(j.id), esc(j.kind), esc(j.params.ref), esc(j.by), st(j), sum(j),
      j.seconds ? esc(j.seconds) + " s" : "", `<button class="act" data-rj="${esc(j.id)}">Open</button>`]))}
    <div id="rjob"></div>`;
  $("#rk").onchange = () => { $("#rref").value = $("#rk").value === "ibex-sim" ? "master" : "main"; };
  $("#rgo").onclick = async () => { const x = await api("/api/riscv/run", { kind: $("#rk").value, ref: $("#rref").value }); $("#rmsg").textContent = x.id ? "Queued as run " + x.id : x.error; };
  document.querySelectorAll("[data-rj]").forEach((b) => (b.onclick = async () => {
    const id = b.dataset.rj, x = await api("/api/riscv/job?id=" + id);
    $("#rjob").innerHTML = `<h3>Run ${esc(id)}</h3><button class="act" data-ai="report">AI: verification report</button>
      <button class="act" data-ai="diagnose">AI: what went wrong</button> <button class="act" data-ai="tests">AI: more tests to add</button>
      <pre id="rai"></pre><pre>${esc(JSON.stringify(x.job && x.job.result, null, 1))}</pre><pre>${esc(x.log.join("\n"))}</pre>`;
    document.querySelectorAll("[data-ai]").forEach((a) => (a.onclick = async () => {
      $("#rai").textContent = "Asking the local model…";
      const y = await api("/api/riscv/ai", { id: Number(id), task: a.dataset.ai });
      $("#rai").textContent = y.ok ? y.label + "\n\n" + y.text : y.error;
    }));
  }));
}
async function remote() {
  const r = await api("/api/remote");
  const ago = (t) => (t ? new Date(t * 1000).toLocaleString() : "");
  $("#view").innerHTML = `<p>${esc(r.note)}</p>
    <div class="grid">
      <div class="card"><h3>ID server</h3><div class="big">${okb(r.id_server_ok)}</div></div>
      <div class="card"><h3>Relay</h3><div class="big">${okb(r.relay_ok)}</div></div>
      <div class="card"><h3>Gate</h3><div class="big">${okb(r.gate_ok)}</div>up ${esc(r.uptime_s)} s</div>
      <div class="card"><h3>Sessions</h3><div class="big">${esc((r.active || []).length)} open</div>${esc(r.sessions_total)} let through, ${esc(r.refused)} refused</div>
    </div>
    <p>Server key for client set-up: <code>${esc(r.server_key)}</code></p>
    <h3>Devices</h3>${table(["ID", "Name", "Role", "Address", "Workstation", "Approved", "By", ""], r.devices.map((d) => [esc(d.id),
      `<input data-nm="${esc(d.id)}" value="${esc(d.name)}" size="14">`, `<select data-rl="${esc(d.id)}">${["target", "controller"].map((x) => `<option ${d.role === x ? "selected" : ""}>${x}</option>`).join("")}</select>`,
      esc(d.ip), esc(d.workstation || ""), d.approved ? '<span class="ok">approved</span>' : '<span class="bad">not approved</span>', esc(d.authorized_by || ""),
      d.approved ? `<button class="act" data-rv="${esc(d.id)}">Revoke</button>` : `<button class="act" data-ap="${esc(d.id)}">Approve</button>`]))}
    <h3>Open sessions</h3>${table(["Device", "Address", "Seconds", "Sent", "Received"], (r.active || []).map((a) => [esc(a.device), esc(a.ip), esc(a.seconds), esc(a.bytes_up), esc(a.bytes_down)]))}
    <h3>Security log</h3>${table(["When", "Event", "Device", "Address", "Detail"], r.log.map((e) => [esc(ago(e.time)), esc(e.event), esc(e.device || ""), esc(e.ip || ""), esc(e.reason || (e.seconds ? e.seconds + " s" : ""))]))}`;
  const set = (id, ok) => api("/api/remote/authorize", { id, authorized: ok, name: document.querySelector(`[data-nm="${id}"]`).value, role: document.querySelector(`[data-rl="${id}"]`).value }).then(render);
  document.querySelectorAll("[data-ap]").forEach((b) => (b.onclick = () => set(b.dataset.ap, true)));
  document.querySelectorAll("[data-rv]").forEach((b) => (b.onclick = () => confirm("Revoke " + b.dataset.rv + "? Its open sessions close at once.") && set(b.dataset.rv, false)));
}
async function workstations() {
  const w = await api("/api/ws");
  if (!w.ok) { $("#view").textContent = w.error || "Workstation manager unavailable"; return; }
  const c = w.capacity;
  $("#view").innerHTML = `<div class="grid">
      <div class="card"><h3>Host</h3><div class="big">${esc(c.host_ram_gb)} GB, ${esc(c.host_cpus)} cores</div>virtualization ${c.kvm ? '<span class="ok">available</span>' : '<span class="bad">not available</span>'}</div>
      <div class="card"><h3>Kept for other services</h3><div class="big">${esc(c.reserved_ram_gb)} GB, ${esc(c.reserved_cpus)} cores</div></div>
      <div class="card"><h3>Free for workstations</h3><div class="big">${esc(c.free_ram_gb)} GB, ${esc(c.free_cpus)} cores</div></div>
    </div>
    <h3>Workstations</h3>${table(["Name", "Windows", "Size", "User", "State", "Now", "CPU / RAM", "Disk used", "Remote", ""], w.workstations.map((x) => [
      `<a href="${esc(x.screen_url)}" target="_blank" rel="noopener">${esc(x.name)}</a>`, esc(x.version_name), `${esc(x.ram)}, ${esc(x.cpus)} cores, ${esc(x.disk)}`,
      `<input data-us="${esc(x.name)}" value="${esc(x.user)}" size="10">`, esc(x.state), esc(x.phase || ""),
      x.usage ? `${esc(x.usage.cpu_cores_used)} cores / ${esc(x.usage.ram_used_gb)} GB` : "", x.storage_used_gb != null ? esc(x.storage_used_gb) + " GB" : "",
      x.remote ? `${esc(x.remote.id)} ${x.remote.approved ? '<span class="ok">approved</span>' : '<span class="bad">not approved</span>'}` : "not registered",
      ["start", "stop", "restart"].map((a) => `<button class="act" data-wa="${a}" data-wn="${esc(x.name)}">${a}</button>`).join(" ") +
      ` <button class="act" data-ws="${esc(x.name)}">Passwords</button> <button class="act" data-wd="${esc(x.name)}">Delete</button>`]))}
    <pre id="wout"></pre>
    <h3>New workstation</h3>
    <input id="wn" placeholder="name, e.g. dev-1" size="12"> <select id="wv">${Object.entries(w.versions).map(([k, v]) => `<option value="${esc(k)}" ${k === "11l" ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>
    RAM <input id="wr" value="4" size="2"> GB, cores <input id="wc" value="2" size="2">, disk <input id="wk" value="64" size="3"> GB, user <input id="wu" size="10">
    <button class="act" id="wgo">Create</button>`;
  const out = (x) => ($("#wout").textContent = JSON.stringify(x, null, 1));
  $("#wgo").onclick = async () => { out(await api("/api/ws/create", { name: $("#wn").value, version: $("#wv").value, ram_gb: Number($("#wr").value), cpus: Number($("#wc").value), disk_gb: Number($("#wk").value), user: $("#wu").value })); render(); };
  document.querySelectorAll("[data-wa]").forEach((b) => (b.onclick = async () => { out(await api(`/api/ws/${b.dataset.wn}/${b.dataset.wa}`, {})); render(); }));
  document.querySelectorAll("[data-us]").forEach((i) => (i.onchange = async () => out(await api(`/api/ws/${i.dataset.us}/assign`, { user: i.value }))));
  document.querySelectorAll("[data-ws]").forEach((b) => (b.onclick = async () => out(await api(`/api/ws/${b.dataset.ws}/secrets`, {}))));
  document.querySelectorAll("[data-wd]").forEach((b) => (b.onclick = async () => { if (confirm("Delete " + b.dataset.wd + "? Its disk is kept.")) { out(await api(`/api/ws/${b.dataset.wd}/delete`, {})); render(); } }));
}
async function microvms() {
  const m = await api("/api/microvms");
  if (!m.ok) { $("#view").textContent = m.error || "microVM manager unavailable"; return; }
  const c = m.capacity;
  $("#view").innerHTML = `<div class="grid">
      <div class="card"><h3>Engine</h3><div class="big">${esc(m.firecracker || "")}</div>KVM ${m.kvm ? '<span class="ok">available</span>' : '<span class="bad">not available</span>'}</div>
      <div class="card"><h3>RAM for microVMs</h3><div class="big">${esc(c.mem_used_mb)} of ${esc(c.mem_mb)} MB</div></div>
      <div class="card"><h3>vCPUs</h3><div class="big">${esc(c.vcpus_used)} of ${esc(c.vcpus)}</div></div>
    </div>
    <h3>MicroVMs</h3>${table(["Name", "Size", "Can reach", "State", "Address", "RAM / CPU time", "Snapshots", ""], m.microvms.map((x) => [
      esc(x.name), `${esc(x.vcpus)} vCPU, ${esc(x.mem_mb)} MB, ${esc(x.disk_gb)} GB`,
      ["git", "ai"].map((p) => `<label><input type="checkbox" data-mp="${esc(x.name)}" value="${p}" ${x.policy.includes(p) ? "checked" : ""}> ${p}</label>`).join(" "),
      esc(x.state), esc(x.ip), x.stats.mem_mb != null ? `${esc(x.stats.mem_mb)} MB / ${esc(x.stats.cpu_s)} s` : "",
      `<select data-ms="${esc(x.name)}">${x.snapshots.map((t) => `<option>${esc(t)}</option>`).join("")}</select>`,
      ["start", "stop", "restart", "snapshot"].map((a) => `<button class="act" data-ma="${a}" data-mn="${esc(x.name)}">${a}</button>`).join(" ") +
      ` <button class="act" data-mr="${esc(x.name)}">Restore</button> <button class="act" data-mj="${esc(x.name)}">RISC-V test</button> <button class="act" data-md="${esc(x.name)}">Delete</button>`]))}
    <div>Run in <select id="mxn">${m.microvms.map((x) => `<option>${esc(x.name)}</option>`).join("")}</select> <input id="mxc" size="50" placeholder="command, e.g. uname -a"> <button class="act" id="mxgo">Run</button></div>
    <pre id="mout"></pre>
    <h3>New microVM</h3>
    <input id="mn" placeholder="name, e.g. job-1" size="12"> vCPUs <input id="mc" value="1" size="2"> RAM <input id="mm" value="512" size="5"> MB, disk <input id="md" value="2" size="2"> GB,
    can reach <label><input type="checkbox" id="mg"> Git</label> <label><input type="checkbox" id="mai"> AI</label> <button class="act" id="mgo">Create and start</button>`;
  const out = (x) => ($("#mout").textContent = JSON.stringify(x, null, 1));
  $("#mgo").onclick = async () => { out(await api("/api/microvms/create", { name: $("#mn").value, vcpus: Number($("#mc").value), mem_mb: Number($("#mm").value), disk_gb: Number($("#md").value), policy: [$("#mg").checked && "git", $("#mai").checked && "ai"].filter(Boolean) })); render(); };
  document.querySelectorAll("[data-ma]").forEach((b) => (b.onclick = async () => { out(await api(`/api/microvms/${b.dataset.mn}/${b.dataset.ma}`, {})); render(); }));
  document.querySelectorAll("[data-mr]").forEach((b) => (b.onclick = async () => { const t = document.querySelector(`[data-ms="${b.dataset.mr}"]`).value; if (t) { out(await api(`/api/microvms/${b.dataset.mr}/restore`, { snapshot: t })); render(); } }));
  document.querySelectorAll("[data-mj]").forEach((b) => (b.onclick = async () => out(await api(`/api/microvms/${b.dataset.mj}/riscv`, { random: 1000 }))));
  document.querySelectorAll("[data-md]").forEach((b) => (b.onclick = async () => { if (confirm("Delete " + b.dataset.md + " and its disk and snapshots?")) { out(await api(`/api/microvms/${b.dataset.md}/delete`, {})); render(); } }));
  document.querySelectorAll("[data-mp]").forEach((i) => (i.onchange = async () => out(await api(`/api/microvms/${i.dataset.mp}/policy`, { policy: [...document.querySelectorAll(`[data-mp="${i.dataset.mp}"]:checked`)].map((e) => e.value) }))));
  $("#mxgo").onclick = async () => out(await api(`/api/microvms/${$("#mxn").value}/exec`, { command: $("#mxc").value }));
}
async function winhostView() {
  const h = await api("/api/winhost");
  if (!h.configured) { $("#view").innerHTML = "This platform is not running on a Windows machine. On Windows, the CreatorOne Windows installer connects this tab."; return; }
  if (!h.ok) { $("#view").textContent = h.error || "Windows host agent unavailable"; return; }
  const r = h.resources || {};
  $("#view").innerHTML = `<div class="grid">
      <div class="card"><h3>Windows</h3><div class="big">${esc(h.windows)}</div>${esc(h.cpus)} cores, ${esc(h.ram_gb)} GB RAM</div>
      <div class="card"><h3>Linux engine</h3><div class="big">${esc(h.backends.wsl)}</div>Hyper-V: ${esc(h.backends.hyperv)}; nested KVM: ${esc(h.backends.kvm_in_engine)}</div>
      <div class="card"><h3>Limit for all Linux environments</h3><div class="big">${esc(r.memory || "Windows default")}, ${esc(r.processors || "all")} cores</div>
        RAM <input id="hr" size="4" placeholder="16GB"> cores <input id="hp" size="2"> <button class="act" id="hgo">Set</button></div>
    </div>
    <h3>Linux environments</h3>${table(["Name", "State", "WSL", "Default", ""], h.environments.map((e) => [esc(e.name), esc(e.state), esc(e.version), e.default ? "yes" : "",
      ["start", "stop", "export", "delete"].map((a) => `<button class="act" data-ha="${a}" data-hn="${esc(e.name)}">${a}</button>`).join(" ")]))}
    New environment <input id="hn" size="12" placeholder="name"> from <select id="hs">${(h.images || []).map((i) => `<option>${esc(i)}</option>`).join("")}</select> <button class="act" id="hcreate">Create</button>
    <h3>Containers</h3>${table(["Name", "Image", "State", "Compose project", ""], (h.containers || []).map((c) => [esc(c.name), esc(c.image), esc(c.state), esc(c.project || ""),
      ["start", "stop", "restart", "logs"].map((a) => `<button class="act" data-ca="${a}" data-cn="${esc(c.name)}">${a}</button>`).join(" ")]))}
    <h3>Compose projects</h3>${table(["Project", "Folder", "Services", ""], (h.compose || []).map((p) => [esc(p.name), esc(p.dir), esc(p.services), `<button class="act" data-pd="${esc(p.dir)}">down</button> <button class="act" data-pu="${esc(p.dir)}">up</button>`]))}
    <h3>Volumes and networks</h3>${table(["Volumes", "Networks"], [[esc((h.volumes || []).join(", ")), esc((h.networks || []).join(", "))]])}
    <h3>Hyper-V machines</h3>${(h.hyperv_vms || []).length ? table(["Name", "State", "RAM", ""], h.hyperv_vms.map((v) => [esc(v.name), esc(v.state), esc(v.memory_mb) + " MB",
      ["start", "stop", "checkpoint"].map((a) => `<button class="act" data-va="${a}" data-vn="${esc(v.name)}">${a}</button>`).join(" ")])) : "none (or Hyper-V is off on this Windows)"}
    <pre id="hout"></pre>`;
  const out = (x) => ($("#hout").textContent = JSON.stringify(x, null, 1));
  const go = async (k, b) => { out(await api("/api/winhost/" + k, b)); render(); };
  $("#hgo").onclick = () => go("resources", { memory: $("#hr").value, processors: $("#hp").value });
  $("#hcreate").onclick = () => go("env/create", { name: $("#hn").value, image: $("#hs").value });
  document.querySelectorAll("[data-ha]").forEach((b) => (b.onclick = () => (b.dataset.ha !== "delete" || confirm("Delete " + b.dataset.hn + " and its files?")) && go("env/" + b.dataset.ha, { name: b.dataset.hn })));
  document.querySelectorAll("[data-ca]").forEach((b) => (b.onclick = () => b.dataset.ca === "logs" ? api("/api/winhost/logs", { name: b.dataset.cn }).then(out) : go("docker/action", { name: b.dataset.cn, action: b.dataset.ca })));
  document.querySelectorAll("[data-pd]").forEach((b) => (b.onclick = () => go("compose/down", { dir: b.dataset.pd })));
  document.querySelectorAll("[data-pu]").forEach((b) => (b.onclick = () => go("compose/up", { dir: b.dataset.pu })));
  document.querySelectorAll("[data-va]").forEach((b) => (b.onclick = () => go("hyperv/action", { name: b.dataset.vn, action: b.dataset.va })));
}
async function myWorkstations() {
  const m = await api("/api/ws/mine");
  $("#view").innerHTML = `<h3>Your Windows workstations</h3>${table(["Name", "Windows", "State", ""], m.workstations.map((x) => [esc(x.name), esc(x.version_name), esc(x.state),
    `<a href="https://${esc(x.name)}.ws.${esc(m.domain)}/" target="_blank" rel="noopener">Open</a>`]))}`;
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
  ROLE = j.role || "owner";
  start(j.user);
};
$("#out").onclick = async () => { await api("/api/logout", {}); showLogin(); };
function start(user) { $("#login").hidden = true; $("#app").hidden = false; $("#who").textContent = user; render(); setInterval(() => current === "Overview" && render(), 15000); }
fetch("/api/overview").then((r) => (r.ok ? r.json().then(() => start("")) : r.status === 403 ? ((ROLE = "ws-user"), start("")) : showLogin()));
