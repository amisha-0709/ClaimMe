"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const st = (s) => `<span class="st ${esc(s)}">${esc(s)}</span>`;
async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { "content-type": "application/json" }, ...opts });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail || body));
  return body;
}
const S = { campaign: null, versionId: null, runId: null, personas: {}, questions: {}, arenaRuns: [], poll: null };

// ---------- tabs ----------
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
function showTab(t) {
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === t));
  document.querySelectorAll("[role=tabpanel]").forEach((p) => (p.hidden = p.id !== "tab-" + t));
  if (t === "atlas") renderAtlas();
  if (t === "arena") loadArenaRuns();
  if (t === "versions") renderVersions();
}

// ---------- health ----------
async function health() {
  const h = await api("/api/health");
  $("#health").textContent = `${h.live_llm ? "LIVE " + h.model : "OFFLINE (heuristic extractor; Arena/repair disabled)"} · policy ${h.policy_snapshot} · spent $${h.spent_usd}/${h.budget_usd}`;
}

// ---------- campaigns ----------
$("#load-sample").onclick = async () => {
  const s = await api("/api/fixtures/sample"); const f = $("#campaign-form");
  f.name.value = s.name; f.channel.value = s.channel; f.copy.value = s.copy;
  f.product_facts.value = JSON.stringify(s.product_facts, null, 2); f.evidence.value = JSON.stringify(s.evidence, null, 2);
  f.querySelectorAll("[name=markets]").forEach((c) => (c.checked = s.markets.includes(c.value)));
  f.material_connection.checked = !!s.sponsorship.material_connection; f.dataset.label = s._label;
};
$("#campaign-form").onsubmit = async (e) => {
  e.preventDefault(); const f = e.target; $("#form-error").textContent = "";
  try {
    const body = {
      name: f.name.value, product_category: "consumer_saas_subscription", channel: f.channel.value,
      markets: [...f.querySelectorAll("[name=markets]:checked")].map((c) => c.value),
      sponsorship: { material_connection: f.material_connection.checked }, copy: f.copy.value,
      product_facts: f.product_facts.value.trim() ? JSON.parse(f.product_facts.value) : {},
      evidence: f.evidence.value.trim() ? JSON.parse(f.evidence.value) : [], data_label: f.dataset.label || null,
    };
    const r = await api("/api/campaigns", { method: "POST", body: JSON.stringify(body) });
    await selectCampaign(r.campaign.id, r.version.id); await listCampaigns(); showTab("pipeline");
  } catch (err) { $("#form-error").textContent = err.message; }
};
async function listCampaigns() {
  const cs = await api("/api/campaigns");
  $("#campaign-list").innerHTML = cs.map((c) => `<li tabindex="0" data-id="${c.id}" aria-current="${S.campaign?.id === c.id}">
    <strong>${esc(c.name)}</strong> <span class="hash">${c.id}</span><br><span class="note">${esc(JSON.parse(c.markets).join(", "))} · ${esc(c.channel)} ${c.data_label ? "· synthetic" : ""}</span></li>`).join("") || "<li class='note'>None yet.</li>";
  $("#campaign-list").querySelectorAll("li[data-id]").forEach((li) => {
    const go = () => selectCampaign(li.dataset.id).then(() => showTab("pipeline"));
    li.onclick = go; li.onkeydown = (e) => e.key === "Enter" && go();
  });
}
async function selectCampaign(id, versionId) {
  S.campaign = await api("/api/campaigns/" + id);
  const vs = S.campaign.versions; S.versionId = versionId || vs[vs.length - 1].id;
  await selectVersion(S.versionId);
}
async function selectVersion(vid) {
  S.versionId = vid; const v = S.campaign.versions.find((x) => x.id === vid);
  $("#pipe-title").textContent = `Pipeline — v${v.seq} [${v.market_branch}] ${v.content_hash}`;
  const gate = v.gate; S.runId = gate.latest_run_id;
  if (S.runId) await showRun(S.runId); else { $("#checks").innerHTML = ""; $("#events").innerHTML = ""; $("#stages").innerHTML = ""; $("#annotated").textContent = (await api("/api/versions/" + vid)).copy; }
}

// ---------- pipeline ----------
$("#run-btn").onclick = async () => {
  if (!S.versionId) return alert("Create or select a campaign first.");
  try {
    const r = await api("/api/runs", { method: "POST", body: JSON.stringify({ version_id: S.versionId, mode: $("#run-mode").value, idempotency_key: crypto.randomUUID() }) });
    S.runId = r.id; pollRun(r.id);
  } catch (e) { alert(e.message); }
};
function pollRun(rid) {
  clearInterval(S.poll);
  const tick = async () => { const r = await showRun(rid); if (["completed", "error"].includes(r.status)) { clearInterval(S.poll); S.campaign = await api("/api/campaigns/" + S.campaign.id); health(); } };
  tick(); S.poll = setInterval(tick, 800);
}
async function showRun(rid) {
  const [r, ev, v] = await Promise.all([api("/api/runs/" + rid), api(`/api/runs/${rid}/events`), api("/api/versions/" + S.versionId)]);
  const stages = ["validate", "extract", "check", "done"]; const seen = new Set(ev.map((e) => e.stage));
  $("#stages").innerHTML = stages.map((s) => {
    const bad = ev.some((e) => e.stage === s && e.level === "error");
    const cls = bad ? "bad" : seen.has(s) ? (r.status === "running" && s === [...seen].pop() ? "active" : "done") : "";
    return `<li class="${cls}">${s}</li>`;
  }).join("") + `<li>${esc(r.mode)} · ${esc(r.extractor || "…")}</li>`;
  $("#events").innerHTML = ev.map((e) => `<li class="${e.level}">${e.ts.slice(11, 23)} ${e.market ? "[" + e.market + "] " : ""}${esc(e.message)}</li>`).join("");
  const shown = r.checks.filter((c) => c.status !== "NOT_APPLICABLE");
  $("#checks").innerHTML = shown.map((c) => `<tr><td>${c.market}</td><td class="mono">${esc(c.rule_id)} v${c.rule_version}<br><span class="note">${esc(c.review_state)}</span></td><td>${st(c.status)}</td>
    <td>${c.quote ? "“" + esc(c.quote) + "”" + (c.span_start != null ? ` <span class="hash">[${c.span_start}:${c.span_end}]</span>` : "") : ""}</td>
    <td>${esc(c.reason)}${c.repair_hint ? `<br><em class="note">${esc(c.repair_hint)}</em>` : ""}${c.evidence_ids.length ? `<br><span class="hash">evidence: ${esc(c.evidence_ids.join(", "))}</span>` : ""}</td>
    <td>${c.source_url ? `<a href="${esc(c.source_url)}" target="_blank" rel="noopener">${esc(c.section || "source")}</a>` : esc(c.section || "")}</td></tr>`).join("")
    + `<tr><td colspan="6" class="note">${r.checks.length - shown.length} NOT_APPLICABLE results hidden (out of scope by market/channel).</td></tr>`;
  $("#annotated").innerHTML = annotate(v.copy, r.checks);
  return r;
}
function annotate(copy, checks) {
  const rank = { FAIL: 3, REVIEW: 2, PASS: 1 }; const spans = {};
  checks.forEach((c) => { if (c.span_start == null || !rank[c.status]) return; const k = c.span_start + ":" + c.span_end; if (!spans[k] || rank[c.status] > rank[spans[k].status]) spans[k] = c; });
  const list = Object.values(spans).sort((a, b) => a.span_start - b.span_start); let out = "", i = 0;
  for (const s of list) { if (s.span_start < i) continue; out += esc(copy.slice(i, s.span_start)) + `<mark class="${s.status}" title="${esc(s.status + ": " + s.reason)}">${esc(copy.slice(s.span_start, s.span_end))}</mark>`; i = s.span_end; }
  return out + esc(copy.slice(i));
}

// ---------- atlas ----------
async function renderAtlas() {
  if (!S.runId) return ($("#atlas").innerHTML = "<p class='note'>Run checks first.</p>");
  const m = await api(`/api/runs/${S.runId}/matrix`);
  const rules = Object.keys(m.grid);
  const list = (xs) => xs.map((x) => `<li>${st(x.status)} “${esc(x.quote)}” <span class="note">${esc(x.family)} · ${x.markets.join(", ")}</span></li>`).join("") || "<li class='note'>none</li>";
  $("#atlas").innerHTML = `<table class="tbl atlas"><thead><tr><th>Rule</th>${m.markets.map((k) => `<th>${k}</th>`).join("")}</tr></thead><tbody>
    ${rules.map((r) => `<tr><td class="mono">${esc(r)}</td>${m.markets.map((k) => `<td class="cell">${m.grid[r][k] ? st(m.grid[r][k]) : ""}</td>`).join("")}</tr>`).join("")}</tbody></table>
    <h3>Shared findings (all target markets)</h3><ul>${list(m.shared)}</ul><h3>Market-specific findings</h3><ul>${list(m.local)}</ul><p class="note">${esc(m.note)}</p>`;
}

// ---------- versions & gate ----------
async function renderVersions() {
  if (!S.campaign) return;
  S.campaign = await api("/api/campaigns/" + S.campaign.id);
  const vs = S.campaign.versions;
  $("#version-list").innerHTML = vs.map((v) => `<li tabindex="0" data-id="${v.id}" aria-current="${v.id === S.versionId}">
    <strong>v${v.seq}</strong> [${v.market_branch}] <span class="hash">${v.content_hash}</span> ${v.gate.released ? '<span class="gate-open">released</span>' : v.gate.eligible ? '<span class="note">eligible</span>' : ""}
    <br><span class="note">${esc(v.author)} — ${esc(v.note)}${v.parent_id ? " · parent " + esc(v.parent_id) : ""}</span></li>`).join("");
  $("#version-list").querySelectorAll("li").forEach((li) => { const go = async () => { await selectVersion(li.dataset.id); renderVersions(); }; li.onclick = go; li.onkeydown = (e) => e.key === "Enter" && go(); });
  const cur = vs.find((v) => v.id === S.versionId);
  $("#diff-against").innerHTML = vs.filter((v) => v.id !== S.versionId).map((v) => `<option value="${v.id}" ${v.id === cur.parent_id ? "selected" : ""}>v${v.seq} [${v.market_branch}]</option>`).join("");
  $("#new-copy").value = (await api("/api/versions/" + S.versionId)).copy;
  await renderDiff(); await renderGate();
}
$("#diff-against").onchange = () => renderDiff();
async function renderDiff() {
  const a = $("#diff-against").value; if (!a) { $("#diff").textContent = "(no other version)"; $("#diff-outcome").innerHTML = ""; return; }
  const d = await api(`/api/diff?a=${a}&b=${S.versionId}`);
  $("#diff").innerHTML = d.diff.map((x) => x.op === "equal" ? esc(x.text) : `<span class="${x.op === "delete" ? "del" : "ins"}">${esc(x.text)}</span>`).join(" ");
  const o = d.check_outcome; const li = (xs) => xs.map((x) => `<li>${st(x[3])} ${esc(x[1])} ${esc(x[0])} “${esc(x[2])}”</li>`).join("") || "<li class='note'>none</li>";
  $("#diff-outcome").innerHTML = o ? `<h3>Resolved</h3><ul>${li(o.resolved)}</ul><h3>New</h3><ul>${li(o.new)}</ul><h3>Persistent</h3><ul>${li(o.persistent)}</ul>` : "<p class='note'>Run both versions to compare outcomes.</p>";
}
async function renderGate() {
  const g = await api(`/api/versions/${S.versionId}/gate`);
  $("#gate").innerHTML = `<p class="${g.released ? "gate-open" : "gate-closed"}">${g.released ? "GATE OPEN — approved exact version" : "GATE CLOSED"}</p>
    <ul>${g.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
    ${g.blocking.length ? `<h3>Blocking</h3><ul>${g.blocking.map((b) => `<li>${st(b.status)} ${b.market} ${esc(b.rule_id)} “${esc(b.quote)}”</li>`).join("")}</ul>` : ""}
    ${g.advisories.length ? `<h3>Advisory interpretation risks</h3><ul>${g.advisories.map((a) => `<li>${esc(a.question)} — ${a.risk_count}/${a.completed} simulated: ${esc(JSON.stringify(a.risk_answers))}</li>`).join("")}</ul>` : ""}
    ${g.approval ? `<p class="note">Last decision: ${esc(g.approval.decision)} by ${esc(g.approval.reviewer)} at ${esc(g.approval.created_at)}</p>` : ""}
    <p class="note">${esc(g.disclaimer)}</p>`;
  $("#approve-btn").disabled = !g.eligible_for_approval;
}
$("#approve-btn").onclick = async () => {
  try { await api(`/api/versions/${S.versionId}/approve`, { method: "POST", body: JSON.stringify({ reviewer: $("#reviewer").value || "anonymous", decision: "approve", acknowledge_advisories: $("#ack").checked }) }); renderVersions(); }
  catch (e) { $("#ver-error").textContent = e.message; }
};
$("#save-version").onclick = async () => {
  const v = S.campaign.versions.find((x) => x.id === S.versionId);
  try { const nv = await api(`/api/campaigns/${S.campaign.id}/versions`, { method: "POST", body: JSON.stringify({ copy: $("#new-copy").value, parent_id: v.id, market_branch: v.market_branch, author: "human", note: "manual edit" }) });
    S.campaign = await api("/api/campaigns/" + S.campaign.id); await selectVersion(nv.id); renderVersions(); $("#ver-error").textContent = ""; }
  catch (e) { $("#ver-error").textContent = e.message; }
};
$("#repair-btn").onclick = async () => {
  $("#ver-error").textContent = "Requesting repair…";
  try { const r = await api(`/api/versions/${S.versionId}/repair`, { method: "POST" }); S.campaign = await api("/api/campaigns/" + S.campaign.id); await selectVersion(r.version.id); renderVersions(); $("#ver-error").textContent = "Repair saved as a new version. Run checks on it (independent retest) before approval."; }
  catch (e) { $("#ver-error").textContent = e.message; }
};
$("#localise-btn").onclick = async () => {
  try { const r = await api(`/api/versions/${S.versionId}/localise`, { method: "POST" }); S.campaign = await api("/api/campaigns/" + S.campaign.id); renderVersions(); $("#ver-error").textContent = r.length ? `Created ${r.length} market branch(es): ${r.map((x) => x.market).join(", ")}. Run checks on each.` : "No price localisation needed."; }
  catch (e) { $("#ver-error").textContent = e.message; }
};

// ---------- arena ----------
const SHAPES = { UK: "circle", US: "square", IN: "diamond" };
async function loadArenaRuns() {
  if (!S.versionId) return;
  if (!Object.keys(S.questions).length) {
    S.questions = await api("/api/arena/questions");
    (await api("/api/personas")).personas.forEach((p) => (S.personas[p.persona_id] = p));
    $("#arena-q").innerHTML = Object.entries(S.questions).map(([k, q]) => `<option value="${k}">${esc(q.text)}</option>`).join("");
  }
  const runs = [];
  for (const v of S.campaign.versions) { const vv = await api("/api/versions/" + v.id); vv.arena_runs.forEach((a) => runs.push({ ...a, label: `v${v.seq} [${v.market_branch}] ${a.id}` , vid: v.id})); }
  S.arenaRuns = runs;
  const opts = runs.map((r) => `<option value="${r.id}">${esc(r.label)} (${r.status})</option>`).join("");
  const prev = $("#arena-run").value;
  $("#arena-run").innerHTML = opts || "<option value=''>no runs yet</option>"; $("#arena-cmp").innerHTML = "<option value=''>—</option>" + opts;
  if (prev && runs.some((r) => r.id === prev)) $("#arena-run").value = prev;
  renderArena();
}
["#arena-q", "#arena-m", "#arena-run", "#arena-cmp"].forEach((s) => ($(s).onchange = renderArena));
$("#reduce-motion").onchange = (e) => $("#arena-svg").classList.toggle("reduce", e.target.checked);
if (matchMedia("(prefers-reduced-motion: reduce)").matches) { $("#reduce-motion").checked = true; $("#arena-svg").classList.add("reduce"); }
$("#arena-btn").onclick = async () => {
  try { const r = await api("/api/arena/runs", { method: "POST", body: JSON.stringify({ version_id: S.versionId }) }); await loadArenaRuns(); $("#arena-run").value = r.id;
    clearInterval(S.apoll); S.apoll = setInterval(async () => { const d = await renderArena(); if (d && d.run.status === "completed") { clearInterval(S.apoll); loadArenaRuns(); health(); } }, 1200); }
  catch (e) { alert(e.message); }
};
async function renderArena() {
  const aid = $("#arena-run").value; if (!aid) { $("#arena-svg").innerHTML = ""; return; }
  const q = $("#arena-q").value, m = $("#arena-m").value;
  const d = await api(`/api/arena/runs/${aid}?question_id=${q}${m ? "&markets=" + m : ""}`);
  const cl = d.clusters[q]; const rs = d.responses;
  const zones = ["pending", ...S.questions[q].options, "failed"];
  const W = 960, zw = W / zones.length, svg = $("#arena-svg");
  let bg = zones.map((z, i) => { const n = z === "pending" ? cl.pending : z === "failed" ? cl.failed : cl.groups[z]?.count || 0;
    const share = cl.groups[z]?.share_of_completed; const risk = S.questions[q].risk.includes(z);
    return `<g><rect x="${i * zw + 4}" y="30" width="${zw - 8}" height="380" rx="10" fill="${z === "pending" ? "#1c1d3a" : z === "failed" ? "#2a1a2a" : risk ? "#2b1f2f" : "#182434"}" stroke="${risk ? "#ff7f6e" : "#2b2d55"}" stroke-dasharray="${z === "pending" ? "4 4" : ""}"/>
      <text x="${i * zw + zw / 2}" y="18" text-anchor="middle" fill="#cfd3f5" font-size="11">${esc(z.replaceAll("_", " "))}${risk ? " ⚑" : ""}</text>
      <text x="${i * zw + zw / 2}" y="402" text-anchor="middle" fill="#93a0b8" font-size="11">${n}${share != null ? " · " + Math.round(share * 100) + "% of " + cl.completed : ""}</text></g>`; }).join("");
  const counters = {}; let av = "";
  for (const r of rs) {
    const z = r.status === "pending" ? "pending" : r.status === "completed" ? r.answer : "failed";
    const zi = Math.max(0, zones.indexOf(z)); const k = (counters[zi] = (counters[zi] || 0) + 1) - 1;
    const cols = Math.max(1, Math.floor((zw - 16) / 30)); const x = zi * zw + 12 + (k % cols) * 30 + 12, y = 50 + Math.floor(k / cols) * 34 + 12;
    const p = S.personas[r.persona_id] || {}; const hue = p.visual_seed || 0; const fill = `hsl(${hue} 70% 62%)`;
    const shape = SHAPES[r.market];
    const head = shape === "circle" ? `<circle class="body" r="10" fill="${fill}"/>` : shape === "square" ? `<rect class="body" x="-9" y="-9" width="18" height="18" rx="3" fill="${fill}"/>` : `<rect class="body" x="-8" y="-8" width="16" height="16" transform="rotate(45)" fill="${fill}"/>`;
    av += `<g class="avatar" tabindex="0" role="button" data-id="${r.id}" aria-label="${esc(r.persona_id)}, ${esc(r.market)}, ${esc(z)}" style="transform:translate(${x}px,${y}px)">${head}
      <circle cx="-3.5" cy="-2" r="2" fill="#12132a"/><circle cx="3.5" cy="-2" r="2" fill="#12132a"/><line x1="0" y1="-10" x2="0" y2="-15" stroke="${fill}" stroke-width="2"/>
      ${r.status === "pending" ? '<circle r="13" fill="none" stroke="#8b6cf0" stroke-dasharray="3 3"/>' : ""}</g>`;
  }
  svg.innerHTML = bg + av;
  svg.querySelectorAll(".avatar").forEach((g) => { const show = () => { const r = rs.find((x) => x.id === g.dataset.id); const p = S.personas[r.persona_id] || {};
      $("#arena-detail").innerHTML = `<strong>${esc(r.persona_id)}</strong> (${esc(p.market)} · ${esc(p.age_band)} · ${esc(p.life_context)} · ${esc(p.product_familiarity)} · ${esc(p.reading_context)})<br>
      ${r.status === "completed" ? `Answer: <strong>${esc(r.answer)}</strong> — ${esc(r.explanation)}<br>Cited fragment: ${r.quote ? "“" + esc(r.quote) + "”" + (r.span_start == null ? " <em>(not verbatim in ad)</em>" : "") : "—"}` : `Status: ${esc(r.status)} ${esc(r.error || "")}`}
      <br><span class="note">Simulated hypothesis · model ${esc(r.model || "—")} · ${esc(r.prompt_version || "")}</span>`; };
    g.onclick = show; g.onfocus = show; });
  $("#arena-table").innerHTML = rs.map((r) => `<tr><td>${esc(r.persona_id)}</td><td>${r.market}</td><td>${esc(r.status)}</td><td>${esc(r.answer)}</td><td>${esc(r.explanation)}</td><td>${esc(r.quote)}</td></tr>`).join("");
  const cmp = $("#arena-cmp").value;
  if (cmp && cmp !== aid) { const c = await api(`/api/arena/compare?a=${cmp}&b=${aid}&question_id=${q}`);
    $("#arena-compare").innerHTML = `<h3>Paired movement (${c.paired} paired; ${c.unpaired.length} unpaired excluded)</h3><ul>${Object.entries(c.transitions).map(([k, n]) => `<li>${esc(k.replaceAll("_", " "))}: ${n}</li>`).join("")}</ul><p class="note">${esc(c.note)}</p>`; }
  else $("#arena-compare").innerHTML = "";
  return d;
}

// ---------- policies ----------
async function policies() {
  const p = await api("/api/policies"); $("#pol-note").textContent = `Snapshot ${p.snapshot}. ${p.retrieved_note}`;
  $("#policies").innerHTML = p.rules.map((r) => `<tr><td class="mono">${r.source_url ? `<a href="${esc(r.source_url)}" target="_blank" rel="noopener">${esc(r.rule_id)}</a>` : esc(r.rule_id)} v${r.version}<br><span class="note">${esc(r.section)}</span></td>
    <td>${r.enabled ? "yes" : "no"}</td><td>${esc(r.authority)}<br><span class="note">${esc(r.authority_type)}</span></td>
    <td class="note">${esc((r.applicability.markets || []).join(","))} · ${esc((r.applicability.channels || []).join(","))}</td><td>${esc(r.review_state)}</td><td>${esc(r.summary)}</td></tr>`).join("");
}

health(); listCampaigns(); policies();
