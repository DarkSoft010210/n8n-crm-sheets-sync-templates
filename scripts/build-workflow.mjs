/** Build a manual-only n8n demo. No webhook, URL, credentials or message nodes. */
import { writeFileSync } from "node:fs";
import { cleanQuote, examples, processBatch, project } from "../docs/quote.mjs";

const nodes = [];
const connections = {};

function add(name, type, typeVersion, parameters, x, y) {
  const id = "e16f7cc1-4f75-4379-8db7-" + String(nodes.length + 1).padStart(12, "0");
  nodes.push({ id, name, type: "n8n-nodes-base." + type, typeVersion, parameters, position: [x, y] });
  return name;
}

function code(name, jsCode, x, y) {
  return add(name, "code", 2, { mode: "runOnceForAllItems", language: "javaScript", jsCode }, x, y);
}

function connect(from, to, index = 0) {
  connections[from] ??= { main: [[]] };
  connections[from].main[0].push({ node: to, type: "main", index });
}

const manual = add("Start offline demo", "manualTrigger", 1, {}, 0, 0);
const stringify = fn => fn.toString().replaceAll("\r\n", "\n");
const samples = code("Five sample requests", stringify(examples)
  + "\nreturn examples().map(json => ({ json }));", 230, 0);
const normalize = code("Validate and deduplicate", [cleanQuote, project, processBatch]
  .map(stringify).join("\n\n")
  + "\nreturn processBatch($input.all().map(item => item.json)).map(json => ({ json }));", 470, 0);
const deals = code("Bitrix24 deal drafts", [
  "return $input.all().filter(item => item.json.status === 'accepted')",
  "  .map(({ json }) => ({ json: { kind: 'deal', id: json.id, body: json.deal } }));",
].join("\n"), 740, -200);
const sheets = code("Google Sheets rows", [
  "return $input.all().filter(item => item.json.status === 'accepted')",
  "  .map(({ json }) => ({ json: { kind: 'sheet', id: json.id, values: json.sheet } }));",
].join("\n"), 740, 0);
const held = code("Duplicates and review", [
  "return $input.all().filter(item => item.json.status !== 'accepted')",
  "  .map(({ json }) => ({ json: { kind: 'held', ...json } }));",
].join("\n"), 740, 200);
const merge = add("Collect preview", "merge", 3.2, { mode: "append", numberInputs: 3 }, 1020, 0);
const report = code("Check expected result", [
  "const items = $input.all().map(item => item.json);",
  "const deals = items.filter(item => item.kind === 'deal');",
  "const rows = items.filter(item => item.kind === 'sheet');",
  "const held = items.filter(item => item.kind === 'held');",
  "const amount = rows.reduce((sum,row) => sum + row.values[3], 0);",
  "if (deals.length !== 2 || rows.length !== 2 || held.length !== 3 || amount !== 73400)",
  "  throw new Error('Sample output changed. Review the input and mappings.');",
  "return [{ json: { amount_rub: amount, deals, rows, held } }];",
].join("\n"), 1250, 0);
connect(manual, samples);
connect(samples, normalize);
for (const [index, name] of [deals, sheets, held].entries()) {
  connect(normalize, name);
  connect(name, merge, index);
}
connect(merge, report);

const workflow = {
  id: "catalogDemo4rH82", name: "Lighting catalogue | Offline CRM and spreadsheet preview",
  active: false, settings: { executionOrder: "v1" }, nodes, connections,
};
const save = (path, data) => writeFileSync(new URL(path, import.meta.url), JSON.stringify(data, null, 2) + "\n");
save("../workflows/catalogue-intake-demo.json", workflow);
save("../docs/requests.json", examples());
