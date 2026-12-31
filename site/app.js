const $ = (id) => document.getElementById(id);
let apps = [];
let category = "";
let note = "";
let catalogGenerated = "";
const ALT = "@alt";  // sidebar entry that is not a category
let limit = 120;  // cards shown before "Show more"
const trendingMode = VibeCatalogView.createTrendingMode();

// Saved apps and last visit live only in this browser; storage can be blocked, so never rely on it.
const load = (key, fallback) => { try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; } };
const save = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch {} };
const saved = new Set(load("saved", []));
const visit = load("visit", {});
if (!visit.seen) visit.since = new Date().toISOString();  // first visit: nothing counts as new
else if (Date.now() - Date.parse(visit.seen) > 30 * 60 * 1000) visit.since = visit.seen;  // reloads keep the NEW marks
visit.seen = new Date().toISOString();
save("visit", visit);
const isNew = (a) => Boolean(a.added) && Date.parse(a.added) > Date.parse(visit.since);

function warnings(a) {
  const found = [];
  if (a.created && Date.now() - Date.parse(a.created) < 30 * 86400000) found.push("Brand new project");
  if (a.stars < 200) found.push("Little-known project");
  // Labels only: the app stays listed and the visitor decides.
  const text = `${a.name} ${a.description}`.replace(/[-_]/g, " ");
  if (/\b(crack(s|ed|er|ing)?|keygen|activator|cheats?|aimbot|wallhack|hwid spoofer|pirated?|piracy)\b/i.test(text)) found.push("May break licences or game rules");
  if (/\b(pentest(ing)?|penetration test(ing)?|exploits?|phishing|keylogger|stealer|ddos|anti detect|hacking)\b/i.test(text)) found.push("Hacking or security-testing tool");
  if (/\b(nsfw|porn\w*|hentai|uncensored|adult content)\b/i.test(text)) found.push("May contain adult content");
  return found;
}
function alternativeTo(a) {
  const text = a.description || "";
  const m = text.match(/\b[Aa]lternative (?:to|for) ((?:[A-Z][\w.+]*)(?: [A-Z][\w.+]*)?)/) || text.match(/\b([A-Z][\w.+]*)[- ][Aa]lternative\b/);
  return m && !/^(open|source|free|a|an|the|local|native|modern|private|better|an?other|oss|foss|lightweight|fast|self)$/i.test(m[1].split(" ")[0])
    ? m[1].replace(/\.$/, "") : null;
}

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
const icon = (a, className = "") => el("img", { src: a.icon || letterIcon(a.name), alt: "", loading: "lazy", className, onerror: (e) => { e.target.onerror = null; e.target.src = letterIcon(a.name); } });
const stats = (a) => `★ ${a.stars.toLocaleString("en")}` + (a.week ? ` · +${a.week.toLocaleString("en")} this week` : a.today ? ` · +${a.today.toLocaleString("en")} today` : a.month ? ` · +${a.month.toLocaleString("en")} this month` : "");
const size = (n) => (n / 1048576).toFixed(1) + " MB";

const badge = (a) => (a.downloads.length ? [...new Set(a.downloads.map((d) => d.platform))].join(", ") : "Source only");

// Plain-language label taken from the file name.
function fileLabel(d) {
  const n = d.name.toLowerCase();
  const arm64 = /arm64|aarch64/.test(n);
  const arm32 = /armv[67]|armhf|armeabi-v7a/.test(n);
  let chip = "";
  if (d.platform === "macOS") chip = arm64 ? "Apple chip (M1 and newer)" : /x64|x86_64|amd64|intel/.test(n) ? "Intel Mac" : "";
  else if (arm64) chip = "ARM64 devices";
  else if (arm32) chip = "32-bit ARM devices";
  else if (d.platform !== "Android") chip = /x64|x86_64|amd64|win64/.test(n) ? "Most PCs (64-bit)" : "";
  const type = n.endsWith(".tar.gz") ? "tar.gz" : n.split(".").pop();
  return `${chip || "Download"} · .${type} · ${size(d.size)}`;
}

// The single file most likely to work on this computer or phone.
function bestFile(a) {
  return VibeDownloadSelection.bestFile(a.downloads, myPlatform(), navigator.userAgent);
}

// One section per system, the visitor's own system first, common PCs before ARM.
function downloadGroups(a, selected = null) {
  const mine = myPlatform();
  const order = ["Windows", "macOS", "Linux", "Android"].sort((x, y) => (y === mine) - (x === mine));
  return order.map((platform) => {
    const files = a.downloads.filter((d) => d.platform === platform && d !== selected)
      .sort((x, y) => (/arm64|aarch64/i.test(x.name) - /arm64|aarch64/i.test(y.name)) * (platform === "macOS" ? -1 : 1));
    if (!files.length) return null;
    return el("section", { className: "os" },
      el("h3", { textContent: platform }),
      ...files.map((d) => Object.assign(link(d.url, fileLabel(d), "btn alt"), { title: d.name })));
  }).filter(Boolean);
}

function show(a) {
  const best = bestFile(a);
  // When a primary build is selected, do not repeat it inside "Other versions".
  const groups = downloadGroups(a, best);
  const hasPlatformBuilds = a.downloads.some((d) => d.platform === myPlatform());
  const heart = el("button", { className: "heart" });
  const paint = () => { heart.textContent = saved.has(a.id) ? "♥ Saved" : "♡ Save"; };
  heart.onclick = () => { saved.has(a.id) ? saved.delete(a.id) : saved.add(a.id); save("saved", [...saved]); paint(); render(); };
  paint();
  const close = el("button", { textContent: "Close", onclick: () => $("detail").close() });
  $("detail").replaceChildren(...[
    el("button", { className: "x", textContent: "✕", ariaLabel: "Close", onclick: () => $("detail").close() }),
    el("div", { className: "detail-heading" },
      icon(a, "detail-app-icon"),
      el("h2", { textContent: a.name })),
    el("p", { className: "meta", textContent: `by ${a.author} · ${stats(a)} · ${a.license || "no license"}` }),
    heart,
    warnings(a).length && el("p", { className: "caution", textContent: `Take care: ${warnings(a).join(", ").toLowerCase()}.` }),
    el("p", { textContent: a.description }),
    a.shot && el("img", { className: "shot", src: a.shot, alt: `Screenshot of ${a.name}`, referrerPolicy: "no-referrer", onerror: (e) => e.target.remove() }),
    el("div", { className: "actions" },
      best && Object.assign(link(best.url, `Download for ${best.platform} (${size(best.size)})`, "btn big"), { title: best.name }),
      best && el("p", { className: "meta", textContent: fileLabel(best) }),
      best && el("details", {}, el("summary", { textContent: "Other versions" }), ...groups),
      ...(best ? [] : groups),
      !best && hasPlatformBuilds && el("p", { className: "meta", textContent: "Choose the version matching your device. Your browser could not identify the CPU architecture with enough confidence to select one automatically." }),
      a.web && link(a.web, "Visit website", "btn alt"),
      link(a.source, "Download source code (ZIP)", a.downloads.length ? "btn alt" : "btn")),
    !a.downloads.length && el("p", { className: "meta", textContent: "No ready installer. The ZIP is source code and needs setup before it runs." }),
    a.buzz && el("p", {}, link(a.buzz.url, `Discussion on ${a.buzz.source} (${a.buzz.points} points)`)),
    el("p", {}, link(a.repo, "Source code"), " · ",
      link(`https://github.com/aehdayb-png/vibecodestore/issues/new?title=${encodeURIComponent("Report: " + a.id)}&body=${encodeURIComponent("What is wrong with this app?\n\n")}`, "Report this app")),
    el("button", { textContent: "Copy link to this app", onclick: (e) => {
      const url = new URL("app/" + a.id.toLowerCase() + "/", location.origin + location.pathname).href;
      (navigator.clipboard?.writeText(url) ?? Promise.reject()).then(() => { e.target.textContent = "Link copied"; }, () => prompt("Copy this link:", url));
    } }),
    " ",
    close,
  ].filter(Boolean));
  history.replaceState(null, "", "#app=" + a.id);
  if (!$("detail").open) $("detail").showModal();
  $("detail").scrollTop = 0;
}

// A shared link such as .../#app=owner/name opens that app.
function openFromLink() {
  if (!location.hash.startsWith("#app=")) return;
  const id = location.hash.slice(5).toLowerCase();
  const app = apps.find((a) => a.id.toLowerCase() === id);
  if (app) show(app);
}
$("detail").addEventListener("close", () => history.replaceState(null, "", location.pathname + location.search));
addEventListener("hashchange", openFromLink);
$("view-trending").onclick = (event) => {
  event.preventDefault();
  const showingTrending = trendingMode.toggle();
  // Start each mode from a predictable, unfiltered view. Visitors can then
  // narrow the selected view with the normal search and filters.
  $("q").value = "";
  $("platform").value = "";
  $("ready").checked = false;
  $("new").checked = false;
  $("saved").checked = false;
  category = "";
  $("sort").value = showingTrending ? "today" : "week";
  $("view-trending").textContent = trendingMode.linkText;
  $("listing-title").textContent = showingTrending ? "Trending today" : "Discover projects";
  limit = 120;
  render();
  $("grid").scrollIntoView({ behavior: "smooth", block: "start" });
};
$("filters").onclick = () => document.querySelector("aside").classList.toggle("open");

function renderTrending() {
  // GitHub Trending's daily star gain is already in catalog.json as "today".
  // Keep this strip independent from the visitor's active category and filters.
  const top = VibeCatalogView.trendingApps(apps).slice(0, 3);
  $("trend-list").replaceChildren(...top.map((a, index) => {
    const item = el("button", { className: "trend-item", type: "button", onclick: () => show(a) },
      el("span", { className: "trend-rank", textContent: `#${index + 1}` }),
      icon(a),
      el("span", { className: "trend-copy" },
        el("strong", { textContent: a.name }),
        el("span", { textContent: a.description || "Open-source project" })),
      el("span", { className: "trend-growth" },
        el("strong", { textContent: `↑ +${a.today.toLocaleString("en")}` }),
        el("small", { textContent: "stars today" })));
    return item;
  }));
  $("trending-updated").textContent = catalogGenerated
    ? `Updated ${new Date(catalogGenerated).toLocaleString("en-GB")}`
    : "Daily GitHub activity";
  $("view-trending").textContent = trendingMode.linkText;
  $("listing-title").textContent = trendingMode.active ? "Trending today" : "Discover projects";
  $("trending").hidden = top.length === 0;
}

function renderCategories(pool) {
  const counts = {};
  for (const a of pool) counts[a.category] = (counts[a.category] || 0) + 1;
  if (category && category !== ALT && !counts[category]) counts[category] = 0;
  const names = Object.keys(counts).sort((x, y) => (x === "Other") - (y === "Other") || x.localeCompare(y));
  $("categories").replaceChildren(...[["", "All apps", pool.length], [ALT, "⇄ Alternatives", pool.filter(alternativeTo).length], ...names.map((n) => [n, n, counts[n]])].map(([value, text, n]) =>
    el("button", { className: value === category ? "cat active" : "cat", onclick: () => { category = value; limit = 120; document.querySelector("aside").classList.remove("open"); render(); } },
      el("span", { textContent: text }), el("span", { textContent: n }))));
}

function render() {
  const q = $("q").value.trim().toLowerCase();
  const p = $("platform").value;
  const key = $("sort").value;
  const onlySaved = $("saved").checked;
  const pool = apps.filter((a) => (onlySaved ? saved.has(a.id) : !$("ready").checked || a.downloads.length) &&
    (!$("new").checked || isNew(a)) && (!p || platforms(a).includes(p)) && `${a.name} ${a.author} ${a.description}`.toLowerCase().includes(q));
  const visiblePool = trendingMode.apply(pool);
  renderCategories(visiblePool);
  const list = visiblePool
    .filter((a) => !category || (category === ALT ? alternativeTo(a) : a.category === category))
    .sort((x, y) => (key === "updated" || key === "added" ? (y[key] || "").localeCompare(x[key] || "") || y.stars - x.stars : (y[key] ?? -Infinity) - (x[key] ?? -Infinity) || y.stars - x.stars));
  const top = list[0];
  $("featured").replaceChildren(...(top ? [el("button", { className: "hero", onclick: () => show(top) },
    icon(top),
    el("span", {},
      el("small", { textContent: `#1 · ${$("sort").selectedOptions[0].textContent}` }),
      el("strong", { textContent: top.name }),
      el("span", { textContent: top.description }),
      el("span", { className: "meta", textContent: `${stats(top)} · ${badge(top)}` })))] : []));
  $("status").textContent = `${list.length} apps${$("ready").checked && !onlySaved ? " ready to install (untick the box to see all)" : ""}${note}`;
  $("more").hidden = list.length <= limit;
  window.shown = list;
  $("grid").replaceChildren(...list.slice(0, limit).map((a) =>
    el("button", { className: "card", onclick: () => show(a) },
      icon(a),
      el("span", { className: "card-content" },
        el("strong", { textContent: (saved.has(a.id) ? "♥ " : "") + a.name }),
        isNew(a) && el("span", { className: "new", textContent: "NEW" }),
        el("span", { className: "meta", textContent: stats(a) + " · " + a.category }),
        alternativeTo(a) && el("span", { className: "meta", textContent: "Alternative to " + alternativeTo(a) }),
        warnings(a).length && el("span", { className: "caution", textContent: warnings(a).join(" · ") }),
        el("span", { className: a.downloads.length ? "badge ready" : "badge", textContent: badge(a) }),
        el("span", { className: "desc", textContent: a.description }),
        a.buzz && el("span", { className: "meta", textContent: "Talked about on " + a.buzz.source })))));
}

$("surprise").onclick = () => {
  const pool = (window.shown || []).filter((a) => a.downloads.length);
  if (pool.length) show(pool[Math.floor(Math.random() * pool.length)]);
};
["q", "platform", "sort", "ready", "new", "saved"].forEach((id) => $(id).addEventListener("input", () => { limit = 120; render(); }));
$("more").onclick = () => { limit += 120; render(); };
fetch("catalog.json")
  .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then((c) => {
    apps = c.apps;
    catalogGenerated = c.generated || "";
    note = ` · updated ${new Date(c.generated).toLocaleString("en-GB")}` + (c.backup ? " · GitHub trending unavailable" : "");
    renderTrending();
    render();
    openFromLink();
  })
  .catch(() => { $("status").textContent = "Catalog not available yet. Run the deploy workflow."; });
