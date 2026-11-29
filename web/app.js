/* Front-Desk Auto-QA — static app over data/*.json (no framework). */
"use strict";
const REPO = "https://github.com/Manaswini-Mesa/frontdesk-qa";
const STDS = ["S1", "S2", "S3", "S4", "S5", "S6"];
const VERDICTS = ["PASS", "FAIL", "NA", "CANNOT_TELL"];
const PAGES = [
  ["overview", "Overview", "", "Project"],
  ["scorecard", "Day scorecard", "1", "Clinic manager"],
  ["timeline", "Day timeline", "2", "Clinic manager"],
  ["explore", "Interaction explorer", "3", "Clinic manager"],
  ["transcript", "Transcript", "4", "Clinic manager"],
  ["coaching", "Coaching cards", "5", "Receptionist"],
  ["heatmap", "Clinic heatmap", "6", "Regional head"],
  ["review", "Review queue", "7", "QA auditor"],
  ["label", "Labelling tool", "8", "QA auditor"],
  ["accuracy", "Accuracy", "9", "Trust"],
  ["rubric", "Rubric (config)", "", "Trust"],
];
const S = { summary: null, days: {}, overrides: lsGet("fdqa_overrides", {}), labels: lsGet("fdqa_labels", {}) };

function lsGet(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
function lsSet(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* storage unavailable */ } }
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (x, d = 0) => x == null ? "—" : (100 * x).toFixed(d) + "%";
const num = (x, d = 2) => x == null ? "—" : Number(x).toFixed(d);
const pill = v => `<span class="pill v-${v}">${v === "CANNOT_TELL" ? "CAN'T TELL" : v}</span>`;
const hhmm = t => { const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60); return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`; };
const dayKey = (c, d) => `${c}_${d}`;
const $ = id => document.getElementById(id);

function route() {
  const h = location.hash.replace(/^#\/?/, "") || "overview";
  const [page, qs] = h.split("?");
  const q = Object.fromEntries(new URLSearchParams(qs || ""));
  return { page: PAGES.some(p => p[0] === page) ? page : "overview", q };
}
function go(page, q = {}) { location.hash = `#/${page}?` + new URLSearchParams(q).toString(); }
function link(page, q, text) { return `<a href="#/${page}?${new URLSearchParams(q)}">${text}</a>`; }

async function loadDay(key) {
  if (!S.days[key]) S.days[key] = await (await fetch(`data/day/${key}.json`)).json();
  return S.days[key];
}
function verdictsOf(day) {
  return day.verdicts.map(v => {
    const o = S.overrides[`${v.segment_id}|${v.standard}`];
    return o ? { ...v, machine_verdict: v.verdict, verdict: o.verdict, override_reason: o.reason, reviewed_by: "you (browser)" } : v;
  });
}
function clinicOf(key) { return key.split("_")[0]; }
function stdMeta(clinic, std) { return S.summary.clinics[clinic].standards[std]; }

/* --------------------------------------------------------------- scoring (client-side so overrides apply) */
function score(day) {
  const clinic = day.clinic, vs = verdictsOf(day), w = S.summary.severity_weights;
  const lines = Object.fromEntries(day.lines.map(l => [l.line_id, l]));
  const segs = Object.fromEntries(day.segments.filter(s => s.type === "VISITOR").map(s => [s.segment_id, s]));
  const rates = {}, problems = [];
  for (const std of STDS) {
    const app = vs.filter(v => v.standard === std && (v.verdict === "PASS" || v.verdict === "FAIL"));
    const fails = app.filter(v => v.verdict === "FAIL");
    const m = stdMeta(clinic, std);
    rates[std] = { n: app.length, pass: app.length - fails.length, rate: app.length ? (app.length - fails.length) / app.length : null,
      ct: vs.filter(v => v.standard === std && v.verdict === "CANNOT_TELL").length };
    if (app.length) {
      const verb = [];
      for (const v of fails) {
        const lid = (v.evidence_line_ids || [])[0];
        const l = lines[lid];
        if (l && (l.role === "RECEPTIONIST" || l.role === "MIXED") && !l.display_text.includes("[inaudible]")) verb.push({ l, v });
        if (verb.length >= 3) break;
      }
      const miss = fails.length / app.length;
      problems.push({ std, name: m.name, severity: m.severity, miss, score: miss * w[m.severity], fails: fails.length, n: app.length, verb });
    }
  }
  problems.sort((a, b) => b.score - a.score);
  const hours = {};
  for (const v of vs) {
    const s = segs[v.segment_id]; if (!s || !(v.verdict === "PASS" || v.verdict === "FAIL")) continue;
    const h = s.measures.hour; hours[h] = hours[h] || { p: 0, n: 0 }; hours[h].n++; if (v.verdict === "PASS") hours[h].p++;
  }
  const waits = Object.values(segs).filter(s => s.measures.first_visitor_line).map(s => s.measures.wait_seconds).sort((a, b) => a - b);
  return { rates, problems, hours, segs, vs, lines,
    waitMed: waits.length ? waits[Math.floor((waits.length - 1) / 2)] : null, waitP90: waits.length ? waits[Math.floor(0.9 * (waits.length - 1))] : null };
}

/* --------------------------------------------------------------- shell */
function nav(active) {
  let html = `<div class="brand">Front-Desk Auto-QA</div><div class="brand-sub">Lumen Clinics · synthetic demo</div>`;
  let grp = "";
  for (const [id, name, n, g] of PAGES) {
    if (g !== grp) { html += `<div class="grp">${g}</div>`; grp = g; }
    html += `<a href="#/${id}" class="${id === active ? "on" : ""}"><span class="num">${n}</span>${name}</a>`;
  }
  html += `<div class="side-foot"><a href="${REPO}" target="_blank" rel="noopener">GitHub repo ↗</a><br><a href="https://radiology-ris-iota.vercel.app/#/qa/conversations" target="_blank" rel="noopener">Used in the radiology RIS ↗</a><br>Variant shown: <b>${S.summary.variant}</b><br>All text is redacted.</div>`;
  $("sidenav").innerHTML = html;
  $("topnav").innerHTML = PAGES.map(([id, name]) => `<a href="#/${id}" class="${id === active ? "on" : ""}">${name}</a>`).join("");
}
function dayPicker(cur, page, extra = {}) {
  const opts = S.summary.days.map(([c, d, sp]) => {
    const k = dayKey(c, d), cl = S.summary.clinics[c];
    return `<option value="${k}" ${k === cur ? "selected" : ""}>${cl.city} · ${cl.display_name} · ${d} (${sp})</option>`;
  }).join("");
  return `<select id="daypick" aria-label="Clinic-day">${opts}</select>`;
}
function bindDayPicker(page, extra = {}) {
  const el = $("daypick"); if (el) el.onchange = () => go(page, { ...extra, day: el.value });
}
const defaultDay = () => dayKey(S.summary.days[0][0], S.summary.days[0][1]);
function overrideBanner() {
  const n = Object.keys(S.overrides).length;
  return n ? `<div class="banner">${n} review override${n > 1 ? "s" : ""} from this browser applied to every number below. ${link("review", {}, "Open review queue")}</div>` : "";
}

/* --------------------------------------------------------------- pages */
const P = {};

P.overview = async () => {
  const s = S.summary, ev = s.eval, hv = ev.headline_variant, h = ev.results[hv].holdout, t = ev.targets, g = s.generator;
  const notRun = ["A", "B", "C", "D"].filter(v => !ev.results[v].holdout);
  const tgt = (name, v, tv) => `<tr><td>${name}</td><td class="n">${pct(v, 1)}</td><td class="n mute">${pct(tv)}</td><td class="${v >= tv ? "ok" : "no"}">${v >= tv ? "met" : "missed"}</td></tr>`;
  const minK = Math.min(...STDS.map(x => h.standards[x].kappa ?? 1));
  return `
  <h1>Front-desk conversation auto-QA</h1>
  <p class="lede">A clinic desk records one continuous transcript a day: timestamps, no speaker labels, no breaks between visitors,
  phone calls and staff chatter mixed in, code-switched English / Hindi / Kannada / Telugu. This engine splits the stream,
  works out who said each line, audits every visitor interaction against an editable rubric, and tells the manager what to fix first —
  with every number traceable to the transcript lines behind it.</p>
  ${notRun.length ? `<div class="banner warn"><b>What this demo shows.</b> Numbers come from pipeline variant <b>${hv}</b> (${hv === "A" ? "rules only" : "hybrid"}).
  The LLM variants (${notRun.join(", ")}) are implemented but were not run for this deploy (no API key at build time), so they are
  marked “not run” rather than estimated. The human manual audit is set up but not yet labelled.</div>` : ""}
  <div class="grid g4">
    <div class="card stat"><div class="k">${g.clinic_days}</div><div class="l">clinic-days · 3 business types</div></div>
    <div class="card stat"><div class="k">${g.visitor_segments}</div><div class="l">visitor interactions audited</div></div>
    <div class="card stat"><div class="k">${g.phone_segments}</div><div class="l">phone calls set aside</div></div>
    <div class="card stat"><div class="k">${pct(h.boundary.f1, 1)}</div><div class="l">holdout boundary F1, unseen clinic type</div></div>
  </div>
  <h2>How it works</h2>
  <div class="card"><div class="pipeline">
    ${[["0 Ingest", "line ids, ASR fixes, redaction"], ["1 Rule priors", "cues, gaps, speaker hints"], ["2 Segment + speakers", "LLM, 60-line windows"],
       ["3 Consistency", "re-tag doubtful segments"], ["4–5 Visitor type + measures", "waits computed in code"], ["6–7 Audit judge", "cites line ids; escalation"],
       ["8 Review queue", "overrides win"], ["9 Scorecard", "ranked by miss × severity"]]
      .map(([a, b], i) => `${i ? '<span class="ar">→</span>' : ""}<div class="st"><b>${a}</b><span class="mute">${b}</span></div>`).join("")}
  </div>
  <p class="small mute" style="margin:10px 0 0">The rubric YAML is the only business-specific input. Phone calls, staff chatter and background are set aside;
  only visitor segments are audited. Every LLM output cites line ids, and every citation is checked.</p></div>
  <div class="grid g2" style="margin-top:12px">
    <div class="card"><h3>Holdout — Hyderabad physiotherapy (never seen while tuning)</h3>
      <div class="tablewrap"><table><tr><th>Measure</th><th class="n">Result</th><th class="n">Target</th><th></th></tr>
      ${tgt("Interaction boundary F1", h.boundary.f1, t.boundary_f1)}
      ${tgt("Phone calls — precision", h.types.PHONE.precision, t.phone_precision)}
      ${tgt("Phone calls — recall", h.types.PHONE.recall, t.phone_recall)}
      ${tgt("Speaker accuracy (lines)", h.speaker_accuracy, t.speaker_accuracy)}
      ${tgt("Visitor type accuracy", h.visitor_type_accuracy, t.visitor_type_accuracy)}
      ${tgt("Verdict agreement vs synthetic truth", h.verdict_agreement, t.verdict_agreement)}
      ${tgt("Evidence validity", h.evidence_validity, t.evidence_validity)}
      <tr><td>Min Cohen's kappa per standard</td><td class="n">${num(minK)}</td><td class="n mute">${t.kappa}</td><td class="${minK >= t.kappa ? "ok" : "no"}">${minK >= t.kappa ? "met" : "missed"}</td></tr>
      </table></div><p class="small mute">${link("accuracy", {}, "Full accuracy page →")}</p></div>
    <div class="card"><h3>Planted stories the scorecards should surface</h3>
      ${s.planted_stories.map(p => `<div class="quote">${esc(p.text)}</div>`).join("")}
      <p class="small mute">The generator plants these on purpose; the clinic pages show whether the engine finds them.</p>
      <h3 style="margin-top:14px">Try it</h3>
      <p class="small">${link("transcript", { day: "BLR1_2026-10-14" }, "Raw stream vs structured")} ·
      ${link("scorecard", { day: "PUN1_2026-10-13" }, "Pune dental scorecard")} ·
      ${link("timeline", { day: "BLR1_2026-10-13" }, "Bengaluru day ribbon")} ·
      ${link("rubric", {}, "Swap the business rubric")}</p></div>
  </div>
  <h2>Privacy and scope</h2>
  <div class="card small">Synthetic data and fictional names only. Phone numbers become <span class="kbd">98XX-XXXX</span> and names given after a name request
  become <span class="kbd">[NAME]</span> before anything is displayed or sent to a model. Receptionists are identified by shift roster, never by voice.
  Scores support coaching, not automated HR decisions; per-person scores need at least 15 interactions and always show a confidence interval.</div>`;
};

P.scorecard = async q => {
  const key = q.day || defaultDay(), day = await loadDay(key), sc = score(day), clinic = day.clinic, cl = S.summary.clinics[clinic];
  const fix = (S.summary.scorecards[key] || {}).fix_first || [];
  const hours = Object.entries(sc.hours).sort((a, b) => a[1].p / a[1].n - b[1].p / b[1].n);
  const worst = hours.slice(0, 2).map(([h]) => h);
  return `<h1>Day scorecard</h1><p class="lede">How did the desk do, and what should the manager fix first? Problems are ranked by miss rate × severity weight (critical 3, high 2, medium 1).</p>
  <div class="bar">${dayPicker(key)}</div>${overrideBanner()}
  <div class="grid g4">
    <div class="card stat"><div class="k">${Object.keys(sc.segs).length}</div><div class="l">visitor interactions</div></div>
    <div class="card stat"><div class="k">${sc.waitMed ?? "—"} s</div><div class="l">median wait · p90 ${sc.waitP90 ?? "—"} s</div></div>
    <div class="card stat"><div class="k">${day.segments.filter(s => s.type === "PHONE").length}</div><div class="l">phone calls set aside</div></div>
    <div class="card stat"><div class="k">${worst.map(h => `${h}:00`).join(", ") || "—"}</div><div class="l">worst hours (lowest pass rate)</div></div>
  </div>
  <div class="grid g2" style="margin-top:12px">
    <div class="card"><h3>Top problems</h3>
      ${sc.problems.slice(0, 3).map((p, i) => `<div class="problem">
        <div style="display:flex;justify-content:space-between;gap:8px"><b>${i + 1}. ${p.std} ${esc(p.name)}</b><span class="sev ${p.severity}">${p.severity}</span></div>
        <div class="small mute">${link("explore", { day: key, std: p.std, only: "FAIL" }, `${p.fails} of ${p.n} missed`)} · miss rate ${pct(p.miss)} · score ${num(p.score)}</div>
        ${p.verb.map(({ l, v }) => `<div class="quote">“${esc(l.display_text)}”<div class="meta">${link("explore", { day: key, seg: v.segment_id, std: v.standard }, `${l.ts} · ${v.segment_id.split("-").pop()}`)} — ${esc(v.rationale || "")}</div></div>`).join("")}
      </div>`).join("")}
    </div>
    <div class="card"><h3>Pass rate per standard</h3>
      ${STDS.map(std => { const r = sc.rates[std], m = stdMeta(clinic, std);
        return `<div class="rate-row"><div class="nm">${link("explore", { day: key, std }, `${std} ${esc(m.name)}`)}<div class="small mute">${r.pass}/${r.n}${r.ct ? ` · ${r.ct} can't tell` : ""}</div></div>
        <div class="meter"><span style="width:${(r.rate ?? 0) * 100}%;background:${r.rate != null && r.rate < 0.7 ? "var(--fail)" : "var(--acc)"}"></span></div><div class="n" style="text-align:right">${pct(r.rate)}</div></div>`; }).join("")}
      <h3 style="margin-top:16px">Fix first</h3>
      ${fix.length ? `<ol style="margin:0;padding-left:18px">${fix.map(f => `<li class="small" style="margin-bottom:6px">${esc(f)}</li>`).join("")}</ol>` : `<p class="small mute">No standard misses more than 10%.</p>`}
      <h3 style="margin-top:16px">Pass rate by hour</h3>
      <div style="display:flex;gap:4px;align-items:flex-end;height:90px">${Object.entries(sc.hours).map(([h, x]) => `<div title="${h}:00 · ${pct(x.p / x.n)} of ${x.n}" style="flex:1;display:flex;flex-direction:column;align-items:center;gap:3px">
        <div style="width:100%;height:${70 * x.p / x.n}px;background:${worst.includes(h) ? "var(--fail)" : "var(--acc)"};border-radius:3px 3px 0 0"></div><span class="small mute">${h}</span></div>`).join("")}</div>
    </div>
  </div>
  <p class="small mute" style="margin-top:14px">Anchor action at this clinic: <b>${esc(cl.anchor_new)}</b> (new) · <b>${esc(cl.anchor_returning)}</b> (returning). Rubric v${cl.rubric_version}.</p>`;
};

P.timeline = async q => {
  const key = q.day || defaultDay(), day = await loadDay(key), sc = score(day);
  const X = t => ((t - 36000) / 36000) * 1000;
  const fails = {}; for (const v of sc.vs) if (v.verdict === "FAIL") fails[v.segment_id] = (fails[v.segment_id] || 0) + 1;
  const color = n => n === 0 ? "var(--pass)" : n === 1 ? "var(--ct)" : "var(--fail)";
  const rows = { VISITOR: 18, PHONE: 66, STAFF: 92, BACKGROUND: 112 };
  let svg = `<svg viewBox="0 0 1000 140" role="img" aria-label="Day timeline"><defs><pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" stroke="var(--mute)" stroke-width="2"/></pattern></defs>`;
  for (let h = 10; h <= 20; h++) { const x = X(h * 3600); svg += `<line x1="${x}" x2="${x}" y1="8" y2="128" stroke="var(--line)"/><text x="${Math.min(985, x + 2)}" y="138" font-size="9" fill="var(--mute)">${h}:00</text>`; }
  for (const s of day.segments) {
    const x = X(s.start_t), w = Math.max(2.5, X(s.end_t) - x), y = rows[s.type];
    if (s.type === "VISITOR") svg += `<rect data-seg="${s.segment_id}" x="${x}" y="${y}" width="${w}" height="38" rx="2" fill="${color(fails[s.segment_id] || 0)}" opacity=".85" style="cursor:pointer"><title>${s.segment_id} · ${hhmm(s.start_t)} · ${fails[s.segment_id] || 0} misses · wait ${s.measures.wait_seconds}s</title></rect>`;
    else if (s.type === "PHONE") svg += `<rect x="${x}" y="${y}" width="${w}" height="18" fill="url(#hatch)" stroke="var(--mute)" stroke-width=".5"><title>Phone call ${hhmm(s.start_t)}${s.parent_segment ? " (during a visitor's wait)" : ""}</title></rect>`;
    else if (s.type === "STAFF") svg += `<rect x="${x}" y="${y}" width="${w}" height="12" fill="none" stroke="var(--r-staff)" stroke-dasharray="1.5 1.5"><title>Staff chatter ${hhmm(s.start_t)}</title></rect>`;
    else svg += `<circle cx="${x}" cy="${y + 4}" r="2" fill="var(--r-bg)"><title>Background</title></circle>`;
  }
  svg += `<text x="2" y="14" font-size="9" fill="var(--mute)">Visitors</text><text x="2" y="62" font-size="9" fill="var(--mute)">Phone</text><text x="2" y="89" font-size="9" fill="var(--mute)">Staff</text></svg>`;
  setTimeout(() => document.querySelectorAll("rect[data-seg]").forEach(r => r.onclick = () => go("explore", { day: key, seg: r.dataset.seg })), 0);
  const nested = day.segments.filter(s => s.type === "PHONE" && s.parent_segment).length;
  return `<h1>Day timeline</h1><p class="lede">The whole desk day as one ribbon. Each block is a visitor interaction coloured by how many standards it missed; click one to open it.</p>
  <div class="bar">${dayPicker(key)}</div>${overrideBanner()}
  <div class="card ribbon">${svg}
  <div class="legend"><span><i style="background:var(--pass)"></i>no misses</span><span><i style="background:var(--ct)"></i>1 miss</span><span><i style="background:var(--fail)"></i>2+ misses</span>
  <span><i style="background:url(#hatch);border:1px solid var(--mute)"></i>phone call (hatched)</span><span><i style="border:1px dashed var(--r-staff)"></i>staff chatter</span></div></div>
  <p class="small mute">${nested} phone call${nested === 1 ? "" : "s"} were taken while a visitor stood waiting — the wait is still counted against S1.</p>`;
};

P.explore = async q => {
  const key = q.day || defaultDay(), day = await loadDay(key), sc = score(day), clinic = day.clinic;
  const segs = Object.values(sc.segs);
  const byseg = {}; for (const v of sc.vs) (byseg[v.segment_id] = byseg[v.segment_id] || {})[v.standard] = v;
  const people = S.summary.clinics[clinic].roster;
  let list = segs.filter(s =>
    (!q.std || !q.only || byseg[s.segment_id][q.std].verdict === q.only) &&
    (!q.vt || s.visitor_type === q.vt) && (!q.hour || String(s.measures.hour) === q.hour) && (!q.rec || s.receptionist_id === q.rec));
  const segId = q.seg && sc.segs[q.seg] ? q.seg : (list[0] || {}).segment_id;
  const f = (name, opts) => `<select data-f="${name}"><option value="">${opts[0]}</option>${opts.slice(1).map(([v, t]) => `<option value="${v}" ${q[name] === v ? "selected" : ""}>${t}</option>`).join("")}</select>`;
  const filters = `${f("std", ["Any standard", ...STDS.map(s => [s, `${s} ${stdMeta(clinic, s).name}`])])}
    ${f("only", ["Any verdict", ...VERDICTS.map(v => [v, v])])}
    ${f("vt", ["Any visitor", ["NEW", "New"], ["RETURNING", "Returning"], ["UNKNOWN", "Unknown"]])}
    ${f("hour", ["Any hour", ...[...new Set(segs.map(s => s.measures.hour))].sort((a, b) => a - b).map(h => [String(h), `${h}:00`])])}
    ${f("rec", ["Any receptionist", ...people.map(p => [p.id, p.name])])}`;
  setTimeout(() => {
    document.querySelectorAll("select[data-f]").forEach(el => el.onchange = () => { const nq = { ...q, day: key, [el.dataset.f]: el.value }; delete nq.seg; go("explore", nq); });
    bindDayPicker("explore");
    document.querySelectorAll(".li[data-seg]").forEach(el => el.onclick = () => go("explore", { ...q, day: key, seg: el.dataset.seg }));
    document.querySelectorAll(".vcard[data-std]").forEach(el => el.onclick = () => go("explore", { ...q, day: key, seg: segId, std: el.dataset.std }));
  }, 0);
  const items = list.map(s => `<div class="li ${s.segment_id === segId ? "on" : ""}" data-seg="${s.segment_id}"><span><b>${hhmm(s.start_t)}</b> <span class="small mute">${s.visitor_type.toLowerCase()} · ${people.find(p => p.id === s.receptionist_id)?.name || ""}</span></span>
    <span class="dots">${STDS.map(x => `<span class="dot d-${byseg[s.segment_id][x].verdict}" title="${x} ${byseg[s.segment_id][x].verdict}"></span>`).join("")}</span></div>`).join("");
  let detail = `<p class="mute">No interaction matches these filters.</p>`;
  if (segId) {
    const s = sc.segs[segId], vmap = byseg[segId], focus = q.std || "S3";
    const ev = new Set((vmap[focus] || {}).evidence_line_ids || []);
    const lines = day.lines.filter(l => l.segment === segId || l.parent_segment === segId);
    const m = s.measures;
    const rules = day.rules_verdicts;
    detail = `<div class="card"><div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px"><h3>${segId}</h3>
      <span class="small mute">${s.visitor_type} visitor · wait ${m.wait_seconds}s${m.phone_during_wait ? " (phone call during wait)" : ""} · ${m.duration_seconds}s long</span></div>
      <div class="lines">${lines.map(l => `<div class="ln ${ev.has(l.line_id) ? "ev" : ""} ${l.segment !== segId ? "side-seg" : ""}"><span class="ts">${l.ts}</span>
        <span class="rl r-${l.role}">${l.role.replace(/_/g, " ").toLowerCase()}${l.segment !== segId ? ` · ${l.segment_type.toLowerCase()}` : ""}</span><span class="tx">${esc(l.display_text)}</span></div>`).join("")}</div>
      <p class="small mute" style="margin:10px 0 0">Highlighted: evidence for ${focus}. Click a verdict card to switch. Italic lines were set aside (phone, staff, background).</p></div>`;
    const cards = STDS.map(x => { const v = vmap[x], m = stdMeta(clinic, x); return `<div class="vcard ${x === focus ? "on" : ""}" data-std="${x}">
      <div class="hd"><b>${x} ${esc(m.name)}</b>${pill(v.verdict)}</div>
      <div class="why">${esc(v.rationale || "")}</div>
      <div class="small mute">confidence ${num(v.confidence)} · ${v.model}${v.escalated ? " · escalated" : ""}${v.machine_verdict ? ` · overridden (machine said ${v.machine_verdict})` : ""}${rules && rules[`${segId}|${x}`] && rules[`${segId}|${x}`] !== v.verdict ? ` · rules said ${rules[`${segId}|${x}`]}` : ""}</div></div>`; }).join("");
    detail = `<div class="grid g3" style="margin-bottom:12px">${cards}</div>${detail}`;
  }
  return `<h1>Interaction explorer</h1><p class="lede">Every visitor interaction with inferred speakers, highlighted evidence and a verdict card per standard.</p>
  <div class="bar">${dayPicker(key)} ${filters}</div>${overrideBanner()}
  <div class="grid" style="grid-template-columns:minmax(0,280px) minmax(0,1fr)" id="exgrid"><div class="card" style="padding:0"><div class="small mute" style="padding:8px 10px">${list.length} interactions</div><div class="list">${items}</div></div><div>${detail}</div></div>
  <style>@media(max-width:900px){#exgrid{grid-template-columns:1fr!important}}</style>`;
};

P.transcript = async q => {
  const key = q.day || defaultDay(), day = await loadDay(key), mode = q.mode || "raw";
  setTimeout(() => { bindDayPicker("transcript", { mode }); document.querySelectorAll("[data-mode]").forEach(b => b.onclick = () => go("transcript", { day: key, mode: b.dataset.mode })); }, 0);
  let body;
  if (mode === "raw") {
    body = `<div class="card raw">${day.lines.map(l => `[${l.ts}] ${esc(l.display_text)}`).join("\n")}</div>`;
  } else {
    let html = "", cur = null;
    for (const l of day.lines) {
      const seg = l.segment_type === "VISITOR" ? l.segment : (l.parent_segment || l.segment);
      if (seg !== cur) { cur = seg; html += `<div class="small mute" style="margin:14px 8px 4px;font-weight:600">${l.segment_type === "VISITOR" || l.parent_segment ? `Visitor ${seg.split("-").pop()} · ${link("explore", { day: key, seg }, "open")}` : `${l.segment_type.toLowerCase()} · set aside`}</div>`; }
      html += `<div class="ln ${l.segment_type !== "VISITOR" ? "side-seg" : ""}"><span class="ts">${l.ts}</span><span class="rl r-${l.role}">${l.role.replace(/_/g, " ").toLowerCase()}</span><span class="tx">${esc(l.display_text)}</span></div>`;
    }
    body = `<div class="card lines" style="max-height:640px;overflow:auto">${html}</div>`;
  }
  return `<h1>Transcript</h1><p class="lede">What the desk microphone gives us (one stream, no speakers) versus what the engine recovers (interactions, speakers, set-aside calls).</p>
  <div class="bar">${dayPicker(key)}<span class="seg-toggle"><button data-mode="raw" class="${mode === "raw" ? "on" : ""}">Raw stream</button><button data-mode="structured" class="${mode !== "raw" ? "on" : ""}">Structured</button></span>
  <span class="small mute">${day.lines.length} lines</span></div>${body}`;
};

P.coaching = async () => {
  const cards = S.summary.coaching;
  const q = qd => qd ? `<div class="quote">“${esc(qd.text)}”<div class="meta">${qd.ts} · ${link("explore", { day: qd.segment_id.split("-").slice(0, 1)[0] + "_" + qd.segment_id.split("-").slice(1, 4).join("-"), seg: qd.segment_id }, "open")}</div></div>` : `<p class="small mute">No clean quote found.</p>`;
  const ci = x => `${pct(x.rate)} <span class="small mute">(90% CI ${pct(x.ci[0])}–${pct(x.ci[1])}, n=${x.n})</span>`;
  return `<h1>Coaching cards</h1><p class="lede">Two strengths and one habit to change for each receptionist, each with their own words. Identified by shift roster, never by voice.
  Shown only with at least 15 interactions. For coaching, not HR decisions.</p>
  <div class="grid g3">${cards.map(c => `<div class="card coach"><div><h3 style="margin:0">${esc(c.name)}</h3><div class="small mute">${S.summary.clinics[c.clinic].city} · ${c.interactions} interactions over 3 days</div></div>
    ${!c.eligible ? `<p class="small">Fewer than ${c.min_required} interactions — no card shown.</p>` : `
    <div><div class="sev" style="color:var(--pass)">Strength</div>${c.strengths.map(s => `<div style="margin-top:6px"><b>${s.standard} ${esc(s.name)}</b> — ${ci(s)}${q(s.quote)}</div>`).join("")}</div>
    <div><div class="sev critical">Habit to change</div><div style="margin-top:6px"><b>${c.habit.standard} ${esc(c.habit.name)}</b> — ${ci(c.habit)}${q(c.habit.quote)}</div></div>`}</div>`).join("")}</div>`;
};

P.heatmap = async () => {
  const hm = S.summary.heatmap;
  const bg = r => r == null ? "transparent" : `color-mix(in srgb, ${r >= 0.8 ? "var(--pass)" : r >= 0.6 ? "var(--ct)" : "var(--fail)"} ${Math.round(18 + 40 * Math.abs(r - 0.7) / 0.3)}%, transparent)`;
  const meta = S.summary.clinics;
  return `<h1>Clinic heatmap</h1><p class="lede">Clinic × standard pass rate across the period. Arrows compare the latest day with the earlier days
  (with a single synthetic week there is no week-on-week yet; the code computes it the same way once more weeks exist).</p>
  <div class="card tablewrap"><table class="heat"><tr><th>Clinic</th>${STDS.map(s => `<th style="text-align:center">${s}<div class="small mute" style="font-weight:400">${esc(meta.BLR1.standards[s].name)}</div></th>`).join("")}</tr>
  ${Object.entries(hm).map(([c, row]) => `<tr><td class="c"><b>${meta[c].city}</b><div class="small mute">${meta[c].display_name}</div></td>${STDS.map(s => { const x = row[s];
    return `<td style="background:${bg(x.rate)}">${pct(x.rate)}<span class="delta ${x.delta > 0.02 ? "ok" : x.delta < -0.02 ? "no" : "mute"}">${x.delta == null ? "" : (x.delta > 0.02 ? "▲ " : x.delta < -0.02 ? "▼ " : "• ") + (100 * x.delta).toFixed(0) + " pts"}</span></td>`; }).join("")}</tr>`).join("")}
  </table></div><p class="small mute">Click through: ${Object.keys(hm).map(c => link("scorecard", { day: dayKey(c, "2026-10-15") }, meta[c].city)).join(" · ")}</p>`;
};

P.review = async q => {
  const queue = S.summary.review_queue;
  const reasons = [...new Set(queue.flatMap(i => i.reasons))];
  const filt = queue.filter(i => (!q.reason || i.reasons.includes(q.reason)) && (!q.day || dayKey(i.clinic, i.date) === q.day));
  const idx = Math.min(Number(q.i || 0), Math.max(0, filt.length - 1));
  const item = filt[idx];
  let detail = `<p class="mute">Queue empty for this filter.</p>`;
  if (item) {
    const key = dayKey(item.clinic, item.date), day = await loadDay(key);
    const v = verdictsOf(day).find(x => x.segment_id === item.segment_id && x.standard === item.standard);
    const ev = new Set(v.evidence_line_ids || []);
    const lines = day.lines.filter(l => l.segment === item.segment_id || l.parent_segment === item.segment_id);
    const ok = S.overrides[`${item.segment_id}|${item.standard}`];
    detail = `<div class="segsplit"><div class="card"><h3>${item.segment_id} · ${item.standard} ${esc(stdMeta(item.clinic, item.standard).name)}</h3>
      <div class="lines">${lines.map(l => `<div class="ln ${ev.has(l.line_id) ? "ev" : ""} ${l.segment !== item.segment_id ? "side-seg" : ""}"><span class="ts">${l.ts}</span><span class="rl r-${l.role}">${l.role.replace(/_/g, " ").toLowerCase()}</span><span class="tx">${esc(l.display_text)}</span></div>`).join("")}</div></div>
      <div class="card"><div class="small mute">Why it is here: ${item.reasons.map(r => r.replace(/_/g, " ")).join(", ")}</div>
      <p>Proposed: ${pill(item.proposed)} <span class="small mute">confidence ${num(item.confidence)}</span></p><p class="small">${esc(v.rationale || "")}</p>
      ${ok ? `<div class="banner">Overridden to ${pill(ok.verdict)} — “${esc(ok.reason)}” <button id="undo">Undo</button></div>` : ""}
      <div class="bar"><button class="pri" id="accept">Accept ${item.proposed}</button></div>
      <div class="bar"><select id="ov">${VERDICTS.map(x => `<option>${x}</option>`).join("")}</select><input type="text" id="why" placeholder="Reason (required)" style="flex:1;min-width:140px"><button id="override">Override</button></div>
      <div class="bar"><button id="prev">← Prev</button><span class="small mute">${idx + 1} / ${filt.length}</span><button id="next">Next →</button></div></div></div>`;
    setTimeout(() => {
      const k = `${item.segment_id}|${item.standard}`, nxt = () => go("review", { ...q, i: Math.min(idx + 1, filt.length - 1) });
      $("accept").onclick = () => { delete S.overrides[k]; lsSet("fdqa_overrides", S.overrides); nxt(); };
      $("override").onclick = () => { const why = $("why").value.trim(); if (!why) { $("why").focus(); return; }
        S.overrides[k] = { verdict: $("ov").value, reason: why, at: new Date().toISOString() }; lsSet("fdqa_overrides", S.overrides); nxt(); };
      if ($("undo")) $("undo").onclick = () => { delete S.overrides[k]; lsSet("fdqa_overrides", S.overrides); render(); };
      $("prev").onclick = () => go("review", { ...q, i: Math.max(0, idx - 1) }); $("next").onclick = nxt;
    }, 0);
  }
  setTimeout(() => {
    document.querySelectorAll("select[data-r]").forEach(el => el.onchange = () => go("review", { ...q, [el.dataset.r]: el.value, i: 0 }));
    $("export").onclick = () => download("overrides.json", Object.entries(S.overrides).map(([k, o]) => ({ segment_id: k.split("|")[0], standard: k.split("|")[1], verdict: o.verdict, reason: o.reason, reviewer: "web", at: o.at })));
  }, 0);
  return `<h1>Review queue</h1><p class="lede">Verdicts a human should check: can't-tell, low confidence, judge-vs-rules disagreement on the critical standard, invalid evidence,
  and a random 5% for quality control. Overrides win in every report (here: stored in this browser and applied to the scorecard, timeline and explorer).</p>
  <div class="bar"><select data-r="reason"><option value="">All reasons (${queue.length})</option>${reasons.map(r => `<option value="${r}" ${q.reason === r ? "selected" : ""}>${r.replace(/_/g, " ")} (${queue.filter(i => i.reasons.includes(r)).length})</option>`).join("")}</select>
  <select data-r="day"><option value="">All clinic-days</option>${S.summary.days.map(([c, d]) => `<option value="${dayKey(c, d)}" ${q.day === dayKey(c, d) ? "selected" : ""}>${c} ${d}</option>`).join("")}</select>
  <button id="export">Export ${Object.keys(S.overrides).length} overrides</button></div>${detail}`;
};

P.label = async q => {
  const data = await (await fetch("data/labelling.json")).json();
  const ann = q.ann || "annotator_1", items = data.items, idx = Math.min(Number(q.i || 0), items.length - 1), it = items[idx];
  const store = S.labels[ann] = S.labels[ann] || {}, cur = store[it.segment_id] || {};
  const done = Object.values(store).filter(r => STDS.every(s => r[s])).length;
  setTimeout(() => {
    $("ann").onchange = e => go("label", { ann: e.target.value, i: idx });
    document.querySelectorAll("input[type=radio]").forEach(r => r.onchange = () => { store[it.segment_id] = { ...(store[it.segment_id] || {}), [r.name]: r.value }; lsSet("fdqa_labels", S.labels); });
    $("note").oninput = e => { store[it.segment_id] = { ...(store[it.segment_id] || {}), note: e.target.value }; lsSet("fdqa_labels", S.labels); };
    $("lprev").onclick = () => go("label", { ann, i: Math.max(0, idx - 1) }); $("lnext").onclick = () => go("label", { ann, i: Math.min(items.length - 1, idx + 1) });
    $("lexport").onclick = () => download(`${ann}.json`, { annotator: ann, labels: Object.entries(store).map(([segment_id, r]) => ({ segment_id, ...r })) });
  }, 0);
  return `<h1>Labelling tool</h1><p class="lede">Blind manual audit: redacted text only — no machine roles, no machine verdicts, no synthetic truth.
  120 segments stratified by clinic, hour and hard case (60 validation, 60 holdout). Labels stay in this browser until you export them to
  <span class="kbd">data/manual_audit/${ann}.json</span>; <span class="kbd">python -m eval.report</span> then reports annotator kappa and machine-vs-human agreement.</p>
  <div class="bar"><select id="ann">${["annotator_1", "annotator_2", "adjudicated"].map(a => `<option ${a === ann ? "selected" : ""}>${a}</option>`).join("")}</select>
  <span class="small mute">${done} / ${items.length} complete</span><button id="lexport">Export labels</button></div>
  <div class="segsplit"><div class="card"><h3>Segment ${idx + 1} of ${items.length}</h3><div class="lines">${it.lines.map(l => `<div class="ln" style="grid-template-columns:62px 1fr"><span class="ts">${l.ts}</span><span class="tx">${esc(l.text)}</span></div>`).join("")}</div></div>
  <div class="card">${STDS.map(s => `<div style="margin-bottom:10px"><b class="small">${s} ${esc(stdMeta(it.clinic, s).name)}</b><div class="radios">${VERDICTS.map(v => `<label><input type="radio" name="${s}" value="${v}" ${cur[s] === v ? "checked" : ""}><span>${v === "CANNOT_TELL" ? "can't tell" : v.toLowerCase()}</span></label>`).join("")}</div></div>`).join("")}
  <textarea id="note" rows="2" style="width:100%" placeholder="Note (optional)">${esc(cur.note || "")}</textarea>
  <div class="bar" style="margin-top:8px"><button id="lprev">← Prev</button><button id="lnext" class="pri">Next →</button></div>
  <p class="small mute">Anchor action at ${S.summary.clinics[it.clinic].city}: ${esc(S.summary.clinics[it.clinic].anchor_new)} / ${esc(S.summary.clinics[it.clinic].anchor_returning)}. ${link("rubric", { b: S.summary.clinics[it.clinic].business_type }, "Rubric")}</p></div></div>`;
};

P.accuracy = async q => {
  const ev = S.summary.eval, R = ev.results, sp = q.split || "holdout", hv = ev.headline_variant, h = R[hv][sp];
  const V = ["A", "B", "C", "D"], VN = { A: "A rules", B: "B LLM", C: "C hybrid", D: "D hybrid+esc" };
  const rows = [["Boundary F1 (±1 line)", r => r.boundary.f1], ["Exact-segment rate", r => r.exact_segment_rate], ["Phone precision", r => r.types.PHONE.precision],
    ["Phone recall", r => r.types.PHONE.recall], ["Staff recall", r => r.types.STAFF.recall], ["Nested-call recall", r => r.nested_call_recall],
    ["Speaker accuracy", r => r.speaker_accuracy], ["Speaker macro F1", r => r.speaker_macro_f1], ["Visitor type accuracy", r => r.visitor_type_accuracy],
    ["Verdict agreement", r => r.verdict_agreement], ["Evidence validity", r => r.evidence_validity], ["Evidence supports truth", r => r.evidence_supports_truth]];
  const brk = await (await fetch("data/where_it_breaks.md")).text();
  setTimeout(() => document.querySelectorAll("[data-split]").forEach(b => b.onclick = () => go("accuracy", { split: b.dataset.split })), 0);
  const ma = ev.manual_audit;
  return `<h1>Accuracy</h1><p class="lede">Each stage is measured on its own against synthetic ground truth so errors can be traced to where they start.
  Headline numbers are from the <b>holdout</b>: a physiotherapy clinic, a business type never seen while tuning.</p>
  <div class="bar"><span class="seg-toggle">${["dev", "validation", "holdout"].map(s => `<button data-split="${s}" class="${s === sp ? "on" : ""}">${s}</button>`).join("")}</span></div>
  <h2>Ablation: what each layer adds</h2>
  <div class="card tablewrap"><table><tr><th>Metric</th>${V.map(v => `<th class="n">${VN[v]}</th>`).join("")}</tr>
  ${rows.map(([n, f]) => `<tr><td>${n}</td>${V.map(v => `<td class="n">${R[v][sp] ? pct(f(R[v][sp]), 1) : '<span class="mute">not run</span>'}</td>`).join("")}</tr>`).join("")}
  <tr><td>Wait MAE (seconds)</td>${V.map(v => `<td class="n">${R[v][sp] ? num(R[v][sp].wait_mae_seconds, 1) : '<span class="mute">not run</span>'}</td>`).join("")}</tr>
  <tr><td>Cost per clinic-day</td>${V.map(v => `<td class="n">${R[v][sp] ? "₹" + num(R[v][sp].cost_inr_per_clinic_day) : '<span class="mute">not run</span>'}</td>`).join("")}</tr>
  </table><p class="small mute" style="margin:8px 0 0">B–D need an Anthropic API key; their code is in the repo and runs with <span class="kbd">make nightly eval</span>. Nothing here is estimated.</p></div>
  <div class="grid g2" style="margin-top:12px"><div class="card"><h3>Per standard — variant ${hv}, ${sp}</h3><table><tr><th>Standard</th><th class="n">n</th><th class="n">Agreement</th><th class="n">Kappa</th></tr>
  ${STDS.map(s => `<tr><td>${s} ${esc(S.summary.clinics.HYD1.standards[s].name)}</td><td class="n">${h.standards[s].n}</td><td class="n">${pct(h.standards[s].agreement, 1)}</td><td class="n ${h.standards[s].kappa >= ev.targets.kappa ? "ok" : "no"}">${num(h.standards[s].kappa)}</td></tr>`).join("")}</table>
  <h3 style="margin-top:14px">Where errors start (origin × standard)</h3><table><tr><th>Origin</th>${STDS.map(s => `<th class="n">${s}</th>`).join("")}</tr>
  ${Object.entries(h.origin_by_standard).map(([o, r]) => `<tr><td>${o}</td>${STDS.map(s => `<td class="n">${r[s] || 0}</td>`).join("")}</tr>`).join("")}</table></div>
  <div class="card"><h3>Accuracy per hard case — ${sp}</h3><table><tr><th>Hard case</th><th class="n">Segments</th><th class="n">Found</th><th class="n">Verdict acc.</th></tr>
  ${Object.entries(h.hard_cases).sort((a, b) => a[1].accuracy - b[1].accuracy).map(([k, x]) => `<tr><td><span class="kbd">${k}</span></td><td class="n">${x.segments}</td><td class="n">${pct(x.segment_found_rate)}</td><td class="n">${pct(x.accuracy)}</td></tr>`).join("")}</table></div></div>
  <div class="grid g2" style="margin-top:12px"><div class="card"><h3>Calibration (accuracy by confidence)</h3><table><tr><th>Confidence</th><th class="n">n</th><th class="n">Accuracy</th></tr>
  ${h.calibration.buckets.map(b => `<tr><td>${b.bucket}</td><td class="n">${b.n}</td><td class="n">${pct(b.accuracy)}</td></tr>`).join("")}</table><p class="small mute">ECE ${num(h.calibration.ece, 3)}. Rules confidences are fixed per rule, so calibration is only meaningful for the LLM variants.</p></div>
  <div class="card"><h3>Three agreements</h3><table><tr><td>Annotator vs annotator (rubric clarity)</td><td>${ma.status === "complete" ? "reported" : '<span class="mute">pending labels</span>'}</td></tr>
  <tr><td>Human vs synthetic truth (generator quality)</td><td>${ma.status === "complete" ? "reported" : '<span class="mute">pending labels</span>'}</td></tr>
  <tr><td>Machine vs synthetic truth</td><td>${pct(h.verdict_agreement, 1)}</td></tr></table>
  <p class="small mute">Human annotators rarely agree 100% on tone; if their kappa on a standard is below 0.7 the machine should not be expected to beat it. ${link("label", {}, "Labelling tool →")}</p>
  <h3>Synthetic data</h3><p class="small">${S.summary.generator.lines} lines · render validation ${pct(S.summary.generator.render_validation_rate)} · every hard case ≥ ${Math.min(...Object.values(S.summary.generator.hard_case_counts))} times.</p></div></div>
  <h2>Where it breaks</h2><pre class="md">${esc(brk)}</pre>`;
};

P.rubric = async q => {
  const b = q.b || "physio", r = S.summary.rubrics[b];
  setTimeout(() => document.querySelectorAll("[data-b]").forEach(x => x.onclick = () => go("rubric", { b: x.dataset.b })), 0);
  return `<h1>Rubric (config)</h1><p class="lede">A new desk is a new YAML file, not a new model. The code contains no business-specific words;
  switching the rubric switches the anchor action, examples and thresholds. The holdout physio clinic ran on its own rubric with no code change.</p>
  <div class="bar"><span class="seg-toggle">${Object.keys(S.summary.rubrics).map(k => `<button data-b="${k}" class="${k === b ? "on" : ""}">${esc(S.summary.rubrics[k].display_name)}</button>`).join("")}</span>
  <span class="small mute">config/rubric.${b}.yaml · v${r.version}</span></div>
  <div class="grid g2"><div class="card"><h3>Anchor action</h3><p>New visitors: <b>${esc(r.anchor_action.new)}</b><br>Returning visitors: <b>${esc(r.anchor_action.returning)}</b></p>
  <p class="small mute">Synonyms hint (rules baseline only): ${r.anchor_action.synonyms_hint.map(esc).join(", ")}</p></div>
  <div class="card"><h3>Thresholds</h3><table>${Object.entries(r.thresholds).map(([k, v]) => `<tr><td class="small">${k}</td><td class="n">${v}</td></tr>`).join("")}</table></div></div>
  ${r.standards.map(s => `<div class="card" style="margin-top:12px"><div style="display:flex;justify-content:space-between"><h3>${s.id} ${esc(s.name)}</h3><span class="sev ${s.severity}">${s.severity}</span></div>
  <p class="small">${esc(s.definition)}</p><div class="grid g2 small"><div><b>Pass if</b><ul>${s.pass_if.map(x => `<li>${esc(x)}</li>`).join("")}</ul><b>Pass examples</b>${s.examples.pass.map(x => `<div class="quote">${esc(x)}</div>`).join("")}</div>
  <div><b>Fail if</b><ul>${s.fail_if.map(x => `<li>${esc(x)}</li>`).join("")}</ul><b>Fail examples</b>${s.examples.fail.map(x => `<div class="quote">${esc(x)}</div>`).join("")}</div></div></div>`).join("")}`;
};

function download(name, obj) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 1)], { type: "application/json" }));
  a.download = name; a.click();
}

async function render() {
  const { page, q } = route();
  nav(page);
  try {
    $("main").innerHTML = await P[page](q);
    setTimeout(() => bindDayPicker(page, page === "transcript" ? { mode: q.mode || "raw" } : {}), 0);
  } catch (e) {
    console.error(e);
    $("main").innerHTML = `<h1>Something went wrong</h1><p class="mute">${esc(e.message)}</p>`;
  }
  window.scrollTo(0, 0);
}

(async () => {
  S.summary = await (await fetch("data/summary.json")).json();
  window.addEventListener("hashchange", render);
  render();
})();
