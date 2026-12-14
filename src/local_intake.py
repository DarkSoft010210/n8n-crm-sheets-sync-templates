"""Offline demo: accept one submission per (source, enquiry ID).

The database is the only destination. This is not an n8n or CRM delivery outbox.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from .sync_adapters import to_bitrix24_deal, to_sheets_row


class PayloadConflict(ValueError):
    """The same source and enquiry ID produced different data."""


def accept_lead(database: Path, source: str, enquiry_id: str, lead: dict[str, Any]) -> bool:
    """Return True on first acceptance, False on an identical replay.

    Raise ValueError if the caller reuses the same key with changed output.
    Use a persistent local database file and the original enquiry ID on retries.
    """
    if any(not isinstance(value, str) or not value.strip() for value in (source, enquiry_id)):
        raise ValueError("source and enquiry_id must be non-empty strings")
    fields = {**lead, "source": source.strip()}
    payload = json.dumps(
        {"crm": to_bitrix24_deal(fields), "sheet": to_sheets_row(fields)},
        sort_keys=True,
        allow_nan=False,
    )
    return record_payload(database, source, enquiry_id, payload)


def record_payload(database: Path, source: str, enquiry_id: str, payload: str) -> bool:
    key = (source.strip(), enquiry_id.strip())
    if not all(key):
        raise ValueError("source and enquiry_id must be non-empty strings")
    with closing(sqlite3.connect(database)) as conn, conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS demo_leads ("
            "source TEXT NOT NULL, enquiry_id TEXT NOT NULL, payload TEXT NOT NULL,"
            "PRIMARY KEY (source, enquiry_id))"
        )
        inserted = conn.execute(
            "INSERT INTO demo_leads VALUES (?, ?, ?)"
            " ON CONFLICT(source, enquiry_id) DO NOTHING",
            (*key, payload),
        ).rowcount
        if inserted:
            return True
        (stored,) = conn.execute(
            "SELECT payload FROM demo_leads WHERE source = ? AND enquiry_id = ?", key
        ).fetchone()
        if stored != payload:
            raise PayloadConflict("enquiry_id already used with different data")
        return False
