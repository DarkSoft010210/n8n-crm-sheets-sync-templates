from __future__ import annotations

import json
from pathlib import Path

from src.sync_adapters import to_airtable_record, to_bitrix24_deal, to_sheets_row

ROOT = Path(__file__).resolve().parent.parent


def test_n8n_workflow_json_structure() -> None:
    wf = json.loads((ROOT / "workflows" / "lead_to_crm_sheets_telegram.json").read_text(encoding="utf-8"))
    assert len(wf["nodes"]) == 5
    assert "Inbound Lead Webhook" in wf["connections"]
    assert wf["active"] is False
    names = {node["name"] for node in wf["nodes"]}
    assert all(node.get("disabled") for node in wf["nodes"][2:])
    for source, edges in wf["connections"].items():
        assert source in names
        assert all(edge["node"] in names for group in edges["main"] for edge in group)


def test_crm_and_sheets_adapters() -> None:
    sample = {"created_at": "2026-11-29", "title": "n8n Automation", "contact": "@client", "budget": 30000, "currency": "RUB"}
    b24 = to_bitrix24_deal(sample)
    assert b24["fields"]["OPPORTUNITY"] == 30000.0
    at = to_airtable_record(sample)
    assert at["fields"]["Stage"] == "New"
    row = to_sheets_row(sample)
    assert row[1] == "n8n Automation" and row[3] == 30000.0
