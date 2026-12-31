const test = require("node:test");
const assert = require("node:assert/strict");
const {
  architectureOf,
  detectedArchitecture,
  bestFile
} = require("../site/download-selection.js");

test("architectureOf recognizes universal, ARM, x64, x86 and unknown asset names", () => {
  assert.equal(architectureOf("app-universal2.dmg"), "universal");
  assert.equal(architectureOf("app-aarch64.AppImage"), "arm64");
  assert.equal(architectureOf("app-armv7.apk"), "arm32");
  assert.equal(architectureOf("app-armv8.apk"), "unknown");
  assert.equal(architectureOf("app-win64.exe"), "x64");
  assert.equal(architectureOf("app-i686.deb"), "x86");
  assert.equal(architectureOf("app-setup.exe"), "unknown");
});

test("detectedArchitecture only returns architectures explicitly present in the user agent", () => {
  assert.equal(detectedArchitecture("Windows NT 10.0; Win64; x64"), "x64");
  assert.equal(detectedArchitecture("Windows NT 10.0; ARM64"), "arm64");
  assert.equal(detectedArchitecture("Android 10; armv7l"), "arm32");
  assert.equal(detectedArchitecture("Android 14; arm64-v8a"), "arm64");
  assert.equal(detectedArchitecture("Windows NT 10.0; Win32"), "x86");
  assert.equal(detectedArchitecture("Macintosh; Intel Mac OS X 10_15_7"), null);
  assert.equal(detectedArchitecture("Mozilla/5.0 (X11; Linux x86_64)"), "x64");
});

test("bestFile selects only a build matching an explicitly detected architecture", () => {
  const builds = [
    { platform: "Windows", name: "app-arm64.exe" },
    { platform: "Windows", name: "app-x64.exe" }
  ];
  assert.equal(bestFile(builds, "Windows", "Windows NT 10.0; Win64; x64").name, "app-x64.exe");
  assert.equal(bestFile(builds, "Windows", "Windows NT 10.0; ARM64").name, "app-arm64.exe");
  assert.equal(bestFile(builds, "Windows", "Windows NT 10.0"), undefined);
});

test("bestFile never guesses between Intel and Apple silicon from a Mac OS label", () => {
  const builds = [
    { platform: "macOS", name: "app-x64.dmg" },
    { platform: "macOS", name: "app-arm64.dmg" }
  ];
  assert.equal(bestFile(builds, "macOS", "Macintosh; Intel Mac OS X 10_15_7"), undefined);
});

test("bestFile prefers a universal package when available", () => {
  const builds = [
    { platform: "macOS", name: "app-x64.dmg" },
    { platform: "macOS", name: "app-arm64.dmg" },
    { platform: "macOS", name: "app-universal.dmg" }
  ];
  assert.equal(bestFile(builds, "macOS", "Macintosh; Intel Mac OS X 10_15_7").name, "app-universal.dmg");
});

test("bestFile filters debug/symbols and prefers normal installer formats for neutral names", () => {
  const builds = [
    { platform: "Windows", name: "app-symbols.exe" },
    { platform: "Windows", name: "app.zip" },
    { platform: "Windows", name: "app-setup.exe" }
  ];
  assert.equal(bestFile(builds, "Windows", "Windows NT 10.0").name, "app-setup.exe");
});

test("bestFile distinguishes 32-bit ARM from ARM64 packages", () => {
  const builds = [
    { platform: "Android", name: "app-arm64-v8a.apk" },
    { platform: "Android", name: "app-armeabi-v7a.apk" }
  ];
  assert.equal(bestFile(builds, "Android", "Android 10; armv7l").name, "app-armeabi-v7a.apk");
  assert.equal(bestFile(builds, "Android", "Android 14; arm64-v8a").name, "app-arm64-v8a.apk");
});

test("bestFile does not select an asset for another operating system", () => {
  const builds = [{ platform: "macOS", name: "app-universal.dmg" }];
  assert.equal(bestFile(builds, "Windows", "Windows NT 10.0; Win64; x64"), undefined);
});
