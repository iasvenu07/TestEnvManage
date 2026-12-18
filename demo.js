"use strict";
// Only synthetic fixtures are shipped. Shift the timeline to end today.
const params = new URLSearchParams(location.search);
const get = (k) => params.get(k) || "";
const escapeHTML = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
function link(changes = {}) {
  const p = new URLSearchParams(params);
  p.delete("page");
  for (const [key, value] of Object.entries(changes)) {
    if (value) p.set(key, value);
    else p.delete(key);
  }
  return "?" + escapeHTML(p.toString());
}
const nav = (view) => link({ view, build: null, status: null, q: null });
const build = (id) => link({ view: "detail", build: id });
const fields = ["project", "branch", "environment"];
const views = {
  overview: "Overview",
  runs: "Test runs",
  health: "Test health",
};
const view =
  Object.hasOwn(views, get("view")) || get("view") === "detail"
    ? get("view")
    : "overview";
const day = 86400000;
const iso = (t) => new Date(t).toISOString().slice(0, 10);
const stamp = (r) => Date.parse(r.started_at.replace(" ", "T") + "Z");
const shift =
  Math.floor(Date.now() / day) * day - Date.parse(iso(stamp(sample.runs[0])));
for (const r of sample.runs) {
  r.time = new Date(stamp(r) + shift);
  r.date = iso(r.time);
  r.week = iso(+r.time - ((r.time.getUTCDay() + 6) % 7) * day);
  r.failures = r.bad.length;
  r.status = r.failures ? "failed" : "passed";
}
const filtered = sample.runs.filter(
  (r) =>
    fields.every((k) => !get(k) || r[k] === get(k)) &&
    (!get("start") || r.date >= get("start")) &&
    (!get("end") || r.date <= get("end")),
);
const number = (n) => n.toLocaleString("en-US");
const duration = (n) =>
  Math.floor(Math.round(n) / 60) +
  "m " +
  String(Math.round(n) % 60).padStart(2, "0") +
  "s";
const percent = (n) => (n == null ? "—" : n.toFixed(1) + "%");
function summary(rows) {
  const sum = (k) => rows.reduce((n, r) => n + r[k], 0);
  const passed = sum("passed"),
    failures = sum("failures");
  return {
    runs: rows.length,
    passed,
    failures,
    errors: sum("errors"),
    skipped: sum("skipped"),
    total: sum("total"),
    pass_rate: rows.length ? (100 * passed) / (passed + failures) : null,
    avg_duration: rows.length ? sum("duration") / rows.length : 0,
  };
}
function groups(rows, key) {
  const map = new Map();
  for (const r of rows) {
    const id = key(r);
    if (!map.has(id)) map.set(id, []);
    map.get(id).push(r);
  }
  return [...map];
}
const badge = (s) =>
  `<span class="badge ${s}">${s[0].toUpperCase() + s.slice(1)}</span>`;
const empty = (msg) =>
  `<div class="empty">${msg} <a href="${view === "detail" ? "?view=runs" : "?view=" + view}">Reset</a></div>`;
const table = (cls, labels, body) =>
  `<div class="scroll"><table class="${cls}"><thead><tr>${labels.map((t) => `<th>${t}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table></div>`;
function paged(rows, render) {
  const count = Math.ceil(rows.length / 20);
  const page = Math.max(1, Math.min(count, parseInt(get("page")) || 1));
  return (
    render(rows.slice(20 * (page - 1), 20 * page)) +
    (count > 1
      ? `<div class="pages">${page > 1 ? `<a href="${link({ page: page - 1 })}">Previous</a>` : ""} Page ${page} of ${count} ${page < count ? `<a href="${link({ page: page + 1 })}">Next →</a>` : ""}</div>`
      : "")
  );
}
function filters() {
  return `<div class="toolbar"><h1>${views[view]}</h1><form class="filters" id="filters">
 ${["view", "bucket", "kind", "window"].map((k) => `<input type="hidden" name="${k}" value="${escapeHTML(get(k))}">`).join("")}
 ${fields
   .map(
     (key, i) =>
       `<label class="select">${icons[["project", "branch", "env"][i]]}<select aria-label="${key}" name="${key}"><option value="">All ${["projects", "branches", "environments"][i]}</option>${[
         ...new Set(sample.runs.map((r) => r[key])),
       ]
         .sort()
         .map(
           (x) => `<option ${get(key) === x ? "selected" : ""}>${x}</option>`,
         )
         .join("")}</select>${icons.down}</label>`,
   )
   .join("")}
 <details class="pop dates"><summary class="button">${icons.date} ${get("start") || get("end") ? escapeHTML((get("start") || "Start") + " – " + (get("end") || "Latest")) : "All time"} ${icons.down}</summary>
 <div class="menu"><div class="shortcuts"><button type="button" data-days="7">Last 7 days</button><button type="button" data-days="30">Last 30 days</button><button type="button" data-days="0">All time</button></div>
 <label>From<input type="date" name="start" value="${escapeHTML(get("start"))}"></label><label>Through<input type="date" name="end" value="${escapeHTML(get("end"))}"></label><button class="primary">Apply dates</button></div></details>
 ${[...fields, "start", "end", "q", "status"].some(get) ? `<a href="?view=${view}">Reset</a>` : ""}</form></div>`;
}
function runTable(rows) {
  return rows.length
    ? table(
        "builds",
        [
          "Build",
          "Project",
          "Branch",
          "Environment",
          "Status",
          "Pass rate",
          "Duration",
          "Started",
          "",
        ],
        rows
          .map(
            (r) =>
              `<tr class="run-row"><td><a href="${build(r.id)}">#${r.build_id}</a></td><td><strong>${r.project}</strong></td><td><span class="branch">${icons.branch} ${r.branch}</span></td><td>${r.environment}</td><td>${badge(r.status)}</td><td data-caption="Pass rate">${percent(summary([r]).pass_rate)}</td><td data-caption="Duration">${duration(r.duration)}</td><td data-caption="Started">${r.date.slice(5)} · ${r.time.toISOString().slice(11, 16)}</td><td>${icons.right}</td></tr>`,
          )
          .join(""),
      )
    : empty("No runs found.");
}
function runs() {
  const q = get("q").toLowerCase().replace(/^#/, "");
  const rows = filtered.filter(
    (r) =>
      (!get("status") || r.status === get("status")) &&
      (r.build_id.includes(q) || r.commit_sha.startsWith(q)),
  );
  return `<section class="card"><div class="run-tools"><div class="search">${icons.search}<input form="filters" type="search" name="q" placeholder="Build ID or commit SHA" aria-label="Search runs" value="${escapeHTML(get("q"))}"><button form="filters">Search</button></div>
 <div class="status-tabs">${["", "passed", "failed"].map((s) => `<a href="${link({ status: s })}" ${s === get("status") ? 'aria-current="page"' : ""}>${s ? s[0].toUpperCase() + s.slice(1) : "All"}</a>`).join("")}</div><input form="filters" type="hidden" name="status" value="${escapeHTML(get("status"))}"></div>${paged(rows, runTable)}</section>`;
}
function overview() {
  if (!filtered.length) return empty("No runs match your filters.");
  const s = summary(filtered),
    weekly = get("bucket") === "week";
  const trend = groups(filtered, (r) => (weekly ? r.week : r.date))
    .reverse()
    .map(([date, rows]) => ({ date, ...summary(rows) }));
  const categories = groups(
    filtered.flatMap((r) => r.bad),
    (x) => x[1],
  )
    .map(([category, v]) => ({ category, count: v.length }))
    .sort((a, b) => b.count - a.count);
  const metrics = [
    [
      "runs",
      "Total runs",
      "layers",
      number(s.runs),
      number(s.total) + " tests",
    ],
    [
      "pass_rate",
      "Pass rate",
      "check",
      percent(s.pass_rate),
      number(s.passed) + " passed",
    ],
    [
      "failures",
      "Failed tests",
      "fail",
      number(s.failures),
      "Includes " + number(s.errors) + " errors",
    ],
    [
      "avg_duration",
      "Avg. duration",
      "clock",
      duration(s.avg_duration),
      "Per test run",
    ],
  ];
  return `<div class="metrics">${metrics.map(([k, title, symbol, value, note]) => `<article class="card metric ${k}"><div class="metric-name"><span>${icons[symbol]}</span>${title}</div><a class="value" href="${link({ view: "runs", status: k === "failures" ? "failed" : null })}">${value}</a><div class="note">${note}</div><div class="spark"><canvas data-field="${k}"></canvas></div></article>`).join("")}</div>
 <div class="charts"><section class="card plot"><div class="heading"><h2>Run trends</h2><div class="controls"><label class="select"><select id="metric" aria-label="Trend metric"><option value="pass_rate">Pass rate</option><option value="failures">Failed tests</option><option value="avg_duration">Avg. duration</option></select>${icons.down}</label><div class="toggle"><a class="${weekly ? "" : "current"}" href="${link({ bucket: "day" })}">Daily</a><a class="${weekly ? "current" : ""}" href="${link({ bucket: "week" })}">Weekly</a></div></div></div>
 <div class="line"><canvas id="trend" aria-label="Run trends"></canvas></div></section>
 <section class="card breakdown"><div class="heading"><h2>Failure categories</h2></div>${s.failures ? `<div class="distribution"><div class="ring"><canvas id="donut"></canvas><div><strong>${number(s.failures)}</strong>Failures</div></div><ul class="legend">${categories.map((c) => `<li><i></i><span>${c.category}</span><b>${number(c.count)}</b><small>${percent((100 * c.count) / s.failures)}</small></li>`).join("")}</ul></div>` : '<div class="empty">No failures in these runs</div>'}</section></div>
 <script type="application/json" id="series">${JSON.stringify(trend)}</script><script type="application/json" id="breakdown">${JSON.stringify(categories)}</script>
 <section class="card"><div class="heading"><h2>Recent runs</h2><a href="${nav("runs")}">View all runs ${icons.arrow}</a></div>${runTable(filtered.slice(0, 5))}</section>
 <section class="card"><div class="heading"><h2>Project breakdown</h2></div>${table(
   "projects",
   [
     "Project",
     "Runs",
     "Tests",
     "Passed",
     "Failed + errors",
     "Skipped",
     "Pass rate",
   ],
   groups(filtered, (r) => r.project)
     .map(([project, list]) => {
       const t = summary(list);
       return `<tr><td><a href="${link({ view: "runs", project })}">${project}</a></td>${[t.runs, t.total, t.passed, t.failures, t.skipped].map((n) => `<td>${number(n)}</td>`).join("")}<td>${percent(t.pass_rate)}</td></tr>`;
     })
     .join(""),
 )}</section>`;
}
function detail() {
  const r = sample.runs.find((r) => r.id === Number(get("build")));
  if (!r) return empty("Build not found.");
  const counts = {
    passed: r.passed,
    failed: r.failures - r.errors,
    errors: r.errors,
    skipped: r.skipped,
  };
  return `<a class="back" href="${link({ view: "runs", build: null })}">← Test runs</a>
 <div class="toolbar"><h1>${r.project} / #${r.build_id}</h1>${badge(r.status)}</div>
 <section class="card outcome"><div class="outcome-rate"><strong>${percent(summary([r]).pass_rate)}</strong> Pass rate</div>
 <div class="outcome-data"><div class="strip">${Object.entries(counts)
   .map(([k, n]) => `<span class="part-${k}" style="flex:${n}"></span>`)
   .join("")}</div>
 <div class="counts">${Object.entries(counts)
   .map(([k, n]) => `<span><i class="part-${k}"></i>${n} ${k}</span>`)
   .join("")}</div></div></section>
 <details class="card facts"><summary>${icons.branch} ${r.branch} · ${r.environment} · ${r.commit_sha.slice(0, 8)} <span>Build details ${icons.down}</span></summary><dl>${Object.entries(
   {
     Tests: r.total,
     Duration: duration(r.duration),
     Commit: r.commit_sha,
     Started: r.time.toUTCString(),
   },
 )
   .map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`)
   .join("")}</dl></details>
 <section class="card"><div class="heading"><h2>Failed tests (${r.failures})</h2></div>
 ${
   r.bad
     .map(([i, category, status]) => {
       const [name, suite] = sample.cases[i],
         [type, msg] = sample.messages[category];
       return `<details class="failure"><summary><div><small>${suite} / IntegrationTests</small><h3>${name}</h3><p>${msg}</p></div><span class="badge failed">${category}</span>${icons.down}</summary>
 <div class="trace-tools"><button data-copy>${icons.copy} <span>Copy trace</span></button></div><pre>${status} · ${type}
File "tests/test_${suite}.py", line ${i + 10}, in ${name}
    check_response(response)
${type}: ${msg}</pre></details>`;
     })
     .join("") || '<div class="empty">No failures in this run.</div>'
 }</section>`;
}
function health() {
  const labels = ["Regressions", "New failures", "Fixed tests", "Flaky tests"];
  const index = Math.max(
    0,
    ["regression", "new", "fixed", "flaky"].indexOf(get("kind")),
  );
  const limit = [5, 10, 20, 50].includes(+get("window")) ? +get("window") : 10;
  const rows = [];
  for (const [, list] of groups(filtered, (r) =>
    fields.map((k) => r[k]).join("|"),
  )) {
    const latest = list[0];
    const outcomes = list.slice(0, index === 3 ? limit : 2).map((r) => {
      const statuses = Array(r.total).fill("passed");
      for (const [i] of r.bad) statuses[i] = "failed";
      for (const i of r.skip) statuses[i] = "skipped";
      return statuses;
    });
    sample.cases.forEach(([name, suite], i) => {
      const a = outcomes[0][i],
        b = outcomes[1]?.[i] || "absent";
      const passes = outcomes.filter((x) => x[i] === "passed").length,
        fails = outcomes.filter((x) => x[i] === "failed").length;
      if (
        [
          a === "failed" && b === "passed",
          a === "failed" && ["absent", "skipped"].includes(b),
          a === "passed" && b === "failed",
          passes && fails,
        ][index]
      )
        rows.push(
          `<tr><td><small>${suite} / IntegrationTests</small><br><a href="${build(latest.id)}">${name}</a></td><td>${latest.project}</td><td>${latest.branch}</td><td>${latest.environment}</td><td>${badge(b)}</td><td>${badge(a)}</td>${index === 3 ? `<td>${passes} / ${fails}</td>` : ""}</tr>`,
        );
    });
  }
  return `<section class="card"><div class="health-tabs">${["regression", "new", "fixed", "flaky"].map((kind, i) => `<a class="${index === i ? "current" : ""}" href="${link({ kind })}">${labels[i]}</a>`).join("")}</div>
 <div class="heading"><p>${rows.length} ${labels[index].toLowerCase()} · Compared within each project, branch and environment.</p>${index === 3 ? `<label class="select"><select id="window" aria-label="Runs to compare">${[5, 10, 20, 50].map((n) => `<option value="${link({ window: n })}" ${n === limit ? "selected" : ""}>Last ${n} runs</option>`).join("")}</select>${icons.down}</label>` : ""}</div>
 ${rows.length ? paged(rows, (part) => table("health", ["Test", "Project", "Branch", "Environment", "Previous", "Latest", ...(index === 3 ? ["Pass / Fail"] : [])], part.join(""))) : empty("No matching tests.")}</section>`;
}
document.getElementById("root").innerHTML =
  `<header><div class="wrap bar"><a class="brand" href="./"><img src="mark.svg" width="34" height="34" alt="">TestPulse</a>
<nav aria-label="Main">${Object.entries(views)
    .map(
      ([k, name], i) =>
        `<a href="${nav(k)}" ${(view === "detail" ? "runs" : view) === k ? 'aria-current="page"' : ""}>${icons[["grid", "runs", "pulse"][i]]}${name}</a>`,
    )
    .join("")}</nav>
<details class="profile pop"><summary><span class="avatar">QE</span> Demo ${icons.down}</summary><div class="menu">Synthetic data · 360 runs<br><a href="https://github.com/iasvenu07/TestEnvManage">View source ↗</a></div></details></div></header>
<main class="wrap">${view === "detail" ? "" : filters()}${{ overview, runs, detail, health }[view]()}<footer>TestPulse · Interactive demo with synthetic data · All times in UTC</footer></main>`;
