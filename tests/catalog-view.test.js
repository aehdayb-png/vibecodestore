const test = require("node:test");
const assert = require("node:assert/strict");
const { trendingApps, createTrendingMode } = require("../site/catalog-view.js");

test("trendingApps keeps only positive numeric daily gains", () => {
  const input = [
    { id: "a", today: 4, stars: 100 },
    { id: "b", today: null, stars: 900 },
    { id: "c", today: 0, stars: 800 },
    { id: "d", today: -3, stars: 700 },
    { id: "e", today: "25", stars: 600 },
    { id: "f", today: 12, stars: 50 }
  ];
  assert.deepEqual(trendingApps(input).map((app) => app.id), ["f", "a"]);
});

test("trendingApps breaks daily-gain ties by total stars and does not mutate input", () => {
  const input = [
    { id: "lower-stars", today: 7, stars: 12 },
    { id: "higher-stars", today: 7, stars: 90 },
    { id: "leader", today: 18, stars: 20 }
  ];
  const original = input.slice();
  assert.deepEqual(trendingApps(input).map((app) => app.id), ["leader", "higher-stars", "lower-stars"]);
  assert.deepEqual(input, original);
});

test("trendingApps safely handles missing or invalid catalog values", () => {
  assert.deepEqual(trendingApps(null), []);
  assert.deepEqual(trendingApps([{ today: NaN }, null, {}, { today: Infinity }]), []);
});

test("trending mode toggles between the full catalog and only daily trending apps", () => {
  const allApps = [
    { id: "hot", today: 10, stars: 100 },
    { id: "cold", today: null, stars: 500 },
    { id: "warm", today: 2, stars: 50 }
  ];
  const mode = createTrendingMode();

  assert.equal(mode.active, false);
  assert.equal(mode.linkText, "View all trending →");
  assert.strictEqual(mode.apply(allApps), allApps);

  assert.equal(mode.toggle(), true);
  assert.equal(mode.active, true);
  assert.equal(mode.linkText, "View all apps →");
  assert.deepEqual(mode.apply(allApps).map((app) => app.id), ["hot", "warm"]);

  assert.equal(mode.toggle(), false);
  assert.equal(mode.active, false);
  assert.equal(mode.linkText, "View all trending →");
  assert.strictEqual(mode.apply(allApps), allApps);
});
