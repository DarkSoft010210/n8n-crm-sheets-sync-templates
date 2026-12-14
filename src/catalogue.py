"""Import lighting selections locally and prepare CRM/Sheet drafts. No network I/O."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .local_intake import PayloadConflict, record_payload
from .sync_adapters import to_airtable_record, to_bitrix24_deal

SAMPLE = Path(__file__).resolve().parents[1] / "docs" / "requests.json"
SOURCE = "catalogue-v1"
HEADER = ("request_id", "contact", "items", "amount", "currency", "source")


def normalize(request: dict) -> dict:
    if not isinstance(request, dict):
        raise ValueError("object")
    key = request.get("request_id")
    if not isinstance(key, str) or not re.fullmatch(r"[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}", key, re.I | re.ASCII):
        raise ValueError("id")
    contact = request.get("contact")
    if not isinstance(contact, str):
        raise ValueError("contact")
    contact = contact.strip()
    if (
        len(contact) > 180
        or contact.startswith(("=", "+", "-", "@"))
        or not re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", contact, re.I | re.ASCII)
    ):
        raise ValueError("contact")
    lines = request.get("lines")
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        raise ValueError("lines")
    result = {}
    for item in lines:
        if not isinstance(item, dict):
            raise ValueError("row")
        sku = item.get("sku")
        if not isinstance(sku, str) or not re.fullmatch("[A-Z][A-Z0-9-]{1,23}", sku):
            raise ValueError("sku")
        if sku in result:
            raise ValueError("duplicate_sku")
        qty, price = item.get("quantity"), item.get("unit_price_rub")
        if type(qty) is not int or not 1 <= qty <= 99:
            raise ValueError("quantity")
        if type(price) is not int or not 1 <= price <= 10_000_000:
            raise ValueError("price")
        result[sku] = {"sku": sku, "quantity": qty, "unit_price_rub": price}
    return {"request_id": key.lower(), "contact": contact.lower(), "lines": [result[sku] for sku in sorted(result)]}


def project(data: dict) -> dict:
    key, contact, lines = data["request_id"], data["contact"], data["lines"]
    details = ", ".join(f"{line['sku']} × {line['quantity']}" for line in lines)
    amount = sum(line["quantity"] * line["unit_price_rub"] for line in lines)
    lead = {
        "title": "Подборка света " + key[:8],
        "budget": amount,
        "notes": "\n".join((key, contact, details)),
        "contact": contact,
    }
    return {
        "amount": amount,
        "sheet": [key, contact, details, amount, "RUB", "catalog"],
        "deal": to_bitrix24_deal(lead),
        "airtable": to_airtable_record(lead),
    }


def intake(database: Path, requests: list) -> list:
    """Compare normalized item details, not only the quoted total."""
    if not 1 <= len(requests) <= 500:
        raise ValueError("Use 1 to 500 requests in a batch.")
    events = []
    for index, raw in enumerate(requests):
        try:
            quote = normalize(raw)
        except ValueError as exc:
            events.append({"index": index, "status": "invalid", "reason": str(exc)})
            continue
        key = quote["request_id"]
        preview = project(quote)
        # Keep the canonical line prices even when two different carts total the same.
        payload = json.dumps({"quote": quote, "preview": preview}, sort_keys=True, ensure_ascii=False)
        try:
            accepted = record_payload(database, SOURCE, key, payload)
            status = "accepted" if accepted else "duplicate"
        except PayloadConflict:
            status = "conflict"
        events.append({"index": index, "id": key, "status": status, **(preview if status == "accepted" else {})})
    return events


def export(database: Path, path: Path) -> int:
    if path.suffix.lower() != ".csv":
        raise ValueError("Use a new .csv file.")
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        records = db.execute("SELECT payload FROM demo_leads WHERE source=? ORDER BY rowid", (SOURCE,))
        count = 0
        with path.open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter=";")
            writer.writerow(HEADER)
            for (raw,) in records:
                writer.writerow(json.loads(raw)["preview"]["sheet"])
                count += 1
        return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, default=SAMPLE, nargs="?")
    parser.add_argument("--db", type=Path, help="Reuse a local database between runs.")
    parser.add_argument("--csv", type=Path, help="Write all accepted catalogue rows. Never replaces existing files.")
    args = parser.parse_args()
    try:
        if args.input.stat().st_size > 1_000_000:
            raise ValueError("Choose a JSON file up to 1 MB.")
        raw = json.loads(args.input.read_text(encoding="utf-8-sig"))
        with TemporaryDirectory() as root:
            db = args.db or Path(root) / "preview.db"
            result = intake(db, raw if isinstance(raw, list) else [raw])
            print(json.dumps(dict(Counter(row["status"] for row in result)), sort_keys=True))
            print("New amount (RUB):", sum(row.get("amount", 0) for row in result))
            if args.csv:
                print("Rows exported:", export(db, args.csv))
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
