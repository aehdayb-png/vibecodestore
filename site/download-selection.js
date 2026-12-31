(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.VibeDownloadSelection = api;
})(typeof globalThis === "object" ? globalThis : this, function () {
  "use strict";

  function architectureOf(filename) {
    const name = String(filename || "").toLowerCase();
    if (/universal2?|noarch|all[-_.]?arch/.test(name)) return "universal";
    if (/arm64|aarch64/.test(name)) return "arm64";
    if (/armv[67]|armhf|armeabi-v7a/.test(name)) return "arm32";
    if (/x86[_-]64|amd64|x64|win64/.test(name)) return "x64";
    if (/i[3-6]86|win32|(?:^|[-_.])x86(?:[-_.]|$)/.test(name)) return "x86";
    return "unknown";
  }

  function detectedArchitecture(userAgent) {
    const ua = String(userAgent || "").toLowerCase();
    if (/arm64|aarch64|arm64-v8a/.test(ua)) return "arm64";
    if (/armv[67]|armhf|armeabi-v7a/.test(ua)) return "arm32";
    if (/x86[_-]64|amd64|x64|win64/.test(ua)) return "x64";
    if (/i[3-6]86|win32/.test(ua)) return "x86";
    return null;
  }

  function preferredFile(files) {
    const types = [".exe", ".msi", ".dmg", ".appimage", ".deb", ".apk", ".rpm"];
    return files.slice().sort((a, b) => {
      const rank = (file) => {
        const name = String(file.name || "").toLowerCase();
        const type = types.findIndex((extension) => name.endsWith(extension));
        return (type < 0 ? 20 : type) + (/debug|portable|symbols/.test(name) ? 50 : 0);
      };
      return rank(a) - rank(b);
    })[0];
  }

  function bestFile(downloads, platform, userAgent) {
    if (!Array.isArray(downloads)) return undefined;
    let files = downloads.filter((file) =>
      file && file.platform === platform && !/debug|symbols/i.test(String(file.name || ""))
    );
    if (!files.length) return undefined;

    const universal = files.filter((file) => architectureOf(file.name) === "universal");
    if (universal.length) return preferredFile(universal);

    const architectureSpecific = files.filter((file) => architectureOf(file.name) !== "unknown");
    if (architectureSpecific.length) {
      // Do not infer CPU architecture from OS alone. Several browsers (notably
      // macOS Safari/Chrome) do not expose the actual processor in the UA.
      const detected = detectedArchitecture(userAgent);
      if (!detected) return undefined;
      files = architectureSpecific.filter((file) => architectureOf(file.name) === detected);
      if (!files.length) return undefined;
    }

    return preferredFile(files);
  }

  return Object.freeze({ architectureOf, detectedArchitecture, bestFile });
});
