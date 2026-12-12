// Runs the shared cases (tests/fixtures/cases.json) against the web page's own code.
// The page's logic lives in <script id="core"> inside index.html and has no DOM access,
// so it is loaded here exactly as shipped.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
const m = html.match(/<script id="core">([\s\S]*?)<\/script>/);
assert.ok(m, "index.html must contain <script id=\"core\">");
const ctx = vm.createContext({});
vm.runInContext(m[1], ctx);
// Objects made inside the vm sandbox have a different prototype; compare plain copies.
const plain = x => JSON.parse(JSON.stringify(x));
const cases = JSON.parse(fs.readFileSync(path.join(root, "tests", "fixtures", "cases.json"), "utf8"));

for (const c of cases.extraction) {
  test(`extraction: ${c.name}`, () => {
    assert.deepEqual(plain(ctx.extractRules(c.text)), c.expected);
  });
}

for (const c of cases.scoring) {
  test(`scoring: ${c.name}`, () => {
    const rows = c.texts.map(t => plain(ctx.extractRules(t)));
    const before = JSON.stringify(rows);
    const r = plain(ctx.rankAll(rows, c.months, c.weights));
    const pick = x => ({ vendor: x.vendor, total_cost: x.total_cost, score: x.score });
    assert.deepEqual(r.ranked.map(pick), c.expected.ranked);
    assert.deepEqual(r.incomplete.map(x => x.vendor), c.expected.incomplete);
    assert.equal(r.cheapest ? r.cheapest.vendor : null, c.expected.cheapest);
    assert.deepEqual(r.flags, c.expected.flags);
    assert.equal(JSON.stringify(rows), before, "rankAll must not change its input");
  });
}

for (const c of cases.csv) {
  test(`csv: ${c.name}`, () => {
    const r = plain(ctx.rowsFromCsv(c.text));
    assert.deepEqual(r.rows, c.rows);
    assert.deepEqual(r.errors, c.errors);
  });
}

test("the sample quotes on the page match the files in samples/", () => {
  const onPage = vm.runInContext("SAMPLES", ctx).map(s => s.trim());
  const dir = path.join(root, "samples");
  const files = fs.readdirSync(dir).filter(f => f.endsWith(".txt")).map(f => fs.readFileSync(path.join(dir, f), "utf8").trim());
  assert.deepEqual([...onPage].sort(), [...files].sort());
});

test("a CSV row survives the round trip through the quote text the page builds", () => {
  const row = { vendor: "Rt Co", setup_fee: 0, monthly_fee: 99.5, timeline_weeks: 3, contract_months: 6, support: "24/7 chat" };
  const back = plain(ctx.extractRules(ctx.csvRowToQuote(row)));
  assert.deepEqual(back, row);
});
