(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.VibeCatalogView = api;
})(typeof globalThis === "object" ? globalThis : this, function () {
  "use strict";

  function trendingApps(apps) {
    if (!Array.isArray(apps)) return [];
    return apps
      .filter((app) => app && Number.isFinite(app.today) && app.today > 0)
      .slice()
      .sort((a, b) => b.today - a.today || (Number(b.stars) || 0) - (Number(a.stars) || 0));
  }

  function createTrendingMode() {
    let active = false;
    return Object.freeze({
      get active() { return active; },
      get linkText() { return active ? "View all apps →" : "View all trending →"; },
      toggle() {
        active = !active;
        return active;
      },
      apply(apps) {
        return active ? trendingApps(apps) : apps;
      }
    });
  }

  return Object.freeze({ trendingApps, createTrendingMode });
});
