import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { cleanQuote, examples, processBatch, project } from "../docs/quote.mjs";

test("the public fixture and the n8n functions are generated from the same source", () => {
  const load = path => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));
  assert.deepEqual(load("../docs/requests.json"), examples());
  const wf = load("../workflows/catalogue-intake-demo.json");
  assert.equal(wf.active, false);
  assert.ok(wf.nodes.every(node => ["code", "manualTrigger", "merge"].includes(node.type.split(".").at(-1))));
  const script = wf.nodes.find(node => node.name === "Validate and deduplicate").parameters.jsCode;
  for (const fn of [cleanQuote, project, processBatch]) {
    assert.ok(script.replaceAll("\r\n", "\n").includes(fn.toString().replaceAll("\r\n", "\n")));
  }
});

test("replays and conflicts are separated and only valid first encounters have payloads", () => {
  const known = new Map();
  const results = processBatch(examples(), known);
  assert.deepEqual(results.map(r => r.status), ["accepted", "duplicate", "conflict", "invalid", "accepted"]);
  assert.equal(results[0].amount, 43700);
  assert.equal(results[4].amount, 29700);
  assert.equal(results[0].sheet[3], results[0].deal.fields.OPPORTUNITY);
  assert.equal(results[0].airtable.fields.Budget, 43700);
  assert.ok(results.slice(1,4).every(r => !r.sheet && !r.deal));
  assert.equal(known.size, 2);
  assert.equal(processBatch(examples(), known).filter(r => r.status === "accepted").length, 0);
});

test("unknown prices, formulas, repeated SKUs and malformed line data are rejected", () => {
  const [a] = examples();
  const line = a.lines[0];
  const invalid = [
    null, {}, { ...a, lines: [line, line] }, { ...a, contact: "=test@example.test" },
    { ...a, lines: [{ ...line, quantity: true }] },
    { ...a, lines: [{ ...line, unit_price_rub: 0 }] },
    { ...a, lines: [{ ...line, sku: "=1+1" }] },
  ];
  assert.ok(processBatch(invalid).every(item => item.status === "invalid"));
});
