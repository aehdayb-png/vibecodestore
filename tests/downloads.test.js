const test = require("node:test");
const assert = require("node:assert/strict");
require("../site/downloads.js");

const { architectureOf, bestFile } = globalThis.VibeDownloads;

test("recognizes common release architectures", () => {
  assert.equal(architectureOf("App-arm64.dmg"), "ARM64");
  assert.equal(architectureOf("App-aarch64.AppImage"), "ARM64");
  assert.equal(architectureOf("App-x86_64.AppImage"), "x64");
  assert.equal(architectureOf("App-amd64.exe"), "x64");
  assert.equal(architectureOf("App-win32.exe"), "x86");
  assert.equal(architectureOf("App-universal.dmg"), "Universal");
  assert.equal(architectureOf("App.exe"), "Architecture not specified");
});

test("does not guess between CPU architectures", () => {
  const files = [
    { platform: "Windows", name: "App-x64.exe" },
    { platform: "Windows", name: "App-arm64.exe" },
  ];
  assert.equal(bestFile(files, "Windows"), null);
});

test("does not auto-select a single architecture-specific build", () => {
  assert.equal(bestFile([{ platform: "macOS", name: "App-arm64.dmg" }], "macOS"), null);
  assert.equal(bestFile([{ platform: "Windows", name: "App-x64.exe" }], "Windows"), null);
});

test("prefers a universal build only when it is the only architecture family", () => {
  assert.equal(bestFile([{ platform: "macOS", name: "App-universal.dmg" }], "macOS").name, "App-universal.dmg");
});

test("chooses the conventional installer when filenames do not specify architecture", () => {
  const files = [
    { platform: "Windows", name: "App-portable.zip" },
    { platform: "Windows", name: "App.msi" },
    { platform: "Windows", name: "App.exe" },
  ];
  assert.equal(bestFile(files, "Windows").name, "App.exe");
});

test("ignores debug-only builds and unrelated platforms", () => {
  const files = [
    { platform: "Windows", name: "App-debug.exe" },
    { platform: "Linux", name: "App.AppImage" },
  ];
  assert.equal(bestFile(files, "Windows"), null);
});
