"""
Test Phase 8 — Competitor Change Detector
=========================================
Verifies that the CompetitorChangeDetector correctly identifies title and heading changes.

Run from project root:
    source venv/bin/activate
    python -m pytest agents/tests/test_phase8_changes.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.change_detector import CompetitorChangeDetector

# ── Fixture Data ─────────────────────────────────────────────────────────────

PREV_CACHE = {
    "pages": [
        {
            "url": "https://competitor.com/page-1",
            "competitor_name": "Comp1",
            "title": "Old Title",
            "headings": ["H1: Welcome", "H2: Features"]
        }
    ]
}

CURR_CACHE = {
    "pages": [
        {
            "url": "https://competitor.com/page-1",
            "competitor_name": "Comp1",
            "title": "New Title",
            "headings": ["H1: Welcome", "H2: Features", "H2: New Benefit"]
        }
    ]
}

# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    (mem / "competitor_cache_prev.json").write_text(json.dumps(PREV_CACHE))
    (mem / "competitor_cache.json").write_text(json.dumps(CURR_CACHE))
    return mem

def make_config(memory_dir: Path) -> dict:
    return {"output": {"memory_dir": str(memory_dir)}}

# ── Tests ────────────────────────────────────────────────────────────────────

class TestCompetitorChangeDetector:
    def test_detects_changes(self, memory_dir: Path) -> None:
        agent = CompetitorChangeDetector(make_config(memory_dir))
        result = agent.run()

        assert result["summary"]["urls_with_changes"] == 1
        change = result["changes"][0]
        assert change["change_type"] == "content_updated"
        
        diffs = {d["field"]: d for d in change["diffs"]}
        assert "title" in diffs
        assert diffs["title"]["new"] == "New Title"
        
        assert "headings" in diffs
        assert "H2: New Benefit" in diffs["headings"]["added"]
