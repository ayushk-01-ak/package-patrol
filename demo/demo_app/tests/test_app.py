"""Unit and golden-output tests for demo_app."""

import json
from pathlib import Path
import sys

# Allow importing app.py cleanly from the demo_app folder
APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_DIR))

from app import prepare_ticket


def test_prepare_ticket_basic():
    result = prepare_ticket("  Hello   World ", "  Info ")
    assert result == {
        "title": "hello world",
        "tag": "info",
        "slug": "info-hello_world",
    }


def test_matches_golden_outputs():
    golden_path = APP_DIR / "golden_outputs.json"
    cases = json.loads(golden_path.read_text(encoding="utf-8"))
    for case in cases:
        actual = prepare_ticket(
            case["input"]["title"],
            case["input"]["tag"],
        )
        assert actual == case["expected"]