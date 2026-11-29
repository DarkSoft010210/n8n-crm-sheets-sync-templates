"""Payload mappers for Bitrix24, Airtable, and Google Sheets row formatting (usable in Python or n8n)."""

from __future__ import annotations

from typing import Any


def to_bitrix24_deal(lead: dict[str, Any]) -> dict[str, Any]:
    return {
        "fields": {
            "TITLE": str(lead.get("title") or "Inbound Web Lead"),
            "OPPORTUNITY": float(lead.get("budget") or 0),
            "CURRENCY_ID": str(lead.get("currency") or "RUB"),
            "COMMENTS": str(lead.get("notes") or ""),
            "SOURCE_ID": "WEB",
        }
    }


def to_airtable_record(lead: dict[str, Any]) -> dict[str, Any]:
    return {
        "fields": {
            "Title": str(lead.get("title") or ""),
            "Contact": str(lead.get("contact") or ""),
            "Budget": float(lead.get("budget") or 0),
            "Stage": str(lead.get("stage") or "New"),
        }
    }


def to_sheets_row(lead: dict[str, Any]) -> list[str | float]:
    return [
        str(lead.get("created_at") or ""),
        str(lead.get("title") or ""),
        str(lead.get("contact") or ""),
        float(lead.get("budget") or 0),
        str(lead.get("source") or "webhook"),
    ]
