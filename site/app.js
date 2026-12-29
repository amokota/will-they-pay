"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const norm = s => s.toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9]+/g, " ").trim();
const VERDICT = { low: "Low risk of late payment", medium: "Some risk of late payment", high: "High risk of late payment" };

// Best matches first: name starts with the text, then a word does, then anywhere.
function search(items, text, max = 8) {
  const q = norm(text);
  if (q.length < 2) return [];
  const hits = [];
  for (const it of items) {
    const rank = it.k.startsWith(q) || norm(it.c || "") === q ? 0 : it.k.includes(" " + q) ? 1 : it.k.includes(q) ? 2 : -1;
    if (rank >= 0) hits.push([rank, it]);
  }
  return hits.sort((a, b) => a[0] - b[0] || a[1].k.length - b[1].k.length).slice(0, max).map(h => h[1]);
}

function chart(c) {
  const small = innerWidth < 520, pts = c.h.slice(small ? -6 : -12), W = small ? 330 : 660, H = 230, L = 42, B = 188, T = 14, step = (W - L - 40) / pts.length;
  const x = i => L + 14 + i * step, y = v => B - v / 100 * (B - T), n = pts.length;
  const grid = [0, 50, 100].map(v => `<line x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="#d5ddd8"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end" fill="#56645e">${v}%</text>`).join("");
  const every = Math.ceil(n / (small ? 3 : 6));
  const months = pts.map((p, i) => (n - 1 - i) % every ? "" : `<text x="${x(i)}" y="${B + 22}" text-anchor="middle" fill="#56645e">${p[0].slice(0, 7)}</text>`).join("");
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Share of invoices paid late in the last ${n} reports. Latest ${pts[n - 1][1]} percent. Next estimate ${c.l} percent, range ${c.lo} to ${c.hi}.">
${grid}<polyline points="${pts.map((p, i) => x(i) + "," + y(p[1])).join(" ")}" fill="none" stroke="#17241f" stroke-width="2.5"/>
${pts.map((p, i) => `<circle cx="${x(i)}" cy="${y(p[1])}" r="4" fill="#17241f"><title>Report ending ${p[0]}: ${p[1]}% late</title></circle>`).join("")}
<line x1="${x(n)}" x2="${x(n)}" y1="${y(c.lo)}" y2="${y(c.hi)}" stroke="var(--c)" stroke-width="12" stroke-linecap="round" opacity=".3"/>
<circle cx="${x(n)}" cy="${y(c.l)}" r="6" fill="var(--c)"/><text x="${x(n)}" y="${B + (every === 1 ? 38 : 22)}" text-anchor="middle" fill="var(--c)" font-weight="600">Next</text>${months}</svg>`;
}

function show(c) {
  if (c.old) {
    $("out").innerHTML = `<article><p class="name">${esc(c.n)}</p><p class="verdict">No recent report</p><p>Its last report is more than 18 months old, so we do not score it. That does not mean it is safe. Ask for references and part of the money upfront.</p></article>`;
    return;
  }
  const li = a => `<ul>${a.map(s => `<li>${esc(s)}</li>`).join("")}</ul>`;
  $("out").innerHTML = `<article class="${c.b}"><p class="name">${esc(c.n)}</p>
<p class="verdict">${VERDICT[c.b]}</p>
<p>We expect about <strong>${c.l}%</strong> of its invoices to be paid late next period, most likely between ${c.lo}% and ${c.hi}%. The chance that at least half are late is <strong>${c.r < 1 ? "under 1" : c.r > 99 ? "over 99" : c.r}%</strong>.</p>
<h2>Why</h2>${c.w.length ? li(c.w) : "<p>No single fact stands out. The score comes from its whole record; see the chart below.</p>"}
<h2>What to do</h2>${li(c.a)}<p class="soft" style="margin-top:10px">These steps are our rules of thumb, not legal advice.</p>
<h2>Invoices paid late, by report</h2>${chart(c)}
<p class="soft" style="margin-top:8px">The bar shows the likely range. In our test on 2025–2026 reports, the true value was inside it about 3 times out of 4.</p>
<p><a href="${esc(c.u)}" target="_blank" rel="noopener">See the official report</a></p></article>`;
}

if (typeof document !== "undefined" && window.WTP) {
  const items = [...WTP.companies, ...WTP.stale.map(n => ({ n, old: true }))].map(c => ({ ...c, k: norm(c.n) }));
  const q = $("q"), list = $("list");
  let found = [], at = -1;
  $("date").textContent = WTP.sample ? "Showing made-up sample companies. Try “example”. Run build.py for real scores." : `Updated ${WTP.date}. ${WTP.companies.length.toLocaleString("en")} companies scored.`;
  const close = () => { list.hidden = true; q.setAttribute("aria-expanded", "false"); q.removeAttribute("aria-activedescendant"); at = -1; };
  const mark = i => {
    at = i;
    [...list.children].forEach((e, j) => e.setAttribute("aria-selected", j === i));
    if (i >= 0) { q.setAttribute("aria-activedescendant", "o" + i); list.children[i].scrollIntoView({ block: "nearest" }); }
  };
  const pick = i => { const c = found[i]; if (c) { q.value = c.n; close(); show(c); } };
  q.addEventListener("input", () => {
    found = search(items, q.value);
    $("out").innerHTML = !found.length && norm(q.value).length > 1
      ? "<article><p class='name'>No match</p><p>Only large UK companies have to publish these reports. A missing company is not a safe one: ask for references and part of the money upfront.</p></article>" : "";
    if (!found.length) return close();
    list.innerHTML = found.map((c, i) => `<li role="option" id="o${i}" aria-selected="false">${esc(c.n)}<small>${c.old ? "No recent report" : "Company number " + esc(c.c)}</small></li>`).join("");
    list.hidden = false; q.setAttribute("aria-expanded", "true"); mark(0);
  });
  q.addEventListener("keydown", e => {
    if (list.hidden) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); mark((at + (e.key === "ArrowDown" ? 1 : -1) + found.length) % found.length); }
    else if (e.key === "Enter") { e.preventDefault(); pick(at); }
    else if (e.key === "Escape") close();
  });
  list.addEventListener("mousedown", e => { e.preventDefault(); const o = e.target.closest("[role=option]"); if (o) pick([...list.children].indexOf(o)); });
  q.addEventListener("blur", close);
}
