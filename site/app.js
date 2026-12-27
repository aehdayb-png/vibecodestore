const $ = (id) => document.getElementById(id);
let apps = [];
let category = "";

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
const icon = (a) => el("img", { src: a.icon, alt: "", loading: "lazy", onerror: (e) => { e.target.onerror = null; e.target.src = "icon.svg"; } });
const size = (n) => (n / 1048576).toFixed(1) + " MB";

function show(a) {
  const mine = myPlatform();
  const files = [...a.downloads].sort((x, y) => (y.platform === mine) - (x.platform === mine));
  const close = el("button", { textContent: "Close", onclick: () => $("detail").close() });
  $("detail").replaceChildren(
    el("h2", { textContent: a.name }),
    el("p", { className: "meta", textContent: `by ${a.author} · ★ ${a.stars} · ${a.license || "no license"}` }),
    el("p", { textContent: a.description }),
    el("div", { className: "actions" },
      a.web && link(a.web, "Visit website", "btn"),
      ...files.map((d) => link(d.url, `Download for ${d.platform}: ${d.name} (${size(d.size)})`, "btn"))),
    el("p", {}, link(a.repo, "Source code")),
    close,
  );
  $("detail").showModal();
}

function renderCategories(pool) {
  const counts = {};
  for (const a of pool) counts[a.category] = (counts[a.category] || 0) + 1;
  if (category && !counts[category]) counts[category] = 0;
  const names = Object.keys(counts).sort((x, y) => (x === "Other") - (y === "Other") || x.localeCompare(y));
  $("categories").replaceChildren(...[["", "All apps", pool.length], ...names.map((n) => [n, n, counts[n]])].map(([value, text, n]) =>
    el("button", { className: value === category ? "cat active" : "cat", onclick: () => { category = value; render(); } },
      el("span", { textContent: text }), el("span", { textContent: n }))));
}

function render() {
  const q = $("q").value.trim().toLowerCase();
  const p = $("platform").value;
  const key = $("sort").value;
  const pool = apps.filter((a) => (!p || platforms(a).includes(p)) && `${a.name} ${a.author} ${a.description}`.toLowerCase().includes(q));
  renderCategories(pool);
  const list = pool
    .filter((a) => !category || a.category === category)
    .sort((x, y) => (key === "updated" ? y.updated.localeCompare(x.updated) : (y[key] ?? -Infinity) - (x[key] ?? -Infinity) || y.stars - x.stars));
  const top = list[0];
  $("featured").replaceChildren(...(top ? [el("button", { className: "hero", onclick: () => show(top) },
    icon(top),
    el("span", {},
      el("small", { textContent: `#1 · ${$("sort").selectedOptions[0].textContent}` }),
      el("strong", { textContent: top.name }),
      el("span", { textContent: top.description }),
      el("span", { className: "meta", textContent: `★ ${top.stars} · ${platforms(top).join(", ")}` })))] : []));
  $("status").textContent = `${list.length} apps`;
  $("grid").replaceChildren(...list.map((a) =>
    el("button", { className: "card", onclick: () => show(a) },
      icon(a),
      el("strong", { textContent: a.name }),
      el("span", { className: "meta", textContent: `★ ${a.stars} · ${a.category} · ${platforms(a).join(", ")}` }),
      el("span", { className: "desc", textContent: a.description }))));
}

["q", "platform", "sort"].forEach((id) => $(id).addEventListener("input", render));
fetch("catalog.json")
  .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then((c) => { apps = c.apps; render(); })
  .catch(() => { $("status").textContent = "Catalog not available yet. Run the deploy workflow."; });
