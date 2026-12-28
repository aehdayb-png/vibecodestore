const $ = (id) => document.getElementById(id);
let apps = [];
let category = "";
let note = "";
let limit = 120;  // cards shown before "Show more"

// All repo data is untrusted: build nodes with textContent, never innerHTML.
function el(tag, props = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids.filter(Boolean));
  return node;
}
const link = (href, text, cls) =>
  el("a", { href: href.startsWith("https://") ? href : "#", textContent: text, className: cls, target: "_blank", rel: "noopener noreferrer" });
const platforms = (a) => [...new Set([...(a.web ? ["Website"] : []), ...a.downloads.map((d) => d.platform)])];
const myPlatform = () => {
  const ua = navigator.userAgent;
  return /Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "Website" : /Windows/.test(ua) ? "Windows"
    : /Mac/.test(ua) ? "macOS" : /Linux/.test(ua) ? "Linux" : "Website";
};
// Owner's picture; if it cannot load, a coloured tile with the app's first letter.
function letterIcon(name) {
  const hue = [...name].reduce((h, c) => (h * 31 + c.codePointAt(0)) % 360, 0);
  const letter = (name.match(/[\p{L}\p{N}]/u) || ["?"])[0].toUpperCase();
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="hsl(${hue},55%,42%)"/>` +
    `<text x="32" y="43" font-family="sans-serif" font-size="32" font-weight="700" text-anchor="middle" fill="#fff">${letter}</text></svg>`;
  return "data:image/svg+xml," + encodeURIComponent(svg);
}
const icon = (a) => el("img", { src: a.icon, alt: "", loading: "lazy", onerror: (e) => { e.target.onerror = null; e.target.src = letterIcon(a.name); } });
const stats = (a) => `★ ${a.stars.toLocaleString("en")}` + (a.week ? ` · +${a.week.toLocaleString("en")} this week` : a.today ? ` · +${a.today.toLocaleString("en")} today` : a.month ? ` · +${a.month.toLocaleString("en")} this month` : "");
const size = (n) => (n / 1048576).toFixed(1) + " MB";

const badge = (a) => (a.downloads.length ? [...new Set(a.downloads.map((d) => d.platform))].join(", ") : "Source only");

// Plain-language label taken from the file name.
function fileLabel(d) {
  const n = d.name.toLowerCase();
  const arm = /arm64|aarch64/.test(n);
  let chip = "";
  if (d.platform === "macOS") chip = arm ? "Apple chip (M1 and newer)" : /x64|x86_64|amd64|intel/.test(n) ? "Intel Mac" : "";
  else if (d.platform !== "Android") chip = arm ? "ARM devices" : /x64|x86_64|amd64|win64/.test(n) ? "Most PCs (64-bit)" : "";
  const type = n.endsWith(".tar.gz") ? "tar.gz" : n.split(".").pop();
  return `${chip || "Download"} · .${type} · ${size(d.size)}`;
}

// One section per system, the visitor's own system first, common PCs before ARM.
function downloadGroups(a) {
  const mine = myPlatform();
  const order = ["Windows", "macOS", "Linux", "Android"].sort((x, y) => (y === mine) - (x === mine));
  return order.map((platform) => {
    const files = a.downloads.filter((d) => d.platform === platform)
      .sort((x, y) => (/arm64|aarch64/i.test(x.name) - /arm64|aarch64/i.test(y.name)) * (platform === "macOS" ? -1 : 1));
    if (!files.length) return null;
    return el("section", { className: "os" },
      el("h3", { textContent: platform }),
      ...files.map((d) => Object.assign(link(d.url, fileLabel(d), "btn"), { title: d.name })));
  }).filter(Boolean);
}

function show(a) {
  const close = el("button", { textContent: "Close", onclick: () => $("detail").close() });
  $("detail").replaceChildren(...[
    el("h2", { textContent: a.name }),
    el("p", { className: "meta", textContent: `by ${a.author} · ${stats(a)} · ${a.license || "no license"}` }),
    el("p", { textContent: a.description }),
    a.shot && el("img", { className: "shot", src: a.shot, alt: `Screenshot of ${a.name}`, referrerPolicy: "no-referrer", onerror: (e) => e.target.remove() }),
    el("div", { className: "actions" },
      a.web && link(a.web, "Visit website", "btn"),
      ...downloadGroups(a),
      link(a.source, "Download source code (ZIP)", a.downloads.length ? "btn alt" : "btn")),
    !a.downloads.length && el("p", { className: "meta", textContent: "No ready installer. The ZIP is source code and needs setup before it runs." }),
    a.buzz && el("p", {}, link(a.buzz.url, `Discussion on ${a.buzz.source} (${a.buzz.points} points)`)),
    el("p", {}, link(a.repo, "Source code")),
    close,
  ].filter(Boolean));
  $("detail").showModal();
}

function renderCategories(pool) {
  const counts = {};
  for (const a of pool) counts[a.category] = (counts[a.category] || 0) + 1;
  if (category && !counts[category]) counts[category] = 0;
  const names = Object.keys(counts).sort((x, y) => (x === "Other") - (y === "Other") || x.localeCompare(y));
  $("categories").replaceChildren(...[["", "All apps", pool.length], ...names.map((n) => [n, n, counts[n]])].map(([value, text, n]) =>
    el("button", { className: value === category ? "cat active" : "cat", onclick: () => { category = value; limit = 120; render(); } },
      el("span", { textContent: text }), el("span", { textContent: n }))));
}

function render() {
  const q = $("q").value.trim().toLowerCase();
  const p = $("platform").value;
  const key = $("sort").value;
  const pool = apps.filter((a) => (!$("ready").checked || a.downloads.length) && (!p || platforms(a).includes(p)) && `${a.name} ${a.author} ${a.description}`.toLowerCase().includes(q));
  renderCategories(pool);
  const list = pool
    .filter((a) => !category || a.category === category)
    .sort((x, y) => (key === "updated" || key === "added" ? (y[key] || "").localeCompare(x[key] || "") || y.stars - x.stars : (y[key] ?? -Infinity) - (x[key] ?? -Infinity) || y.stars - x.stars));
  const top = list[0];
  $("featured").replaceChildren(...(top ? [el("button", { className: "hero", onclick: () => show(top) },
    icon(top),
    el("span", {},
      el("small", { textContent: `#1 · ${$("sort").selectedOptions[0].textContent}` }),
      el("strong", { textContent: top.name }),
      el("span", { textContent: top.description }),
      el("span", { className: "meta", textContent: `${stats(top)} · ${badge(top)}` })))] : []));
  $("status").textContent = `${list.length} apps${$("ready").checked ? " ready to install (untick the box to see all)" : ""}${note}`;
  $("more").hidden = list.length <= limit;
  $("grid").replaceChildren(...list.slice(0, limit).map((a) =>
    el("button", { className: "card", onclick: () => show(a) },
      icon(a),
      el("strong", { textContent: a.name }),
      el("span", { className: "meta", textContent: `${stats(a)} · ${a.category}` }),
      el("span", { className: a.downloads.length ? "badge ready" : "badge", textContent: badge(a) }),
      el("span", { className: "desc", textContent: a.description }),
      a.buzz && el("span", { className: "meta", textContent: `Talked about on ${a.buzz.source}` }))));
}

["q", "platform", "sort", "ready"].forEach((id) => $(id).addEventListener("input", () => { limit = 120; render(); }));
$("more").onclick = () => { limit += 120; render(); };
fetch("catalog.json")
  .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then((c) => {
    apps = c.apps;
    note = ` · updated ${new Date(c.generated).toLocaleString("en-GB")}` + (c.backup ? " · GitHub trending unavailable" : "");
    render();
  })
  .catch(() => { $("status").textContent = "Catalog not available yet. Run the deploy workflow."; });
