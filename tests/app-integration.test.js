const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const VibeCatalogView = require("../site/catalog-view.js");
const VibeDownloadSelection = require("../site/download-selection.js");

const ids = [
  "detail", "filters", "sidebar", "view-trending", "sort", "q", "platform",
  "ready", "new", "saved", "listing-title", "grid", "featured", "status",
  "more", "categories", "trend-list", "trending", "trending-updated", "surprise"
];

class FakeElement {
  constructor(tagName = "div", id = "") {
    this.tagName = tagName.toUpperCase();
    this.id = id;
    this.children = [];
    this.handlers = {};
    this.classList = {
      values: new Set(),
      add: (name) => this.classList.values.add(name),
      remove: (name) => this.classList.values.delete(name),
      contains: (name) => this.classList.values.has(name),
      toggle: (name) => {
        if (this.classList.values.has(name)) this.classList.values.delete(name);
        else this.classList.values.add(name);
      }
    };
    this.hidden = false;
    this.checked = false;
    this.open = false;
    this.textContent = "";
    this.style = {};
    this._value = "";
  }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = [...nodes]; }
  addEventListener(name, callback) { this.handlers[name] = callback; }
  dispatch(name, event = {}) { this.handlers[name]?.({ preventDefault() {}, ...event }); }
  scrollIntoView() {}
  showModal() { this.open = true; }
  close() { this.open = false; this.dispatch("close"); }
  get value() { return this._value; }
  set value(value) { this._value = value; }
  get selectedOptions() {
    const labels = {
      week: "This week", added: "Newest added", today: "Today", month: "This month",
      social: "Popular on social media", stars: "Top (all-time stars)", updated: "Recently updated"
    };
    return [{ textContent: labels[this._value] || this._value }];
  }
}

function app(id, today, downloads = []) {
  return {
    id, name: id.split("/")[1], author: id.split("/")[0],
    description: "Sample project " + id, icon: "https://example.test/icons/" + id.replace("/", "-") + ".svg", stars: 100, today, week: 20, month: 40,
    added: "2026-01-01T00:00:00Z", updated: "2026-01-02T00:00:00Z",
    category: "Developer Tools", license: "MIT", repo: "https://github.com/" + id,
    source: "https://github.com/" + id + "/archive/HEAD.zip", web: null,
    downloads
  };
}

function createHarness(catalog, hash = "", userAgent = "Windows NT 10.0; Win64; x64") {
  const elements = new Map();
  for (const id of ids) elements.set(id, new FakeElement("div", id));
  const getElementById = (id) => {
    if (!elements.has(id)) elements.set(id, new FakeElement("div", id));
    return elements.get(id);
  };
  const aside = getElementById("sidebar");
  const document = {
    getElementById,
    createElement: (tag) => new FakeElement(tag),
    querySelector: (selector) => selector === "aside" ? aside : null
  };
  getElementById("sort").value = "week";
  const sandbox = {
    document,
    window: null,
    navigator: { userAgent },
    localStorage: { getItem: () => null, setItem: () => {} },
    location: { hash, origin: "https://vibecodestore.net", pathname: "/", search: "" },
    history: { replaceState: () => {} },
    addEventListener: () => {},
    fetch: async () => ({ ok: true, json: async () => catalog }),
    VibeCatalogView,
    VibeDownloadSelection,
    URL,
    Date,
    Math: Object.create(Math),
    console
  };
  sandbox.window = sandbox;
  sandbox.Math.random = () => 0;
  const source = fs.readFileSync(require.resolve("../site/app.js"), "utf8");
  vm.runInNewContext(source, sandbox, { filename: "site/app.js" });
  return { sandbox, get: getElementById };
}

const downloads = [{ platform: "Windows", name: "sample-win64.exe", size: 1024, url: "https://example.test/sample.exe" }];
const alternative = { ...app("sample/alternative", 1), description: "An open-source Alternative to Notion" };
const catalog = {
  generated: "2027-01-01T00:00:00Z",
  apps: [app("sample/hot", 25, downloads), app("sample/warm", 4, downloads),
    app("sample/source-only", null), alternative]
};

async function readyHarness() {
  const harness = createHarness(catalog);
  await new Promise((resolve) => setImmediate(resolve));
  return harness;
}

test("actual homepage app starts with install-only unchecked and includes source-only projects", async () => {
  const { sandbox, get } = await readyHarness();
  assert.equal(get("ready").checked, false);
  assert.equal(sandbox.shown.length, 4);
  assert.equal(get("grid").children.length, 4);
  assert.equal((typeof get("surprise").onclick === "function"), true);
});

test("actual View all trending click filters the list and toggles back to all apps", async () => {
  const { sandbox, get } = await readyHarness();
  get("q").value = "this query should be cleared";
  get("platform").value = "macOS";
  get("ready").checked = true;
  get("new").checked = true;
  get("saved").checked = true;
  get("view-trending").onclick({ preventDefault() {} });

  assert.equal(get("q").value, "");
  assert.equal(get("platform").value, "");
  assert.equal(get("ready").checked, false);
  assert.equal(get("new").checked, false);
  assert.equal(get("saved").checked, false);
  assert.deepEqual(Array.from(sandbox.shown, (item) => item.id), ["sample/hot", "sample/warm", "sample/alternative"]);
  assert.equal(get("sort").value, "today");
  assert.equal(get("listing-title").textContent, "Trending today");
  assert.equal(get("view-trending").textContent, "View all apps →");

  get("view-trending").onclick({ preventDefault() {} });
  assert.deepEqual(Array.from(sandbox.shown, (item) => item.id), ["sample/hot", "sample/warm", "sample/source-only", "sample/alternative"]);
  assert.equal(get("sort").value, "week");
  assert.equal(get("listing-title").textContent, "Discover projects");
  assert.equal(get("view-trending").textContent, "View all trending →");
});

test("Ready-to-install filter still narrows source-only projects when activated", async () => {
  const { sandbox, get } = await readyHarness();
  get("ready").checked = true;
  get("ready").dispatch("input");
  assert.deepEqual(Array.from(sandbox.shown, (item) => item.id), ["sample/hot", "sample/warm"]);
});

test("Surprise Me opens an installable project from the current filtered result set", async () => {
  const { get } = await readyHarness();
  get("q").value = "warm";
  get("q").dispatch("input");
  get("surprise").onclick();
  assert.equal(get("detail").open, true);
  assert.equal(get("detail").children.find((child) => child.className === "detail-heading").children.find((child) => child.tagName === "H2").textContent, "warm");
  assert.equal(get("detail").children.some((child) => child.className === "heart"), true);
});


test("search and Alternatives category narrow the actual rendered result set", async () => {
  const { sandbox, get } = await readyHarness();
  get("q").value = "warm";
  get("q").dispatch("input");
  assert.deepEqual(Array.from(sandbox.shown, (item) => item.id), ["sample/warm"]);

  get("q").value = "";
  get("q").dispatch("input");
  get("categories").children[1].onclick();
  assert.deepEqual(Array.from(sandbox.shown, (item) => item.id), ["sample/alternative"]);
});

test("Saved only includes apps saved from the real detail dialog", async () => {
  const { sandbox, get } = await readyHarness();
  get("grid").children[0].onclick();
  assert.equal(get("detail").open, true);
  const saveButton = get("detail").children.find((child) => child.className === "heart");
  assert.ok(saveButton);
  saveButton.onclick();
  get("saved").checked = true;
  get("saved").dispatch("input");
  assert.deepEqual(Array.from(sandbox.shown, (item) => item.id), ["sample/hot"]);
});

test("shared app deep links open the matching detail dialog after catalog load", async () => {
  const { get } = createHarness({ generated: catalog.generated, apps: catalog.apps }, "#app=sample/warm");
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(get("detail").open, true);
  assert.equal(get("detail").children.find((child) => child.className === "detail-heading").children.find((child) => child.tagName === "H2").textContent, "warm");
});


test("detail dialog places the catalog icon next to the app name and safely falls back", async () => {
  const withIcon = app("sample/icon-app", 2, downloads);
  const first = createHarness({ generated: catalog.generated, apps: [withIcon] });
  await new Promise((resolve) => setImmediate(resolve));
  first.get("grid").children[0].onclick();
  const heading = first.get("detail").children.find((child) => child.className === "detail-heading");
  assert.ok(heading);
  assert.equal(heading.children[0].className, "detail-app-icon");
  assert.equal(heading.children[0].src, withIcon.icon);
  assert.equal(heading.children[1].tagName, "H2");
  assert.equal(heading.children[1].textContent, withIcon.name);

  const withoutIcon = { ...withIcon, id: "sample/no-icon", name: "No Icon", icon: null };
  const second = createHarness({ generated: catalog.generated, apps: [withoutIcon] });
  await new Promise((resolve) => setImmediate(resolve));
  second.get("grid").children[0].onclick();
  const fallbackHeading = second.get("detail").children.find((child) => child.className === "detail-heading");
  const fallbackIcon = fallbackHeading.children[0];
  assert.ok(fallbackIcon.src.startsWith("data:image/svg+xml,"));

  const broken = { ...withIcon, id: "sample/broken-icon", name: "Broken Icon" };
  const third = createHarness({ generated: catalog.generated, apps: [broken] });
  await new Promise((resolve) => setImmediate(resolve));
  third.get("grid").children[0].onclick();
  const brokenIcon = third.get("detail").children.find((child) => child.className === "detail-heading").children[0];
  brokenIcon.onerror({ target: brokenIcon });
  assert.ok(brokenIcon.src.startsWith("data:image/svg+xml,"));
  assert.equal(brokenIcon.onerror, null);
});

test("Mac builds with ambiguous CPU architecture offer versions instead of a guessed default", async () => {
  const macApp = app("sample/mac-builds", null, [
    { platform: "macOS", name: "app-x64.dmg", size: 1024, url: "https://example.test/app-x64.dmg" },
    { platform: "macOS", name: "app-arm64.dmg", size: 1024, url: "https://example.test/app-arm64.dmg" }
  ]);
  const { get } = createHarness({ generated: catalog.generated, apps: [macApp] },
    "#app=sample/mac-builds", "Macintosh; Intel Mac OS X 10_15_7");
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(get("detail").open, true);
  const actions = get("detail").children.find((child) => child.className === "actions");
  assert.ok(actions);
  assert.equal(actions.children.some((child) => child.className === "btn big"), false);
  assert.equal(actions.children.filter((child) => child.className === "os").length, 1);
  assert.equal(actions.children.some((child) => child.textContent.includes("could not identify the CPU architecture")), true);
});

test("show more continues pagination beyond the first 120 projects", async () => {
  const manyApps = Array.from({ length: 121 }, (_, index) =>
    app("sample/project-" + index, index + 1, downloads));
  const { sandbox, get } = createHarness({ generated: "2027-01-01T00:00:00Z", apps: manyApps });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(get("grid").children.length, 120);
  assert.equal(get("more").hidden, false);
  get("more").onclick();
  assert.equal(get("grid").children.length, 121);
  assert.equal(get("more").hidden, true);
});
