const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const SITE = path.join(ROOT, "site");
const OUT = path.join(ROOT, "artifacts");
fs.mkdirSync(OUT, { recursive: true });

const icon = "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#3989f5"/><text x="32" y="43" font-size="32" text-anchor="middle" fill="white">V</text></svg>');
const file = (platform, name) => ({ platform, name, size: 23456789, url: "https://example.com/releases/" + encodeURIComponent(name), count: 0, sha256: "a".repeat(64) });
const app = (id, name, today, description, category, downloads = []) => ({
  id, name, author: id.split("/")[0], description, category, stars: 15000,
  today, week: today ? today * 4 : 0, month: today ? today * 12 : 0,
  social: today ? today * 2 : null, added: "2026-12-31T10:00:00Z",
  updated: "2026-12-31T12:00:00Z", created: "2026-01-01T00:00:00Z",
  language: "TypeScript", license: "MIT", repo: "https://github.com/" + id,
  source: "https://github.com/" + id + "/archive/HEAD.zip", web: null,
  downloads, buzz: { source: "Hacker News", points: 42, url: "https://news.ycombinator.com/" },
  shot: null, icon
});
const apps = [
  app("qa/alpha", "Alpha Desktop", 150, "A desktop project with x64 and ARM release builds.", "Developer Tools", [
    file("Windows", "alpha-win-x64.exe"), file("Windows", "alpha-win-arm64.exe"),
    file("Linux", "alpha-linux-x86_64.AppImage")
  ]),
  app("qa/beta", "Beta Notes", 90, "An open-source alternative to Notion for lightweight notes.", "Productivity"),
  app("qa/gamma", "Gamma Viewer", 35, "A universal media viewer with desktop releases.", "Video & Photo", [
    file("macOS", "gamma-macos-x64.dmg"), file("macOS", "gamma-macos-arm64.dmg")
  ]),
  app("qa/android", "Android Utility", null, "Android app with 32-bit and 64-bit ARM packages.", "Mobile Tools", [
    file("Android", "android-armeabi-v7a.apk"), file("Android", "android-arm64-v8a.apk")
  ]),
  app("qa/source-only", "Source Only Tool", null, "A source-only development library.", "Developer Tools"),
  app("qa/web-only", "Web Only", null, "A browser-based tool with no installer.", "Productivity")
];
for (let i = 1; i <= 125; i++) {
  apps.push(app("qa/filler-" + i, "Filler Project " + i, null,
    "A test-only project for pagination and layout checks.", i % 2 ? "Developer Tools" : "Productivity",
    i % 5 === 0 ? [] : [file("Windows", "filler-" + i + "-x64.exe")]));
}
const catalog = { generated: "2027-01-01T00:00:00.000Z", backup: false, apps };

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, "http://127.0.0.1").pathname;
  if (pathname === "/catalog.json") {
    res.writeHead(200, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" });
    res.end(JSON.stringify(catalog));
    return;
  }
  const relative = pathname === "/" ? "index.html" : decodeURIComponent(pathname.slice(1));
  const target = path.resolve(SITE, relative);
  if (!target.startsWith(SITE + path.sep) && target !== path.join(SITE, "index.html")) {
    res.writeHead(403); res.end("Forbidden"); return;
  }
  let actual = target;
  if (fs.existsSync(actual) && fs.statSync(actual).isDirectory()) actual = path.join(actual, "index.html");
  fs.readFile(actual, (error, data) => {
    if (error) { res.writeHead(404); res.end("Not found"); return; }
    const ext = path.extname(actual);
    const types = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json" };
    res.writeHead(200, { "content-type": types[ext] || "application/octet-stream", "cache-control": "no-store" });
    res.end(data);
  });
});

const failures = [];
let passes = 0;
async function check(name, fn) {
  try { await fn(); passes++; process.stdout.write("PASS " + name + "\n"); }
  catch (error) { failures.push({ name, error: error.message }); process.stdout.write("FAIL " + name + ": " + error.message + "\n"); }
}
function noOverflow(metrics) {
  assert.ok(metrics.scrollWidth <= metrics.innerWidth + 1,
    "horizontal overflow: document " + metrics.scrollWidth + "px, viewport " + metrics.innerWidth + "px");
}

(async () => {
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const base = "http://127.0.0.1:" + server.address().port;
  const browser = await chromium.launch({ headless: true });
  const winUA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36";
  try {
    const desktop = await browser.newContext({ viewport: { width: 1440, height: 1000 }, userAgent: winUA });
    const page = await desktop.newPage();
    const pageErrors = [];
    page.on("pageerror", (error) => pageErrors.push(error.message));
    await page.goto(base + "/", { waitUntil: "networkidle" });
    await page.locator("#grid .card").first().waitFor();

    await check("desktop loads catalog, Trending Today and featured app", async () => {
      assert.equal(await page.locator("#grid .card").count(), 120);
      assert.equal(await page.locator("#more").isVisible(), true);
      assert.equal(await page.locator("#trend-list .trend-item").count(), 3);
      assert.equal(await page.locator("#featured .hero").count(), 1);
      const cardLayout = await page.locator("#grid .card").first().evaluate((card) => {
        const icon = card.querySelector(":scope > img").getBoundingClientRect();
        const content = card.querySelector(".card-content").getBoundingClientRect();
        return { iconRight: icon.right, contentLeft: content.left,
          iconCenter: icon.top + icon.height / 2, contentCenter: content.top + content.height / 2 };
      });
      assert.ok(cardLayout.iconRight <= cardLayout.contentLeft, "app icon and text should occupy separate columns");
      assert.ok(Math.abs(cardLayout.iconCenter - cardLayout.contentCenter) < 22, "app icon should align with the center of its content");
      assert.equal(await page.locator("#ready").isChecked(), false);
      assert.equal(await page.locator("#surprise").count(), 1);
      noOverflow(await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth })));
    });
    await page.screenshot({ path: path.join(OUT, "desktop-home.png"), fullPage: false });

    await check("responsive layout has no horizontal overflow at common viewport widths", async () => {
      for (const width of [320, 360, 375, 390, 700, 701, 768, 900, 1024, 1100, 1280, 1440, 1920]) {
        await page.setViewportSize({ width, height: 900 });
        const metrics = await page.evaluate(() => ({
          scrollWidth: document.documentElement.scrollWidth,
          innerWidth,
          cardCount: document.querySelectorAll("#grid .card").length,
          featuredVisible: getComputedStyle(document.querySelector("#featured .hero")).display !== "none"
        }));
        assert.ok(metrics.scrollWidth <= metrics.innerWidth + 1,
          width + "px viewport overflowed to " + metrics.scrollWidth + "px");
        assert.equal(metrics.cardCount, 120, width + "px viewport should retain catalog pagination");
        assert.equal(metrics.featuredVisible, true, width + "px viewport should retain the featured project");
      }
      await page.setViewportSize({ width: 1440, height: 1000 });
    });

    await check("all seven sort modes remain selectable in the rendered site", async () => {
      for (const mode of ["week", "added", "today", "month", "social", "stars", "updated"]) {
        await page.locator("#sort").selectOption(mode);
        assert.equal(await page.locator("#sort").inputValue(), mode);
        assert.ok(await page.locator("#grid .card").count() > 0);
      }
      await page.locator("#sort").selectOption("week");
    });

    await check("Trending Today opens a filtered view and toggles back to all apps", async () => {
      await page.locator("#q").fill("this stale query should disappear");
      await page.locator("#platform").selectOption("Website");
      await page.locator("#ready").check();
      await page.locator("#view-trending").click();
      assert.equal(await page.locator("#q").inputValue(), "");
      assert.equal(await page.locator("#platform").inputValue(), "");
      assert.equal(await page.locator("#ready").isChecked(), false);
      assert.equal(await page.locator("#listing-title").innerText(), "Trending today");
      assert.equal(await page.locator("#grid .card").count(), 3);
      assert.match(await page.locator("#grid").innerText(), /Alpha Desktop[\s\S]*Beta Notes[\s\S]*Gamma Viewer/);
      await page.locator("#view-trending").click();
      assert.equal(await page.locator("#listing-title").innerText(), "Discover projects");
      assert.equal(await page.locator("#grid .card").count(), 120);
      await page.locator("#more").click();
      assert.equal(await page.locator("#grid .card").count(), apps.length);
      assert.equal(await page.locator("#more").isVisible(), false);
    });

    await check("search, install-only and Alternatives category work in browser", async () => {
      await page.locator("#q").fill("Source Only Tool");
      assert.equal(await page.locator("#grid .card").count(), 1);
      await page.locator("#ready").check();
      assert.equal(await page.locator("#grid .card").count(), 0);
      await page.locator("#ready").uncheck();
      await page.locator("#q").fill("");
      const alternatives = page.locator("#categories .cat").filter({ hasText: "Alternatives" });
      await alternatives.click();
      assert.equal(await page.locator("#grid .card").count(), 1);
      assert.match(await page.locator("#grid").innerText(), /Beta Notes/);
      await page.locator("#categories .cat").first().click();
    });

    await check("Surprise Me opens an installable project from the visible search results", async () => {
      await page.locator("#q").fill("Alpha Desktop");
      await page.locator("#surprise").click();
      await page.locator("#detail").waitFor({ state: "visible" });
      assert.equal(await page.locator("#detail h2").innerText(), "Alpha Desktop");
      await page.locator("#detail .x").click();
      await page.locator("#q").fill("");
    });

    await check("Saved Only works with the actual detail save control", async () => {
      await page.locator("#grid .card").filter({ hasText: "Alpha Desktop" }).click();
      await page.locator("#detail .heart").click();
      await page.locator("#detail .x").click();
      await page.locator("#saved").check();
      assert.equal(await page.locator("#grid .card").count(), 1);
      assert.match(await page.locator("#grid").innerText(), /Alpha Desktop/);
      await page.locator("#saved").uncheck();
    });

    await check("Windows download detail chooses matching x64 and lists other builds", async () => {
      await page.locator("#grid .card").filter({ hasText: "Alpha Desktop" }).click();
      const primary = page.locator("#detail .btn.big");
      assert.equal(await primary.count(), 1);
      assert.equal(await primary.getAttribute("title"), "alpha-win-x64.exe");
      const detailIcon = page.locator("#detail .detail-heading img");
      assert.equal(await detailIcon.count(), 1);
      assert.ok(await detailIcon.evaluate((image) => image.complete && image.naturalWidth > 0));
      assert.equal(await detailIcon.getAttribute("alt"), "");
      const titleLayout = await page.locator("#detail .detail-heading").evaluate((row) => {
        const image = row.querySelector("img").getBoundingClientRect();
        const title = row.querySelector("h2").getBoundingClientRect();
        return { imageRight: image.right, titleLeft: title.left, imageCenter: image.top + image.height / 2, titleCenter: title.top + title.height / 2 };
      });
      assert.ok(titleLayout.imageRight <= titleLayout.titleLeft, "detail icon should sit immediately left of the app name");
      assert.ok(Math.abs(titleLayout.imageCenter - titleLayout.titleCenter) < 3, "detail icon and app name should be vertically aligned");
      assert.ok(await page.locator("#detail .detail-heading img").evaluate((image) => image.complete && image.naturalWidth > 0));
      await page.locator("#detail summary").click();
      const versions = await page.locator("#detail details").innerText();
      assert.ok(await page.locator('#detail details .btn[title="alpha-win-arm64.exe"]').count());
      assert.ok(await page.locator('#detail details .btn[title="alpha-linux-x86_64.AppImage"]').count());
      assert.equal(await page.locator('#detail details .btn[title="alpha-win-x64.exe"]').count(), 0,
        "the selected primary build must not be duplicated under Other versions");
      await page.screenshot({ path: path.join(OUT, "desktop-download-details.png"), fullPage: false });
      await page.locator("#detail .x").click();
    });

    await check("shared app deep link opens the intended project in a fresh tab", async () => {
      const sharedPage = await desktop.newPage();
      await sharedPage.goto(base + "/#app=qa/alpha", { waitUntil: "networkidle" });
      await sharedPage.locator("#detail h2").waitFor({ state: "visible" });
      assert.equal(await sharedPage.locator("#detail").isVisible(), true);
      assert.equal(await sharedPage.locator("#detail h2").innerText(), "Alpha Desktop");
      await sharedPage.close();
    });

    await check("About page preserves a readable desktop content width", async () => {
      await page.goto(base + "/about.html", { waitUntil: "networkidle" });
      const width = await page.locator("body.about").evaluate((element) => element.getBoundingClientRect().width);
      assert.ok(width <= 800, "About body too wide: " + width);
    });

    await check("desktop has no uncaught JavaScript errors", async () => {
      assert.deepEqual(pageErrors, []);
    });
    await desktop.close();

    const macUA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/17.0 Safari/605.1.15";
    const mac = await browser.newContext({ viewport: { width: 1365, height: 900 }, userAgent: macUA });
    const macPage = await mac.newPage();
    await macPage.goto(base + "/#app=qa/gamma", { waitUntil: "networkidle" });
    await check("ambiguous Mac architecture shows manual choices and no guessed primary build", async () => {
      assert.equal(await macPage.locator("#detail").isVisible(), true);
      assert.equal(await macPage.locator("#detail .btn.big").count(), 0);
      assert.equal(await macPage.locator("#detail .os").count(), 1);
      assert.equal(await macPage.locator("#detail .detail-heading img").count(), 1);
      assert.ok(await macPage.locator("#detail .detail-heading img").evaluate((image) => image.complete && image.naturalWidth > 0));
      assert.match(await macPage.locator("#detail .actions").innerText(), /could not identify the CPU architecture/i);
      assert.ok(await macPage.locator('#detail .os .btn[title="gamma-macos-x64.dmg"]').count());
      assert.ok(await macPage.locator('#detail .os .btn[title="gamma-macos-arm64.dmg"]').count());
      await macPage.screenshot({ path: path.join(OUT, "mac-manual-downloads.png"), fullPage: false });
    });
    await mac.close();

    const androidUA = "Mozilla/5.0 (Linux; Android 10; armv7l) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36";
    const android = await browser.newContext({ viewport: { width: 412, height: 915 }, userAgent: androidUA });
    const androidPage = await android.newPage();
    await androidPage.goto(base + "/#app=qa/android", { waitUntil: "networkidle" });
    await check("32-bit Android user-agent selects ARMv7 APK, not ARM64", async () => {
      assert.equal(await androidPage.locator("#detail").isVisible(), true);
      assert.equal(await androidPage.locator("#detail .btn.big").getAttribute("title"), "android-armeabi-v7a.apk");
      assert.match(await androidPage.locator("#detail .actions").innerText(), /32-bit ARM devices/);
      await androidPage.locator("#detail summary").click();
      assert.ok(await androidPage.locator('#detail details .btn[title="android-arm64-v8a.apk"]').count());
    });
    await android.close();

    const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, deviceScaleFactor: 1, userAgent: winUA });
    const mobilePage = await mobile.newPage();
    const mobileErrors = [];
    mobilePage.on("pageerror", (error) => mobileErrors.push(error.message));
    await mobilePage.goto(base + "/", { waitUntil: "networkidle" });
    await mobilePage.locator("#grid .card").first().waitFor();
    await mobilePage.screenshot({ path: path.join(OUT, "mobile-home.png"), fullPage: false });

    await check("mobile has no horizontal overflow and shows all primary homepage sections", async () => {
      noOverflow(await mobilePage.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth })));
      assert.equal(await mobilePage.locator("#trending").isVisible(), true);
      assert.equal(await mobilePage.locator("#featured .hero").isVisible(), true);
      assert.equal(await mobilePage.locator("#surprise").isVisible(), true);
    });

    await check("mobile filter drawer opens and closes without overflow", async () => {
      await mobilePage.locator("#filters").click();
      assert.equal(await mobilePage.locator("#sidebar").evaluate((el) => el.classList.contains("open")), true);
      assert.equal(await mobilePage.locator("#ready").isChecked(), false);
      await mobilePage.locator("#filters").click();
      assert.equal(await mobilePage.locator("#sidebar").evaluate((el) => el.classList.contains("open")), false);
      noOverflow(await mobilePage.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth })));
    });

    await check("mobile project details fit the viewport", async () => {
      await mobilePage.locator("#grid .card").filter({ hasText: "Alpha Desktop" }).click();
      assert.equal(await mobilePage.locator("#detail").isVisible(), true);
      noOverflow(await mobilePage.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth })));
      await mobilePage.screenshot({ path: path.join(OUT, "mobile-download-details.png"), fullPage: false });
      await mobilePage.locator("#detail .x").click();
    });

    await check("mobile has no uncaught JavaScript errors", async () => {
      assert.deepEqual(mobileErrors, []);
    });
    await mobile.close();
  } finally {
    await browser.close();
    await new Promise((resolve) => server.close(resolve));
  }

  process.stdout.write("\nBrowser QA: " + passes + " passed, " + failures.length + " failed.\n");
  if (failures.length) {
    for (const failure of failures) process.stderr.write("- " + failure.name + ": " + failure.error + "\n");
    process.exitCode = 1;
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });
