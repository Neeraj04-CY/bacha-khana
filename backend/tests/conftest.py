import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["DEMO_NOW"] = "22:40"  # a wedding night


@pytest.fixture(autouse=True)
def clean_store(tmp_path, monkeypatch):
    """Every test gets its own empty donations file."""
    import store

    monkeypatch.setattr(store, "DONATIONS_FILE", tmp_path / "donations.json")
    yield
