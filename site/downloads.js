/* Small, dependency-free download helpers shared by the UI and Node tests. */
(function (root) {
  "use strict";

  function architectureOf(name) {
    const n = String(name || "").toLowerCase();
    if (/universal|all[-_.]?arch|fat[-_.]?binary/.test(n)) return "Universal";
    if (/(^|[-_.])(arm64|aarch64|armv8)(?=[-_.]|$)|arm64-v8a/.test(n)) return "ARM64";
    if (/(^|[-_.])(x64|x86_64|amd64|win64)(?=[-_.]|$)/.test(n)) return "x64";
    if (/(^|[-_.])(x86|i386|i686|win32)(?=[-_.]|$)/.test(n)) return "x86";
    return "Architecture not specified";
  }

  function bestFile(downloads, platform) {
    const files = (downloads || []).filter((d) => d.platform === platform && !/debug|symbols/i.test(d.name));
    if (!files.length) return null;
    const architectures = new Set(files.map((d) => architectureOf(d.name)));
    // Browsers do not expose reliable CPU architecture on every OS. Never guess.
    if (architectures.size !== 1) return null;
    const architecture = [...architectures][0];
    if (architecture !== "Universal" && architecture !== "Architecture not specified") return null;
    const types = [".exe", ".msi", ".dmg", ".appimage", ".deb", ".rpm", ".apk", ".zip", ".tar.gz", ".7z"];
    return files.slice().sort((x, y) => {
      const rank = (d) => {
        const name = d.name.toLowerCase();
        const index = types.findIndex((ext) => name.endsWith(ext));
        return (index < 0 ? 30 : index) + (/portable/i.test(name) ? 10 : 0);
      };
      return rank(x) - rank(y);
    })[0];
  }

  root.VibeDownloads = Object.freeze({ architectureOf, bestFile });
})(globalThis);
