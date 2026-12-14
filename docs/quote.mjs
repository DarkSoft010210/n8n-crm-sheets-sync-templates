/** Deterministic, network-free quote intake shared with the n8n Code node. */
export function cleanQuote(raw) {
  function check(condition, message) {
    if (!condition) throw new Error(message);
  }
  check(raw && typeof raw === "object" && !Array.isArray(raw), "object");
  const { request_id, contact, lines } = raw;
  check(typeof request_id === "string" && /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(request_id), "id");
  check(typeof contact === "string" && contact.trim().length <= 180 &&
    /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/i.test(contact.trim()) &&
    !/^[=+@-]/.test(contact.trim()), "contact");
  check(Array.isArray(lines) && lines.length > 0 && lines.length <= 40, "lines");
  const skus = new Set();
  const normalized = lines.map(row => {
    check(row && typeof row === "object" && !Array.isArray(row), "row");
    const { sku, quantity, unit_price_rub } = row;
    check(typeof sku === "string" && /^[A-Z][A-Z0-9-]{1,23}$/.test(sku), "sku");
    check(!skus.has(sku), "duplicate_sku");
    skus.add(sku);
    check(Number.isInteger(quantity) && quantity > 0 && quantity <= 99, "quantity");
    check(Number.isInteger(unit_price_rub) && unit_price_rub > 0 && unit_price_rub <= 10000000, "price");
    return { sku, quantity, unit_price_rub };
  });
  normalized.sort((a,b) => a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0);
  return { request_id: request_id.toLowerCase(), contact: contact.trim().toLowerCase(), lines: normalized };
}

export function project(quote) {
  const { request_id, contact, lines } = quote;
  const amount = lines.reduce((sum, line) => sum + line.quantity * line.unit_price_rub, 0);
  const title = "Подборка света " + request_id.slice(0, 8);
  const details = lines.map(p => p.sku + " × " + p.quantity).join(", ");
  return {
    amount,
    deal: { fields: {
      TITLE: title, OPPORTUNITY: amount, CURRENCY_ID: "RUB",
      COMMENTS: [request_id, contact, details].join("\n"), SOURCE_ID: "WEB",
    } },
    sheet: [request_id, contact, details, amount, "RUB", "catalog"],
    airtable: { fields: { Title: title, Contact: contact, Budget: amount, Stage: "New" } },
  };
}

export function processBatch(input, known = new Map()) {
  return input.map((raw, index) => {
    let quote;
    try {
      quote = cleanQuote(raw);
    } catch (error) {
      return { index, status: "invalid", reason: error.message };
    }
    const key = quote.request_id;
    const fingerprint = JSON.stringify(quote);
    if (known.has(key)) {
      return { index, id: key, status: known.get(key) === fingerprint ? "duplicate" : "conflict" };
    }
    known.set(key, fingerprint);
    return { index, id: key, status: "accepted", ...project(quote) };
  });
}

export function examples() {
  const a = {
    request_id: "14dd2b61-7e10-4a2d-bd83-94c1c06f6411",
    contact: "designer@example.test",
    lines: [
      { sku: "T01", quantity: 2, unit_price_rub: 12400 },
      { sku: "P02", quantity: 1, unit_price_rub: 18900 },
    ],
  };
  return [
    a, { ...a, contact: " DESIGNER@example.test ", lines: [...a.lines].reverse() },
    { ...a, lines: [{ sku: "T01", quantity: 3, unit_price_rub: 12400 }] },
    { ...a, contact: "" },
    {
      request_id: "a9284374-67f7-4316-82cb-8d360d90d820",
      contact: "loft@example.test",
      lines: [{ sku: "P05", quantity: 3, unit_price_rub: 9900 }],
    },
  ];
}
