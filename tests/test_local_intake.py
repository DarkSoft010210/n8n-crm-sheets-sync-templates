import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

import pytest

from src.local_intake import accept_lead


def test_identical_replay_uses_one_persistent_row(tmp_path):
    db = tmp_path / "intake.sqlite"
    lead = {"title": "Synthetic enquiry", "budget": 12000}
    assert accept_lead(db, "site", "demo-1", lead)
    assert not accept_lead(db, "site", "demo-1", dict(reversed(list(lead.items()))))
    assert accept_lead(db, "partner", "demo-1", lead)
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM demo_leads").fetchone() == (2,)


def test_same_id_with_changed_payload_is_not_silently_discarded(tmp_path):
    db = tmp_path / "intake.sqlite"
    assert accept_lead(db, "site", "demo-1", {"budget": 12000})
    with pytest.raises(ValueError, match="different data"):
        accept_lead(db, "site", "demo-1", {"budget": 13000})
    assert not accept_lead(db, "site", "demo-1", {"budget": 12000})


def test_invalid_id_does_not_create_database(tmp_path):
    db = tmp_path / "intake.sqlite"
    with pytest.raises(ValueError, match="non-empty"):
        accept_lead(db, "site", " ", {})
    assert not db.exists()


def test_concurrent_replay_is_accepted_only_once(tmp_path):
    db = tmp_path / "intake.sqlite"
    # Set up the database before racing two separate SQLite connections.
    accept_lead(db, "site", "setup", {})
    start = Barrier(2)

    def submit():
        start.wait(timeout=5)
        return accept_lead(db, "site", "demo-1", {"title": "Synthetic enquiry"})

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(submit), pool.submit(submit)
        assert sorted((first.result(timeout=10), second.result(timeout=10))) == [False, True]
