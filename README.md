# Form to CRM and Telegram: n8n blueprint + Python adapters

**What this demonstrates:** taking an incoming web lead, preparing a CRM payload and a spreadsheet row, and showing where a Telegram notification fits. This is a portfolio demo. You can try the Python adapters locally without a CRM account, bot token, or live webhook.

## Try it in 2 minutes

With Python 3.11+ from the repository root:

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q
```

Open Python from the same directory and run this example using synthetic data:

```python
from src.sync_adapters import to_bitrix24_deal, to_sheets_row

lead = {
    "title": "Sample website enquiry",
    "budget": 12000,
    "currency": "RUB",
    "source": "site",
}

print(to_bitrix24_deal(lead)["fields"])
print(to_sheets_row(lead))
```

The example formats a Bitrix24 deal with a 12,000 RUB opportunity and a Google Sheets row. It does not create records or send messages.

## Try a repeated submission

This example uses a temporary SQLite file. Both calls reuse the same enquiry ID, as a form sender would on retry.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from src.local_intake import accept_lead

with TemporaryDirectory() as folder:
    db = Path(folder) / "demo.sqlite"
    lead = {"title": "Synthetic website enquiry", "budget": 12000}
    print(accept_lead(db, "site", "demo-001", lead))  # True: recorded
    print(accept_lead(db, "site", "demo-001", lead))  # False: duplicate
```

The unique key is the source plus enquiry ID. Reusing the key with a different
mapped payload raises an error and keeps the original row. This is an offline
example for synthetic data. The n8n blueprint does not use this database, and
the local check does not guarantee delivery or deduplication in external systems.

## What is included

- [Python mappers](src/sync_adapters.py) for Bitrix24, Airtable and Google Sheets.
- [n8n blueprint](workflows/lead_to_crm_sheets_telegram.json) illustrating a webhook, normalization, a generic CRM HTTP request, a spreadsheet step and a Telegram notification after the CRM request.
- [Local tests](tests/test_workflows.py) covering mapper output and basic workflow structure. They do not execute n8n or call external APIs.

## Adapting the blueprint to a real project

Connect credentials and map the actual request body, spreadsheet columns and Telegram chat in a test instance. The generic HTTP node is not a configured amoCRM connector. Despite the existing node name, the current code node normalizes the phone number; it does not prevent duplicate leads. Before using a public webhook, add authentication and a stable enquiry ID to prevent duplicate writes. Check three cases in a test CRM: a regular enquiry, a repeated submission, and a CRM error that must not send a success notification.
