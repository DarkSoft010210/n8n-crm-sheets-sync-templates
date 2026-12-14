import csv
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.catalogue import SAMPLE, export, intake, normalize


def samples():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def test_batch_and_export_across_restarts(tmp_path):
    db = tmp_path / "intake.db"
    events = intake(db, samples())
    assert [row["status"] for row in events] == ["accepted", "duplicate", "conflict", "invalid", "accepted"]
    assert sum(row.get("amount", 0) for row in events) == 73400
    assert events[0]["deal"]["fields"]["OPPORTUNITY"] == events[0]["airtable"]["fields"]["Budget"] == 43700
    assert [row["status"] for row in intake(db, samples())] == [
        "duplicate",
        "duplicate",
        "conflict",
        "invalid",
        "duplicate",
    ]
    path = tmp_path / "deals.csv"
    assert export(db, path) == 2
    with path.open(encoding="utf-8-sig", newline="") as stream:
        first, second = csv.DictReader(stream, delimiter=";")
    assert first["amount"] == "43700" and first["items"] == "P02 × 1, T01 × 2"
    assert second["amount"] == "29700" and second["currency"] == "RUB"
    with pytest.raises(FileExistsError):
        export(db, path)


def test_same_total_different_unit_prices_need_review(tmp_path):
    a = samples()[0]
    b = samples()[0]
    b["lines"][0]["unit_price_rub"] -= 500
    b["lines"][1]["unit_price_rub"] += 1000
    events = intake(tmp_path / "requests.db", [a, b, a])
    assert [event["status"] for event in events] == ["accepted", "conflict", "duplicate"]
    assert all("deal" not in event for event in events[1:])


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {"request_id": "112"},
        {"lines": []},
        {"lines": [None]},
        {"contact": "  =1@example.test"},
        {"contact": "wrong"},
        {"contact": " +3@example.test"},
        {"lines": [{"sku": "TA", "quantity": True, "unit_price_rub": 1}]},
        {"lines": [{"sku": "TA", "quantity": 1, "unit_price_rub": 0}]},
        {"lines": [{"sku": "=2", "quantity": 1, "unit_price_rub": 1}]},
    ],
)
def test_bad_input_does_not_log_the_bad_payload(tmp_path, bad):
    db = tmp_path / "test.db"
    sample = samples()[0]
    entry = sample | bad if isinstance(bad, dict) else bad
    events = intake(db, [entry, sample])
    assert events[0]["status"] == "invalid" and "id" not in events[0]
    assert events[1]["status"] == "accepted"


def test_duplicate_product_codes_rejected():
    sample = samples()[0]
    sample["lines"] *= 2
    with pytest.raises(ValueError, match="duplicate_sku"):
        normalize(sample)


def test_simultaneous_delivery_preserves_a_single_event(tmp_path):
    sample = samples()[0]
    db = tmp_path / "inbox.db"
    with ThreadPoolExecutor(max_workers=5) as pool:
        states = list(pool.map(lambda _: intake(db, [sample])[0]["status"], range(5)))
    assert states.count("accepted") == 1 and states.count("duplicate") == 4
